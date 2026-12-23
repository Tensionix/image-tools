"""Manifest service shared by the desktop, command line and action tree."""
from __future__ import annotations

import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import tempfile
import uuid
import threading
from types import SimpleNamespace
from contextlib import closing

from PIL import Image

from system_core.core.jobs import UserFacingError
from system_core.core.lines import item, tally
from .bridge import Batch, RenderFailure, ps32, write_json
from . import pens, fgis, parallel
from .delivery import Delivery, LocalSheets, Page, dimensions, native_label
from .queue import collect, destinations, regions
from .report import proof, write_report
from .stitch import assemble, content, read_png, SeamError
from .workspace import (geometry, inspect_wor, fingerprint, native_steps, fits_recovery,
                        NATIVE_SIDE, ADAPTIVE_MIN_DPI, ADAPTIVE_MAX_DPI)


def dpi_value(p, fixed=False):
    if fixed:
        value=p.get("native_dpi","150")
        if value=="custom":
            value=p.get("native_custom_dpi",150)
        if not str(value).isdigit() or not 50<=int(value)<=1200:
            raise ValueError("Фиксированный DPI должен быть целым числом от 50 до 1200.")
        return int(value)
    value=p.get("export_dpi","300")
    return int(p["custom_dpi"] if value=="custom" else value)


def measure(path,p):
    with Image.open(path) as im:
        if im.format!="PNG" or getattr(im,"n_frames",1)>1:
            raise ValueError(f"{path.name}: expected a single PNG sheet")
        dpi=im.info.get("dpi")
        if not dpi or min(dpi)<.02:
            if not p.get("fallback_dpi"):
                raise ValueError(f"{path.name}: missing DPI. Specify the input resolution.")
            dpi=(int(p["fallback_dpi"]),)*2
        if im.mode.startswith(("I","F")):
            raise ValueError("16-bit PNG requires a high bit-depth workflow")
        return im.size,tuple(round(d) if abs(d-round(d))<.02 else d for d in dpi)


def publish(source,target,root,check):
    """Create-only atomic publication on Windows; never replace an existing result."""
    if not target.resolve().is_relative_to(root):
        raise ValueError(f"Destination changed: {target}")
    target.parent.mkdir(parents=True,exist_ok=True)
    if not target.parent.resolve().is_relative_to(root):
        raise ValueError(f"Destination changed: {target}")
    temp=target.with_name(".audion-"+uuid.uuid4().hex+".part")
    try:
        with source.open("rb") as src,temp.open("xb") as dst:
            while block:=src.read(4*1024*1024):
                check()
                dst.write(block)
        check()
        if os.name=="nt":
            temp.rename(target)
        else:
            os.link(temp,target)
    finally:
        temp.unlink(missing_ok=True)


