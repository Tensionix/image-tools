"""MapInfo 15 line libraries. The normal (active) choice never writes to the profile."""
from __future__ import annotations

from contextlib import contextmanager
import hashlib
import os
from pathlib import Path
import tempfile


def profile():
    return Path(os.environ["APPDATA"])/"MapInfo/MapInfo/Professional/1500/MAPINFOW.PEN"


def libraries():
    root = os.getenv("LOCALAPPDATA")
    if not root:
        return {}
    folder = Path(root)/"MapInfo/MIUtility/Выбор библиотеки стилей линий/Pens"
    try:
        return {p.name: p for p in sorted(folder.iterdir(), key=lambda p: p.name.casefold())
                if p.suffix.lower() == ".pen" and p.is_file() and not p.is_symlink()}
    except OSError:
        return {}


def digest(file):
    with file.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def options():
    files = libraries()
    try:
        active = digest(profile())
        match = next((name for name, p in files.items() if digest(p) == active), "")
    except (OSError, KeyError):
        match = ""
    info = " · " + match if match else ""
    return [dict(value=DEFAULT, label="MinEco 65", label_ru="MinEco 65"),
            dict(value="auto", label="Auto · from project", label_ru="Авто · из проекта"),
            dict(value="active", label="Current MapInfo"+info, label_ru="Текущая MapInfo"+info),
            *(dict(value=name, label=name, label_ru=name) for name in files if name != DEFAULT)]


def selected(name):
    if name == "active":
        return profile()
    # Resolve against the live picker again. Never take a path from a supplied plan.
    if name not in (files := libraries()):
        raise ValueError(f"Недоступная библиотека линий MapInfo: {name}")
    return files[name]


def describe(name):
    if name == "active" and (not os.getenv("APPDATA") or not profile().is_file()):
        return {"name": name, "sha256": None}
    path = selected(name)
    return {"name": name, "sha256": digest(path)}


@contextmanager
def _exclusive(lock_path):
    import msvcrt
    with lock_path.open("a+b") as lock:
        lock.seek(0)
        try:
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError as exc:
            raise RuntimeError("Уже идёт экспорт MapInfo с этим профилем") from exc
        yield


def _check_idle():
    import subprocess
    from system_core.core.jobs import hidden_subprocess_kwargs
    from .bridge import ps32
    result = subprocess.run([str(ps32()), "-NoProfile", "-NonInteractive", "-Command",
                             "if(Get-Process Mapinfow -ErrorAction SilentlyContinue){exit 1}"],
                            timeout=15, **hidden_subprocess_kwargs())
    if result.returncode:
        raise RuntimeError("Для временной смены PEN закрой MapInfo или выбери текущую библиотеку")


@contextmanager
def _activate(active, choice, expected):
    backup = active.with_name("MAPINFOW.PEN.audion-backup")
    if backup.exists():
        raise ValueError(f"Проверь резервную копию после прерванной смены PEN: {backup}")
    original = digest(active)
    if original == expected:
        yield active
        if digest(active) != expected:
            raise ValueError("Активный PEN изменился во время экспорта")
        return
    if choice == "active":
        raise ValueError("Активный PEN изменился после проверки плана")
    _check_idle()
    data = selected(choice).read_bytes()
    if not data or hashlib.sha256(data).hexdigest() != expected:
        raise ValueError("Выбранный PEN изменился после проверки плана")
    # Keep the original file itself (including timestamps and permissions) on the same volume.
    if active.is_symlink():
        raise ValueError("Смена PEN через символическую ссылку не поддерживается")
    with tempfile.NamedTemporaryFile(dir=active.parent, delete=False) as tmp:
        draft = Path(tmp.name)
        tmp.write(data)
    try:
        os.link(active, backup)
        try:
            if digest(backup) != original or not active.samefile(backup):
                raise ValueError("Активный PEN изменился перед экспортом")
            draft.replace(active)
        except BaseException:
            backup.unlink()
            raise
        try:
            yield active
        finally:
            if not active.is_file() or digest(active) != expected or digest(backup) != original:
                raise RuntimeError(f"PEN изменён извне. Исходная копия сохранена: {backup}")
            backup.replace(active)
    finally:
        draft.unlink(missing_ok=True)


