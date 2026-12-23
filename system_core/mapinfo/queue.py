"""Resolve only the named roots. All destinations are assigned before rendering."""
from __future__ import annotations

import os
import re
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from collections import defaultdict

from system_core.core.paths import routes_cross


@dataclass(frozen=True)
class Sheet:
    source: Path
    root: Path
    group: str
    subdir: Path
    layout: int
    stem: str
    title: str = ""


@dataclass(frozen=True)
class Output:
    path: Path
    fmt: str
    variant: str
    pages: tuple[int, ...]


def natural(path):
    return [int(s) if s.isdecimal() else s.casefold() for s in re.split(r"(\d+)", str(path))]


def lines(text):
    if isinstance(text, list):
        if not all(isinstance(s, str) for s in text):
            raise ValueError("Expected an array of paths")
        return text
    return str(text or "").splitlines()


def paths(text, fallback, mode, suffix, target):
    entries = []
    errors = []
    rows = lines(text)
    if mode == "header":
        rows = [str(fallback)]
    elif not any(row.strip() for row in rows):
        raise ValueError("The explicit list is empty")
    for number, line in enumerate(rows, 1):
        value = line.strip()
        if not value:
            continue
        if value.startswith('"') and value.endswith('"'):
            value = value[1:-1]
        try:
            path = Path(value)
            if not path.is_absolute() or any(c in value for c in '*?"<>|\0'):
                raise ValueError("Expected an absolute path")
            path = path.resolve(strict=True)
            if path.is_file():
                if mode == "folders" or path.suffix.casefold() != suffix:
                    raise ValueError(f"Expected a folder or a {suffix} file for the selected mode")
            elif not path.is_dir() or mode == "files":
                raise ValueError(f"Expected a {suffix} file")
            conflict = routes_cross(path if path.is_dir() else path.parent, target)
            if conflict:
                raise ValueError(conflict)
            if path not in entries:
                entries.append(path)
        except (ValueError, OSError, RuntimeError) as exc:
            errors.append(f"Line {number}: {value} - {exc}")
    if errors:
        raise ValueError("\n".join(errors))
    return entries


def walk(root, nested, explicit, suffix, check):
    def fail(error):
        raise error
    files = []
    for folder, dirs, names in os.walk(root, onerror=fail, followlinks=False):
        check()
        base = Path(folder)
        dirs[:] = [name for name in dirs if nested and not (base / name).is_symlink()
                   and not getattr(base / name, "is_junction", lambda: False)()
                   and (base / name).resolve() not in explicit]
        for name in names:
            f = base / name
            if f.suffix.casefold() == suffix and not f.is_symlink() and f.resolve().is_relative_to(root):
                files.append(f)
    return sorted(files, key=lambda p: natural(p.relative_to(root)))


def numbers(text):
    if not str(text or "").strip():
        return []
    parts = re.split(r"[\s,;]+", str(text).strip())
    if not all(t.isdecimal() and int(t) > 0 for t in parts):
        raise ValueError("Expected positive position numbers, e.g. 3, 1, 2")
    return list(dict.fromkeys(int(n) for n in parts))


def unique(name, taken):
    candidate = name
    i = 1
    while candidate.casefold() in taken:
        i += 1
        candidate = f"{name} ({i})"
    taken.add(candidate.casefold())
    return candidate


def report_name(stem, number, count, title):
    if count == 1:
        return stem
    label = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", title).strip(" .")
    if not label:
        label = f"Отчёт {number:02}"
    return f"{stem[:180]}_{label[:max(40, 229-len(stem))].rstrip(' .')}"


def collect(p, inspect, check=lambda: None, layout_title=None):
    suffix = ".png" if p["kind_input"] == "png" else ".wor"
    mode = p["source_mode"]
    entries = paths(p.get("files" if mode == "files" else "folders"), p["input_path"],
                    mode, suffix, Path(p["output_path"]))
    groups, used, seen, queue = {}, set(), set(), []
    all_layouts = suffix == ".wor" and p.get("all_layouts", False)
    requested = numbers(p.get("layouts")) if suffix == ".wor" and not all_layouts else []
    for entry in entries:
        root = entry if entry.is_dir() else entry.parent
        if root not in groups:
            groups[root] = unique(root.name or root.drive.rstrip(":").split("\\")[-1] or "Root", used)
        items = [entry] if entry.is_file() else walk(root, p.get("recursive"), set(entries), suffix, check)
        if not items:
            raise ValueError(f"No {suffix} files under {root}")
        for path in items:
            check()
            st = path.stat()
            key = (st.st_dev, st.st_ino) if st.st_ino else path
            if key in seen:
                continue
            seen.add(key)
            count = inspect(path)
            indexes = range(1, count + 1) if all_layouts else (requested or [1])
            for index in indexes:
                if index > count:
                    raise ValueError(f"{path}: layout {index} does not exist ({count} found)")
                title = layout_title(path, index) if layout_title and suffix == ".wor" else ""
                name = report_name(path.stem, index, count, title)
                queue.append(Sheet(path, root, groups[root], path.parent.relative_to(root), index, name, title))
    selected = [] if all_layouts else numbers(p.get("order"))
    if selected and max(selected) > len(queue):
        raise ValueError(f"Only {len(queue)} sheets available")
    if not queue:
        raise ValueError("No matching sheets")
    return [queue[i-1] for i in selected] if selected else queue


