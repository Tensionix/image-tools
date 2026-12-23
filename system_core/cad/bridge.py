"""Run TrueView only for publishing. Never send keystrokes to the foreground window."""
import ctypes as c
import ctypes.wintypes as wt
import json
import os
from pathlib import Path
import subprocess
import time


def inspect(app, source, result, check):
    with subprocess.Popen([str(app), "--cad-read", str(source), str(result)],
                          stderr=subprocess.PIPE, creationflags=subprocess.CREATE_NO_WINDOW) as child:
        deadline = time.monotonic() + 300
        try:
            while child.poll() is None:
                check()
                if time.monotonic() >= deadline:
                    raise TimeoutError(f"DWG reader timeout: {source}")
                time.sleep(.1)
            if child.returncode:
                detail = child.stderr.read().decode("utf8", "replace").strip()
                raise ValueError(f"DWG reader: {source} {detail}")
        finally:
            if child.poll() is None:
                child.kill()
    return json.loads(result.read_text(encoding="utf8"))


def dsd(source, sheets, folder, layers=False):
    entries = []
    for i, s in enumerate(sheets, 1):
        name = s["name"]
        if not name.strip() or any(ch in name + str(source) for ch in "\n\r\0"):
            raise ValueError("Invalid layout name or DWG path")
        entries.append(f"[DWF6Sheet:Sheet{i}]\nDWG={source}\nLayout={name}\nSetup=\n"
                       f"OriginalSheetPath={source}\nHas Plot Port=0\nHas3DDWF=0\n")
    return ("[DWF6Version]\nVer=1\n[DWF6MinorVersion]\nMinorVer=1\n" + "".join(entries) + f"""[Target]
Type=6
DWF={folder / 'sheets.pdf'}
OUT={folder}
PWD=
[MRU Local]
MRU=0
[MRU Sheet List]
MRU=0
[PdfOptions]
IncludeHyperlinks=FALSE
CreateBookmarks=FALSE
CaptureFontsInDrawing=TRUE
ConvertTextToGeometry=FALSE
VectorResolution=1200
RasterResolution=600
[AutoCAD Block Data]
IncludeBlockInfo=0
BlockTmplFilePath=
[SheetSet Properties]
IsSheetSet=FALSE
IsHomogeneous=FALSE
SheetSet Name=
NoOfCopies=1
PlotStampOn=FALSE
ViewFile=FALSE
JobID=0
SelectionSetName=
CategoryName=
LogFilePath={folder / 'publish.log'}
IncludeLayer={'TRUE' if layers else 'FALSE'}
LineMerge=FALSE
CurrentPrecision=
PromptForDwfName=FALSE
PwdProtectPublishedDWF=FALSE
RepublishingMarkups=FALSE
PublishSheetSetMetadata=FALSE
PublishSheetMetadata=FALSE
3DDWFOptions=0 1
[PublishOptions]
InitLayouts=TRUE
""")


class ProcessEntry(c.Structure):
    _fields_ = [("size", wt.DWORD), ("refs", wt.DWORD), ("pid", wt.DWORD),
                ("heap", c.c_void_p), ("mod", wt.DWORD), ("threads", wt.DWORD),
                ("parent", wt.DWORD), ("priority", wt.LONG), ("flags", wt.DWORD),
                ("name", wt.WCHAR * 260)]


def viewer_child(parent):
    kernel = c.windll.kernel32
    kernel.CreateToolhelp32Snapshot.restype = c.c_void_p
    handle = c.c_void_p(kernel.CreateToolhelp32Snapshot(2, 0))
    entry = ProcessEntry()
    entry.size = c.sizeof(entry)
    try:
        more = kernel.Process32FirstW(handle, c.byref(entry))
        while more:
            if entry.parent == parent and entry.name.lower() == "dwgviewr.exe":
                return entry.pid
            more = kernel.Process32NextW(handle, c.byref(entry))
    finally:
        kernel.CloseHandle(handle)