@contextmanager
def session(work, choice, expected):
    with _exclusive(work.parent/"profile.lock"):
        with _activate(profile(), choice, expected) as active:
            yield active


DEFAULT = "MAPINFOW_(MinEco_65).PEN"


def short(name):
    if name == "active":
        return "MAPINFOW.PEN"
    return Path(name).stem.removeprefix("MAPINFOW_(").removesuffix(")").replace("_", " ")


def classifier(folder):
    """Read only the classifier value. Its path is a hint, never a file to open."""
    import re
    from pathlib import PureWindowsPath
    if not folder.is_absolute():
        return "", "", None
    for parent in (folder, *folder.parents):
        if parent == parent.parent:
            break
        ini = parent/"ProjectOptions.ini"
        try:
            with ini.open("rb") as stream:
                raw = stream.read(1024*1024+1)
        except FileNotFoundError:
            continue
        if len(raw)>1024*1024:
            raise ValueError(f"Слишком большой файл {ini}")
        try:
            text = raw.decode("utf-16" if raw.startswith((b"\xff\xfe",b"\xfe\xff")) else "utf-8-sig")
        except UnicodeDecodeError:
            text = raw.decode("cp1251", errors="replace")
        values = {s.strip().strip("\"'") for s in re.findall(
            r"(?im)^[ \t]*PathXmlClassifier[ \t]*=([^\r\n]*)", text)}
        if len(values)!=1:
            return str(ini), "", None
        name = PureWindowsPath(values.pop()).name
        # The region and directory names may themselves contain numbers.
        title = Path(name).stem.casefold()
        orders = set(re.findall(r"(?:приказ\w*|mineco)[\s_\-№#]*(\d+)(?!\d)", title))
        pen = None
        if len(orders)==1:
            pen = f"MAPINFOW_(MinEco_{orders.pop()}).PEN"
        elif not orders and not re.search(r"\d|приказ",title):
            if "минэконом" in title or "mineco" in title:
                pen = "MAPINFOW_(MinEco).pen"
            elif "минрег" in title:
                pen = "MAPINFOW_(MinReg).pen"
        return str(ini), name, pen
    return "", "", None


def resolve(folder, choice=DEFAULT):
    ini, source, inferred = classifier(folder) if choice == "auto" else ("", "", None)
    files = libraries()
    if choice == "auto":
        name = next((f for f in files if f.casefold()==(inferred or DEFAULT).casefold()), inferred or DEFAULT)
    else:
        name = choice
    if name == "active":
        result = describe(name)
        match = next((n for n,p in files.items() if digest(p)==result["sha256"]), name)
    else:
        result = describe(name) if name in files else dict(name=name, sha256=None)
        match = name
    return dict(**result, label=short(match), ini=ini, classifier=source,
                fallback=choice=="auto" and not inferred, inferred=inferred)


def preview(params):
    """Lightweight UI preview. No WOR commands or classifier paths are opened."""
    from .queue import lines
    choice = params.get("pen", DEFAULT)
    if choice != "auto":
        style = resolve(Path("."), choice)
        return dict(styles=[style["label"]], fallback=False, missing=not style["sha256"])
    mode = params.get("source_mode", "folders")
    paths = lines(params.get(mode) if mode in ("files","folders") else params.get("input_path"))
    folders = set()
    for item in paths:
        path = Path(item.strip().strip('"'))
        if not path.is_absolute():
            continue
        if path.suffix.casefold()==".wor":
            folders.add(path.parent)
        elif params.get("recursive"):
            for root,dirs,files in os.walk(path,followlinks=False):
                dirs[:]=[d for d in dirs if not getattr(Path(root)/d,"is_junction",lambda:False)()]
                if any(f.casefold().endswith(".wor") for f in files):
                    folders.add(Path(root))
        else:
            folders.add(path)
    values = [resolve(folder,choice) for folder in sorted(folders)]
    if not values:
        values = [resolve(Path("."),choice)]
    return dict(styles=list(dict.fromkeys(v["label"] for v in values)),
                fallback=any(v["fallback"] for v in values),
                missing=any(not v["sha256"] for v in values))
