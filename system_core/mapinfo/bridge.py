"""Isolated Windows COM bridge. Only the helper owns the new MapInfo session."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import time

from PIL import Image

from system_core.core.jobs import hidden_subprocess_kwargs
from . import pens


def sha(path):
    with path.open("rb") as file:
        return hashlib.file_digest(file,"sha256").hexdigest()


def write_json(path, data):
    draft=path.with_suffix(".draft")
    draft.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding="utf-8")
    # A reader may still briefly hold the old report without FILE_SHARE_DELETE.
    for attempt in range(6):
        try:
            draft.replace(path)
            return
        except PermissionError:
            if attempt==5:
                raise
            time.sleep(.04*2**attempt)


def ps32():
    return Path(os.environ.get("SystemRoot",r"C:\Windows")) / "SysWOW64/WindowsPowerShell/v1.0/powershell.exe"


def stop_owned(proc, log):
    # The helper records both identifiers only after HWND and the unique new PID agree.
    owned=re.search(r" owned (\d+) (\d+)",log)
    if proc.poll() is None and owned:
        pid,stamp=owned.groups()
        command=(f"$p=Get-Process -Id {int(pid)} -ErrorAction SilentlyContinue;"
                 f"if($p -and $p.Name -eq 'Mapinfow' -and $p.StartTime.ToFileTimeUtc() -eq {int(stamp)})"
                 "{$p.Kill()}")
        subprocess.run([str(ps32()),"-NoProfile","-NonInteractive","-Command",command],
                       timeout=15,**hidden_subprocess_kwargs())
    if proc.poll() is None:
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()


class RenderFailure(RuntimeError):
    """The MapInfo renderer ran out of memory or exited during Save Window."""


def render_failed(log):
    # Startup, missing tables, printer, permission and cancellation errors must surface.
    if " Save Window " not in log:
        return False
    tail=log.rsplit(" Save Window ",1)[1].lower()
    if " saved " in tail or "cancelled" in tail:
        return False
    return " error " not in tail or any(word in tail for word in (
        "renderer_exited", "outofmemory", "out of memory", "not enough memory",
        "insufficient memory", "not enough storage is available to complete",
        "недостаточно памяти", "не хватает памяти", "недостаточно оперативной памяти",
        "0x8007000e", "0x80070008", "0x80010108", "0x800706ba", "0x800706be",
        "0x80010007", "0x80010012", "0xc0000005"))


def host(folder, cfg, ctx, saved, timeout):
    if not ps32().is_file():
        raise ValueError("Windows PowerShell x86 and MapInfo Professional 15 are required")
    write_json(folder/"batch.json",cfg)
    log=folder/"batch.log"
    command=[str(ps32()),"-NoProfile","-NonInteractive","-ExecutionPolicy","Bypass",
             "-File",str(Path(__file__).with_name("host.ps1")),"-Folder",str(folder)]
    with (folder/"host.txt").open("wb") as stream:
        process=subprocess.Popen(command,stdout=stream,stderr=subprocess.STDOUT,**hidden_subprocess_kwargs())
        last=time.monotonic()
        text=""
        processed=set()
        try:
            while True:
                done=process.poll() is not None
                if log.exists():
                    try:
                        new=log.read_text(encoding="utf-8-sig",errors="replace")
                    except PermissionError:
                        new=text
                    if new!=text:
                        text=new
                        last=time.monotonic()
                    for name in re.findall(r" saved (\w+) \d+\n",text):
                        if name not in processed:
                            saved(name)
                            processed.add(name)
                            last=time.monotonic()
                if done:
                    break
                if ctx.cancelled() or time.monotonic()-last>timeout:
                    (folder/"stop").touch()
                    raise RuntimeError("Export cancelled" if ctx.cancelled() else "MapInfo timeout (check missing data or a dialog)")
                time.sleep(.25)
            if process.returncode or len(processed)!=len(cfg) or " success" not in text:
                reason=next((line for line in text.splitlines() if " ERROR " in line),"MapInfo export failed")
                failure=RenderFailure if render_failed(text) else RuntimeError
                raise failure(reason+" "+(folder/"host.txt").read_text(errors="replace")[-360:])
        finally:
            if process.poll() is None:
                stop_owned(process,text)
            for line in text.splitlines():
                if any(word in line for word in ("owned ","WindowInfo","saved ","ERROR","success","Printer Name","Printer Export","PEN verified")):
                    ctx.log(line)


class Batch:
    def __init__(self,work,cache,grid,doc,number,ctx,check,params):
        self.work,self.cache,self.grid=work,cache,grid
        self.doc,self.number,self.ctx=doc,number,ctx
        self.check,self.params=check,params
        self.profile_group=None
        cache.mkdir(parents=True,exist_ok=True)
        self.index=cache/"index.json"
        self.state=json.loads(self.index.read_text(encoding="utf-8")) if self.index.is_file() else {}

    def fetch(self,requests):
        g=self.grid
        todo={}
        paths={}
        for i,j,offset in requests:
            self.check()
            name=f"t{i}_{j}_{offset+2}"
            dest=self.cache/(name+".png")
            paths[(i,j)]=dest
            if (self.params.get("resume",True) and dest.is_file() and
                    self.state.get(name)==sha(dest)):
                self.ctx.log(f"Resume {name}")
                continue
            todo[name]=(i,j,offset)
        if not todo:
            return paths
        with tempfile.TemporaryDirectory(dir=self.work) as path:
            folder=Path(path)
            cfg=[]
            cols,rows=g.pages
            inch_x=(4960+(cols-1)*4677)/600
            inch_y=(7015+(rows-1)*6732)/600
            for name,(i,j,offset) in todo.items():
                self.doc.write(folder/(name+".wor"),self.number,g.dpi,g.xs[i],g.ys[j],bool(cfg),offset)
                cfg.append(dict(wor=name,png=name,partial=bool(cfg),dpi=g.dpi,
                                flags=self.params["export_flags"],pen_sha=self.params["pen_sha"],
                                layout=f"Extents ({cols},{rows}) Pagebreaks Off Frame Contents On",
                                size=f'Width {inch_x:.9f} Units "in" Height {inch_y:.9f} Units "in"'))
            def accept(name):
                i,j,_=todo[name]
                src=folder/(name+".png")
                with Image.open(src) as im:
                    if im.size!=g.size or im.mode!="RGB" or abs(im.info.get("dpi",(0,))[0]-g.dpi)>.05:
                        raise ValueError(f"{name}: unexpected device geometry or resolution {im.size}")
                    im.verify()
                dest=paths[i,j]
                tmp=dest.with_suffix(".part")
                shutil.copyfile(src,tmp)
                tmp.replace(dest)
                self.state[name]=sha(dest)
                write_json(self.index,self.state)
                self.ctx.log(f"Exported tile {i+1},{j+1} ({len(g.xs)} x {len(g.ys)})")
            args=(self.work,self.params.get("pen","active"),self.params["pen_sha"])
            timeout=int(self.params.get("timeout",240))
            if self.profile_group is not None:
                self.profile_group.ensure(*args)
                self.check()
                host(folder,cfg,self.ctx,accept,timeout)
            else:
                with pens.session(*args):
                    host(folder,cfg,self.ctx,accept,timeout)
        return paths