def dialogs(pid, skip, warn, startup):
    ui = c.windll.user32

    def windows(parent=None):
        items = []
        def collect(handle, _):
            owner = wt.DWORD()
            ui.GetWindowThreadProcessId(handle, c.byref(owner))
            if owner.value == pid and ui.IsWindowVisible(handle):
                items.append(handle)
            return True
        cb = c.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)(collect)
        if parent:
            ui.EnumChildWindows(parent, cb, 0)
        else:
            ui.EnumWindows(cb, 0)
        return items

    def text(h, child=False):
        buf = c.create_unicode_buffer(1024)
        if child:
            ui.SendMessageTimeoutW(h, 13, len(buf), c.byref(buf), 2, 250, c.byref(c.c_void_p()))
        else:
            ui.GetWindowTextW(h, buf, len(buf))
        return buf.value

    def kind(h):
        buf = c.create_unicode_buffer(128)
        ui.GetClassNameW(h, buf, len(buf))
        return buf.value

    for h in windows():
        if kind(h) != "#32770":
            continue
        title = text(h)
        if title == "Open - Foreign DWG File" and any(
                text(win).endswith(f"[{startup}]") for win in windows()):
            # Only the empty drawing we generated locally with ACadSharp.
            for k in windows(h):
                if kind(k) == "Button" and text(k, True) == "Continue opening DWG file":
                    ui.PostMessageW(k, 245, 0, 0)
                    break
        elif title == "Missing SHX Files":
            if not skip:
                warn("TrueView ожидает выбора шрифтов SHX в окне программы.")
                continue
            for k in windows(h):
                if kind(k) == "Button" and text(k, True).startswith("Ignore the missing SHX files"):
                    warn("Пропущены SHX. Проверь подписи и условные знаки.")
                    ui.PostMessageW(k, 245, 0, 0)
                    break
        elif title == "DWG TrueView":
            messages = [text(k, True) for k in windows(h) if kind(k) == "Static"]
            warn("TrueView ожидает ответа. " + " ".join(messages)[:300])
        elif title and title not in ("Publish Job Progress", "Plot Progress"):
            warn("Проверь окно TrueView — " + title)


def publish(viewer, start, source, sheets, folder, skip, check, warn, layers=False):
    folder.mkdir()
    spec = folder / "publish.dsd"
    script = folder / "publish.scr"
    pdf = folder / "sheets.pdf"
    # DSD uses the Windows code page. Never silently replace a character in a path.
    encoding = "mbcs"
    payload = dsd(source, sheets, folder, layers)
    if payload.encode(encoding).decode(encoding) != payload:
        raise ValueError("Имя вкладки или путь не представимы в кодировке Windows.")
    spec.write_text(payload, encoding=encoding, newline="\r\n")
    script.write_text(f'_-PUBLISH\n{spec}\n_QUIT\n', encoding=encoding, newline="\r\n")
    env = os.environ.copy()
    for key in ("DOTNET_ROOT", "DOTNET_ROOT_X64"):
        env.pop(key, None)
    si = subprocess.STARTUPINFO()
    si.dwFlags = subprocess.STARTF_USESHOWWINDOW
    si.wShowWindow = 0
    task = subprocess.Popen([viewer, str(start), "/nologo", "/b", str(script)],
                            cwd=folder, env=env, startupinfo=si)
    pid = task.pid if Path(viewer).name.lower() == "dwgviewr.exe" else None
    deadline = time.monotonic() + 1200
    try:
        while task.poll() is None:
            check()
            if time.monotonic() >= deadline:
                raise TimeoutError(f"TrueView timeout: {source}")
            pid = pid or viewer_child(task.pid)
            if pid:
                dialogs(pid, skip, warn, start.name)
            time.sleep(.6)
        if task.returncode or not pdf.is_file():
            raise RuntimeError(f"TrueView не создал PDF ({task.returncode}) — {source}")
        return pdf
    finally:
        if task.poll() is None:
            # Limit cancellation to the launcher started here and its own children.
            subprocess.run([str(Path(os.environ["SystemRoot"]) / "System32/taskkill.exe"),
                            "/T", "/F", "/PID", str(task.pid)],
                           creationflags=subprocess.CREATE_NO_WINDOW, capture_output=True, timeout=10)