class Job:
    def __init__(self,ctx):
        self.ctx=ctx
        self.p=dict(ctx.operation.parameters)
        self.docs={}
        self.job_id=uuid.uuid4().hex[:12]
        self.folder=ctx.report_dir/self.job_id
        self.folder.mkdir()
        self.report=self.folder/"plan.json"
        self.target=Path(self.p["output_path"]).resolve()
        self.data={"status":"planning","sheets":[],"outputs":[],"published":[]}
        self.wor=self.p["kind_input"]=="wor"
        self.native=self.wor and self.p.get("export_mode")=="native"
        self.fixed_native=self.native and self.p.get("native_dpi_mode")=="fixed"
        self.dpi=ADAPTIVE_MAX_DPI if self.native and not self.fixed_native else dpi_value(self.p,self.fixed_native)
        self.renders={}
        self.completed_renders={}
        self.abort=threading.Event()
        self.log_lock=threading.Lock()
        self.profile_group=None

    def log(self,message):
        with self.log_lock:
            self.ctx.log(message)

    def stopping(self):
        return self.abort.is_set() or self.ctx.cancelled()

    def check(self):
        if self.stopping():
            raise UserFacingError("Cancelled",self.data)

    def inspect(self,path):
        if self.wor:
            self.docs[path]=inspect_wor(path)
            return len(self.docs[path].layouts)
        self.docs[path]=measure(path,self.p)
        return 1

    def render_options(self,s):
        doc=self.docs[s.source]
        if self.fixed_native:
            w,h=doc.extent(s.layout,self.dpi)
            return [(w,h,geometry(w,h,self.dpi,"native"))]
        if self.native:
            choices=list(native_steps(doc,s.layout))
            if not choices:
                raise ValueError(f"{s.stem}: даже при {ADAPTIVE_MIN_DPI} DPI окно превышает 20 000 px. Выбери расширенный экспорт.")
            return choices
        w,h=doc.extent(s.layout,self.dpi)
        return [(w,h,geometry(w,h,self.dpi,self.p["method"],self.period()))]

    @staticmethod
    def describe_render(desc,choice):
        w,h,g=choice
        desc.update(pixels=[w,h],dpi=[g.dpi,g.dpi],render_dpi=g.dpi,
                    device_pixels=list(g.size),grid=[len(g.xs),len(g.ys)],
                    mm=[round(v*25.4/g.dpi,2) for v in (w,h)])

    def plan(self):
        p=self.p
        for key in ("to","variants"):
            if not isinstance(p.get(key),list) or not p[key]:
                raise ValueError(f"Select at least one {key}")
            p[key]=list(dict.fromkeys(p[key]))
        if self.wor:
            self.styles={}
            self.data["export_flags"]=p.get("export_flags",["rop","truecolor"])
        self.sheets=collect(p,self.inspect,self.check,lambda path,n:self.docs[path].title(n))
        if self.wor:
            self.data["all_layouts"]=bool(p.get("all_layouts"))
            if self.data["all_layouts"]:
                self.log(f"Все отчёты в WOR · {len(self.sheets)}")
            elif not str(p.get("layouts") or "").strip():
                for path,doc in self.docs.items():
                    if len(doc.layouts)>1:
                        self.log(f"{path.name} · выбран первый из {len(doc.layouts)}. Для остальных включи «Все отчёты в WOR».")
            limit=p.get("mapinfo_processes",parallel.recommended())
            if isinstance(limit,bool) or not 1<=int(limit)<=8 or float(limit)!=int(limit):
                raise ValueError("Процессы MapInfo · от 1 до 8")
            self.data["processes"]=min(int(limit),len(self.sheets))
            self.log(f"Процессы MapInfo · до {self.data['processes']}")
        self.outputs=destinations(p,self.sheets)
        estimate=0
        blocked=[]
        if self.fixed_native:
            self.data["fixed_dpi"]=self.dpi
            self.log(f"Фиксированный DPI · {self.dpi} для всей очереди")
        for i,s in enumerate(self.sheets,1):
            doc=self.docs[s.source]
            if self.wor:
                self.renders[s]=self.render_options(s)
                w,h,g=self.renders[s][0]
                dpi=(g.dpi,g.dpi)
                grid=[len(g.xs),len(g.ys)]
                estimate+=g.count*g.size[0]*g.size[1]*4
            else:
                (w,h),dpi=doc
                grid=[1,1]
            estimate+=w*h*5
            desc={"file":str(s.source),"layout":s.layout,"group":s.group,"pixels":[w,h],
                  "dpi":dpi,"mm":[round(w*25.4/dpi[0],2),round(h*25.4/dpi[1],2)],"grid":grid}
            if self.wor:
                desc["layout_title"]=s.title
                self.describe_render(desc,self.renders[s][0])
                if self.native:
                    desc["recovery_dpi"]=[option.dpi for _,_,option in self.renders[s][1:] if fits_recovery(option)]
                    self.log(f"Штатный экспорт · {s.stem} · {g.dpi} DPI · окно {g.size[0]} × {g.size[1]} px")
                    if self.fixed_native and max(w,h,*g.size)>NATIVE_SIDE:
                        blocked.append(i)
                        desc["warning"]=f"Лист №{i} · окно экспорта MapInfo превышает 20 000 px при {g.dpi} DPI."
                        self.log(desc["warning"])
                folder=s.source.parent
                if folder not in self.styles:
                    self.styles[folder]=pens.resolve(folder,p.get("pen",pens.DEFAULT))
                style=desc["pen"]=self.styles[folder]
                note=" (по умолчанию)" if style["fallback"] else ""
                self.log(f"PEN {style['label']}{note} · {style['classifier']}")
                if not style["sha256"]:
                    self.log(f"Недоступна библиотека {style['name']}")
            self.data["sheets"].append(desc)
            self.log(f"#{i} {s.source} [{s.layout}] {w}x{h} px, {dpi[0]} dpi, {desc['mm']} mm, grid {grid}")
        for out in self.outputs:
            self.data["outputs"].append({"path":str(out.path),"format":out.fmt,"variant":out.variant,
                                         "sheets":[i+1 for i in out.pages]})
            self.log(f"-> {out.path}")
        if blocked:
            message=(f"При {self.dpi} DPI окно экспорта MapInfo превышает 20 000 px. "
                     f"Листы № {', '.join(map(str,blocked))}. Для сохранения DPI выбери расширенный экспорт.")
            self.data.update(blocked_sheets=blocked,block_reason=message)
            self.log(message)
        estimate+=self.preflight()
        self.data.update(status="blocked" if blocked else "planned",parameters=p,scratch_estimate=estimate)
        write_json(self.report,self.data)
        write_report(self.folder,self.data)
        self.log(f"Plan: {self.folder / 'sheets.html'}")
        return estimate

    def preflight(self,final=False):
        peak=0
        for out,info in zip(self.outputs,self.data["outputs"]):
            info["pages"]=[]
            for idx in out.pages:
                self.check()
                sheet=self.data["sheets"][idx]
                if "warning" in sheet:
                    info["pages"].append({"warning":sheet["warning"]})
                    continue
                size=sheet.get("cropped_pixels",sheet["pixels"])
                try:
                    box,(w,h),dpi=dimensions(size,sheet["dpi"],out,self.p)
                except ValueError as exc:
                    message=f"#{idx+1} {out.fmt} {out.variant}: {exc}"
                    # Automatic cropping can bring a large sheet below a codec limit.
                    if final or (not self.p["trim"] and self.p["action"]=="export"):
                        raise ValueError(message) from exc
                    info["pages"].append({"warning":message})
                    self.log(message)
                    continue
                page={"pixels":[w,h],"dpi":dpi,"mm":[round(w*25.4/dpi[0],2),round(h*25.4/dpi[1],2)]}
                if out.fmt in ("ico","heif","heic","avif","webp"):
                    page["note"]="DPI в метаданных не гарантирован"
                info["pages"].append(page)
                if (w,h)!=(box[2]-box[0],box[3]-box[1]):
                    peak=max(peak,w*h*4)
        return peak

    def period(self):
        # Measured starting profile, always verified against the actual overlap.
        return int(self.p.get("period",0) or {200:11,600:33}.get(self.dpi,0))

    def export(self,s,work):
        self.check()
        self.log(f"MapInfo · {s.stem} · запуск")
        worker=SimpleNamespace(log=lambda msg:self.log(f"[{s.stem}] {msg}"),cancelled=self.stopping)
        doc=self.docs[s.source]
        choices=self.renders[s]
        w,h,grid=choices[0]
        mode=self.p.get("method","auto")
        def render(g):
            pen=self.styles[s.source.parent]
            flags=sorted(self.data["export_flags"])
            if pens.resolve(s.source.parent,self.p.get("pen",pens.DEFAULT)) != pen:
                raise ValueError("Настройки PEN изменились после проверки очереди")
            self.log(f"MapInfo PEN {pen['name']} {pen['sha256']} | Export {flags}")
            profile="a4-v15-3" if flags==["rop","truecolor"] else ["a4-v15-3",flags]
            settings=[profile,pen["sha256"],str(s.source),doc.digest,doc.dependencies,s.layout,vars(g)]
            token=hashlib.sha256(json.dumps(settings).encode()).hexdigest()
            cache=self.ctx.paths.workspace/"mapinfo"/token
            if not self.p.get("resume",True):
                cache=work/token
            batch=Batch(work,cache,g,doc,s.layout,worker,self.check,dict(self.p,pen=pen["name"],pen_sha=pen["sha256"],export_flags=flags))
            batch.profile_group=self.profile_group
            # Refuse concurrent writers to a resumable tile set.
            import msvcrt
            with (cache/"run.lock").open("a+b") as lock:
                lock.seek(0)
                msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
                result=assemble(batch,w,h)
                if pens.resolve(s.source.parent,self.p.get("pen",pens.DEFAULT)) != pen:
                    raise ValueError("MapInfo PEN changed during export")
                if any(fingerprint(Path(file))!=(file,size,stamp) for file,size,stamp in doc.dependencies):
                    raise ValueError("Source tables changed during export")
                if hashlib.sha256(s.source.read_bytes()).hexdigest()!=doc.digest:
                    raise ValueError("Workspace changed during export")
                return result
        if self.native:
            attempts=[]
            last_error=None
            for w,h,g in choices:
                self.check()
                if attempts and not fits_recovery(g):
                    continue
                attempts.append(g.dpi)
                worker.log(f"Штатный экспорт · {g.dpi} DPI · {g.size[0]} × {g.size[1]} px")
                try:
                    image=render(g)
                except (RenderFailure,MemoryError) as exc:
                    self.check()
                    last_error=str(exc) or type(exc).__name__
                    if self.fixed_native:
                        raise RuntimeError(f"{s.stem}: сбой при фиксированных {g.dpi} DPI. "
                                           f"Для сохранения DPI выбери расширенный экспорт. {last_error}") from exc
                    worker.log(f"Сбой при {g.dpi} DPI · резерв до 240 Мп · {last_error}")
                    continue
                self.completed_renders[s]=((w,h,g),attempts)
                return image
            raise RuntimeError(f"{s.stem}: исчерпаны попытки штатного экспорта {attempts} DPI. "
                               f"Выбери расширенный экспорт. {last_error}")
        try:
            return render(grid)
        except (RuntimeError,SeamError) as exc:
            self.check()
            if mode!="auto" or grid.count!=1:
                raise
            self.log(f"Direct export failed: {exc}. Retrying with tiles at the same DPI.")
            return render(geometry(w,h,self.dpi,"tiles",self.period()))

    def run(self):
        estimate=self.plan()
        if self.p["action"]=="plan":
            return self.data
        if "block_reason" in self.data:
            raise ValueError(self.data["block_reason"])
        if self.wor and not ps32().is_file():
            raise ValueError("PowerShell x86 and MapInfo Professional 15 required")
        if self.wor:
            for style in self.styles.values():
                if not style["sha256"]:
                    raise ValueError(f"Недоступна библиотека {style['name']}. Выбери стиль линий вручную.")
        scratch=self.ctx.paths.workspace/"mapinfo"
        scratch.mkdir(parents=True,exist_ok=True)
        if any(scratch.resolve().is_relative_to(s.root) for s in self.sheets):
            raise ValueError("The source overlaps the working folder")
        if shutil.disk_usage(scratch).free<estimate:
            raise ValueError(f"Not enough workspace space, estimate {estimate:,} bytes")
        self.data["status"]="processing"
        write_json(self.report,self.data)
        with tempfile.TemporaryDirectory(dir=scratch,prefix="work-") as folder:
            work=Path(folder)
            pages=LocalSheets(work,self.check,self.p.get("png_level",6)) if self.wor else []
            if self.wor:
                self.log("Этап 1 · экспорт и сборка всех листов PNG")
            stream=parallel.acquire(self,work) if self.wor else ((i,s,None) for i,s in enumerate(self.sheets))
            with closing(stream):
                for completed,(idx,s,arr) in enumerate(stream,1):
                    self.check()
                    self.log(f"Sheet {idx+1}/{len(self.sheets)}: {s.stem}")
                    if self.wor:
                        desc=self.data["sheets"][idx]
                        if self.native:
                            choice,attempts=self.completed_renders[s]
                            self.describe_render(desc,choice)
                            desc["attempted_dpi"]=attempts
                        dpi=tuple(desc["dpi"])
                    else:
                        arr=read_png(s.source,work,self.check)
                        dpi=self.docs[s.source][1]
                    before=arr.shape[:2]
                    if self.p["trim"]:
                        if self.p.get("manual_frame","").strip():
                            method="manual"
                            [(x,y,c,rh)]=regions({"rectangles":self.p["manual_frame"]})
                            r,b=x+c,y+rh
                            if r>before[1] or b>before[0]:
                                raise ValueError("Manual frame outside sheet")
                        else:
                            method=self.p.get("trim_mode","white")
                            white=method=="white"
                            tol=int(self.p.get("white_tolerance",10) if white else self.p.get("tolerance",0))
                            mm=float(self.p["margin_mm"])
                            margin=tuple(math.ceil(mm/25.4*d) for d in dpi) if white else round(mm*dpi[0]/25.4)
                            x,y,r,b=content(arr,self.check,margin,tol,white=white)
                        self.data["sheets"][idx].update(trim_mode=method,crop_box=[x,y,r,b])
                        self.log(f"Crop {method}: ({x}, {y}) - ({r}, {b})")
                        arr=arr[y:b,x:r]
                    h,w=arr.shape[:2]
                    self.data["sheets"][idx].update(cropped_pixels=[w,h],cropped_mm=[w*25.4/dpi[0],h*25.4/dpi[1]])
                    self.log(f"Trim {before[1]}x{before[0]} -> {w}x{h} px")
                    proof(self.folder,idx,arr)
                    if self.p["action"]!="proof":
                        page=Page(arr,dpi,(idx,))
                        if self.wor:
                            label=300 if native_label(self.p) else dpi[0]
                            pages.append(page,label)
                            desc["png_label_dpi"]=label
                            self.log(f"PNG {idx+1}/{len(self.sheets)} · {w} × {h} px · экспорт {dpi[0]} DPI · метка {label} DPI")
                        else:
                            pages.append(page)
                    del arr
                    self.ctx.progress(.62*completed/len(self.sheets))
                    write_json(self.report,self.data)
            if self.wor:
                # Completion order never changes the order of pages in the user's PDF.
                pages.files.sort(key=lambda entry:entry[2][0])
            self.preflight(final=self.p["action"]=="export")
            write_report(self.folder,self.data)
            if self.p["action"]=="proof":
                self.data["status"]="preview"
                write_json(self.report,self.data)
                return self.data
            if self.wor:
                self.data["sources_released"]=True
                self.log("Все PNG готовы. Обращения к WOR и таблицам MapInfo завершены.")
                self.log("Этап 2 · выдача форматов из локальных PNG")
                write_json(self.report,self.data)
            engine=Delivery(self.p,work,self.check,self.log)
            staged=[None]*len(self.outputs)
            order=sorted(range(len(self.outputs)),key=lambda i:self.outputs[i].fmt!="png")
            for pos,i in enumerate(order,1):
                out=self.outputs[i]
                self.check()
                path=pages.original(out,self.p) if self.wor else None
                if path is None:
                    path=work/(str(i)+out.path.suffix)
                    engine.render(out,pages,path)
                if self.p.get("fgis_check"):
                    info=self.data["outputs"][i]
                    result=info["fgis"]=fgis.check_output(path,info)
                    note="OK" if result["ok"] else " / ".join(result["issues"])
                    self.log(f"ФГИС ТП · {out.path.name} · {result['bytes']:,} байт · {note}")
                staged[i]=path
                self.ctx.progress(.62+.32*pos/len(self.outputs))
            # Check the complete result metadata before publishing even the first file.
            write_json(self.report,self.data)
            parent=next(x for x in (self.target,*self.target.parents) if x.is_dir())
            if shutil.disk_usage(parent).free<sum(path.stat().st_size for path in staged):
                raise ValueError("Insufficient destination space")
            for i,(out,path) in enumerate(zip(self.outputs,staged),1):
                publish(path,out.path,self.target,self.check)
                self.data["published"].append(str(out.path))
                write_json(self.report,self.data)
                self.log(item("OK",str(out.path),at=i,of=len(self.outputs)))
                self.ctx.progress(.94+.06*i/len(self.outputs))
        self.log(tally(len(self.outputs),len(self.outputs),"files"))
        self.data["status"]="done"
        write_report(self.folder,self.data)
        write_json(self.report,self.data)
        return self.data


def run(ctx):
    job=Job(ctx)
    old=Image.MAX_IMAGE_PIXELS
    try:
        # The check applies to a single PNG header. Disk-backed sheets have a separate budget.
        Image.MAX_IMAGE_PIXELS=8_000_000_000
        return job.run()
    except Exception as exc:
        job.data.update(status="stopped" if ctx.cancelled() else "failed",error=str(exc))
        write_json(job.report,job.data)
        raise UserFacingError(f"{exc} ({job.report})",job.data) from exc
    finally:
        Image.MAX_IMAGE_PIXELS=old