def crop_rectangles(p):
    """Use semicolons or spaces between cm values when a comma is the decimal mark."""
    if p.get("rect_unit") != "cm" and not p.get("rectangles_cm"):
        return regions(p)
    items = []
    for line, row in enumerate(lines(p.get("rectangles_cm")), 1):
        row = row.strip()
        if not row:
            continue
        if ";" in row:
            parts = [part.strip() for part in row.split(";")]
        elif len(row.split()) == 4 and not any(part.endswith(",") for part in row.split()):
            parts = row.split()
        else:
            parts = [part.strip() for part in row.split(",")]
        if len(parts) != 4 or any(not re.fullmatch(r"\d{1,8}(?:[.,]\d{1,12})?", v) for v in parts):
            raise ValueError(f"Вырезка {line}. Введи X, Y, ширину и высоту в см через точку с запятой, например 2,5; 1; 21; 29,7")
        values = tuple(Decimal(v.replace(",", ".")) for v in parts)
        if min(values[2:]) <= 0:
            raise ValueError(f"Вырезка {line}. Ширина и высота должны быть больше нуля.")
        items.append(values)
    if not items:
        raise ValueError("Укажи хотя бы одну вырезку в сантиметрах.")
    return items


def rectangle_pixels(p, index, resolution):
    x, y, w, h = crop_rectangles(p)[index]
    if not isinstance(x, Decimal):
        return x, y, w, h
    # Round absolute edges so neighbouring cuts share the very same pixel boundary.
    def px(cm, dpi):
        exact = cm * Decimal(str(dpi)) / Decimal("2.54")
        return int(exact.to_integral_value(rounding=ROUND_HALF_UP))
    dx, dy = resolution
    left, top = px(x, dx), px(y, dy)
    right, bottom = px(x+w, dx), px(y+h, dy)
    if right <= left or bottom <= top:
        raise ValueError(f"Вырезка {index+1} меньше одного пикселя при текущем DPI.")
    return left, top, right-left, bottom-top


def regions(p):
    items = []
    for row in lines(p.get("rectangles")):
        if not row.strip():
            continue
        values = [int(x) for x in re.split(r"[,;\s]+", row.strip())]
        if len(values) != 4 or min(values) < 0 or min(values[2:]) < 1:
            raise ValueError("Use x, y, width, height in pixels for each rectangle")
        items.append(tuple(values))
    if not items:
        raise ValueError("Enter at least one rectangle")
    return items


def variants(p):
    result = []
    for kind in p["variants"]:
        if kind == "grid":
            result.extend(f"grid_{i+1:02}" for i in range(int(p["columns"]) * int(p["rows"])))
        elif kind == "rect":
            result.extend(f"rect_{i+1:02}" for i in range(len(crop_rectangles(p))))
        else:
            result.append(kind)
    return result


def destinations(p, sheets):
    root = Path(p["output_path"]).resolve()
    if root.exists() and not root.is_dir():
        raise ValueError("The destination must be a directory")
    taken, result = set(), []
    for variant in variants(p):
        for fmt in p["to"]:
            pdf = fmt in ("pdf_print", "pdf_screen")
            bundle = p.get("bundle", "files") if pdf else "files"
            batches = defaultdict(list)
            for i, sheet in enumerate(sheets):
                group = sheet.group if bundle == "folders" else "All" if bundle == "all" else i
                batches[group].append(i)
            for group, indexes in batches.items():
                sheet = sheets[indexes[0]]
                folder = root
                if p["separate"] and bundle != "all":
                    folder /= sheet.group
                    if bundle == "files":
                        folder /= sheet.subdir
                if len(p["to"]) > 1:
                    folder /= fmt.upper()
                stem = sheet.stem if bundle == "files" else str(group)
                if variant != "sheet":
                    stem += "_" + variant
                ext = "pdf" if pdf else fmt
                path = folder / f"{stem}.{ext}"
                seq = 1
                while path in taken or os.path.lexists(path):
                    seq += 1
                    path = folder / f"{stem} ({seq}).{ext}"
                if not path.resolve().is_relative_to(root):
                    raise ValueError(f"Output outside destination: {path}")
                if any(parent.exists() and not parent.is_dir() for parent in path.parents):
                    raise ValueError(f"Output folder blocked by a file: {folder}")
                taken.add(path)
                result.append(Output(path, fmt, variant, tuple(indexes)))
    return result
