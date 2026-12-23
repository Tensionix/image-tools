"""Acquire TrueView media without running any downloaded or user-supplied code."""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
import zipfile
from http.client import HTTPException
from pathlib import Path
from urllib.parse import urlsplit

# Autodesk Community, accepted answer 12740349. These are paired, not alternative files.
BASE = ("https://efulfillment.autodesk.com/NetSWDLD/ODIS/prd/2025/PLC0000037/"
        "A6C769F8-A5A7-3306-9711-0E6F4C045BA2/SFX/")
FILES = ("DWGTrueView_2025_English_64bit_db_001_002.exe",
         "DWGTrueView_2025_English_64bit_db_002_002.7z")

DESKTOP_PACKAGE = "Microsoft.DotNet.DesktopRuntime.8"


def desktop_version(root: Path) -> str:
    """Check the x64 shared framework, independently of the SDK used to build the window."""
    shared = root / "shared"
    folder = shared / "Microsoft.WindowsDesktop.App"
    if not (root / "dotnet.exe").is_file() or not folder.is_dir():
        return ""
    patches = [p.name for p in folder.iterdir()
               if re.fullmatch(r"8\.0\.\d+", p.name) and (p / "PresentationFramework.dll").is_file()
               and (shared / "Microsoft.NETCore.App" / p.name / "coreclr.dll").is_file()]
    return max(patches, key=lambda v: int(v.split(".")[-1]), default="")


def runtime_status(install=False):
    import winreg
    root = Path(os.environ.get("ProgramW6432") or os.environ["ProgramFiles"]) / "dotnet"
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\dotnet\Setup\InstalledVersions\x64",
                            0, winreg.KEY_READ | winreg.KEY_WOW64_32KEY) as key:
            root = Path(winreg.QueryValueEx(key, "InstallLocation")[0])
    except OSError:
        pass
    winget = Path(os.environ["LOCALAPPDATA"]) / "Microsoft/WindowsApps/winget.exe"
    version = desktop_version(root)
    status = dict(version=version, winget=winget.is_file(), package=DESKTOP_PACKAGE, root=str(root))
    if install and not version and status["winget"]:
        result = subprocess.run(
            [str(winget), "install", "--id", DESKTOP_PACKAGE, "--exact", "--source", "winget",
             "--architecture", "x64", "--disable-interactivity", "--silent"],
            capture_output=True, timeout=900, creationflags=subprocess.CREATE_NO_WINDOW,
        )
        status["version"] = desktop_version(root)
        status["code"] = result.returncode
    return status


class DownloadError(Exception):
    pass


class AutodeskRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        url = urlsplit(newurl)
        if url.scheme != "https" or not (url.hostname or "").endswith(".autodesk.com"):
            raise DownloadError("Redirect outside Autodesk HTTPS.")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def destination(root: Path, target: str) -> Path:
    path = target.strip().strip('"')
    if not path:
        return root.parent / "Autodesk DWG TrueView 2025"
    return (root / path).resolve()


def verify_publisher(exe: Path) -> None:
    # Pass the literal path out of band, including any spaces and quote characters.
    ps = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    command = (
        "$ErrorActionPreference='Stop';"
        "$s=Get-AuthenticodeSignature -LiteralPath $env:AUDION_TRUEVIEW_MEDIA;"
        "if($s.Status -ne 'Valid' -or $s.SignerCertificate.GetNameInfo('SimpleName',$false)"
        " -notmatch '^Autodesk,? Inc\\.?$'){exit 1}"
    )
    result = subprocess.run(
        [str(ps), "-NoProfile", "-NonInteractive", "-Command", command],
        env={**os.environ, "AUDION_TRUEVIEW_MEDIA": str(exe)},
        capture_output=True, timeout=90, creationflags=subprocess.CREATE_NO_WINDOW,
    )
    if result.returncode:
        raise DownloadError("Windows could not verify the Autodesk signature.")


def download(folder: Path, cancel=None, progress=None):
    def check():
        if cancel and cancel.exists():
            raise InterruptedError("Cancelled")

    check()
    folder.mkdir(parents=True, exist_ok=True)
    outputs = [folder / name for name in FILES]
    for path in outputs:
        if os.path.lexists(path):
            raise FileExistsError(str(path))
    opener = urllib.request.build_opener(AutodeskRedirect)
    with tempfile.TemporaryDirectory(prefix=".audion-trueview-", dir=folder) as temp:
        pending = [Path(temp) / name for name in FILES]
        for index, path in enumerate(pending):
            check()
            if progress:
                progress(index + 1, 0, 0)
            with opener.open(BASE + path.name, timeout=30) as response:
                if response.status != 200:
                    raise DownloadError(f"HTTP {response.status}")
                size = int(response.headers.get("Content-Length") or 0)
                if size > shutil.disk_usage(temp).free:
                    raise OSError("Insufficient disk space.")
                count = 0
                last = 0
                signature = b"MZ" if index == 0 else b"7z\xbc\xaf\x27\x1c"
                with path.open("xb") as stream:
                    while True:
                        check()
                        block = response.read(1024 * 1024)
                        if not block:
                            break
                        if not count and not block.startswith(signature):
                            raise DownloadError("Unexpected file format from Autodesk.")
                        stream.write(block)
                        count += len(block)
                        if progress and time.monotonic() - last >= 0.25:
                            progress(index + 1, count, size)
                            last = time.monotonic()
                if count < 32 or (size and count != size):
                    raise DownloadError("Incomplete Autodesk download.")
                if progress:
                    progress(index + 1, count, size)
            check()
            if index == 0:
                verify_publisher(path)
        check()
        # Windows rename refuses to overwrite. Make the launcher visible last.
        pending[1].rename(outputs[1])
        try:
            pending[0].rename(outputs[0])
        except OSError:
            outputs[1].rename(pending[1])
            raise
    return outputs


def unpack(archive: Path, folder: Path, cancel=None, progress=None):
    # Only the top-level executable. Never trust ZIP paths or unpack cleanup scripts.
    name = "DWGTrueView.exe"
    dest = folder / name
    with zipfile.ZipFile(archive) as source:
        entries = [i for i in source.infolist() if i.filename.casefold() == name.casefold()]
        if len(entries) != 1 or not 64 <= entries[0].file_size <= 4 * 1024**3:
            raise DownloadError("Expected one DWGTrueView.exe in the root of the ZIP.")
        entry = entries[0]
        if os.path.lexists(dest):
            raise FileExistsError(str(dest))
        folder.mkdir(parents=True, exist_ok=True)
        if entry.file_size > shutil.disk_usage(folder).free:
            raise OSError("Insufficient disk space.")
        with tempfile.TemporaryDirectory(prefix=".audion-zip-", dir=folder) as temp:
            pending = Path(temp) / name
            count = 0
            last = 0
            with source.open(entry) as stream, pending.open("xb") as output:
                while True:
                    if cancel and cancel.exists():
                        raise InterruptedError("Cancelled")
                    block = stream.read(1024 * 1024)
                    if not block:
                        break
                    if not count and not block.startswith(b"MZ"):
                        raise DownloadError("Invalid executable in ZIP.")
                    output.write(block)
                    count += len(block)
                    if progress and time.monotonic() - last >= .25:
                        progress(1, count, entry.file_size)
                        last = time.monotonic()
            if count != entry.file_size:
                raise DownloadError("Incomplete ZIP entry.")
            pending.rename(dest)
    return [dest]


def command(args, root: Path) -> int:
    def emit(**values):
        print(json.dumps(values, ensure_ascii=False), flush=True)

    try:
        folder = destination(root, args.target)
        cancel = Path(args.cancel_file) if args.cancel_file else None
        def progress(part, done, total):
            emit(part=part, done=done, total=total)
        if args.archive:
            paths = unpack(root / args.archive, folder, cancel, progress)
        else:
            paths = download(folder, cancel, progress)
        emit(files=[str(p) for p in paths])
        return 0
    except InterruptedError:
        emit(cancelled=True)
        return 130
    except urllib.error.HTTPError as exc:
        emit(error="http", status=exc.code)
    except FileExistsError as exc:
        emit(error="exists", detail=str(exc))
    except (OSError, ValueError, RuntimeError, HTTPException, zipfile.BadZipFile, DownloadError, subprocess.SubprocessError) as exc:
        emit(error="download", detail=str(exc))
    return 1
