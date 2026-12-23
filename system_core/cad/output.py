"""Prepare and verify all formats for one drawing before publishing files."""
from pathlib import Path, PureWindowsPath
import re
import shutil
import tempfile

import img2pdf
import pikepdf
import pymupdf as fitz

from system_core.image_tools.pdf_utils import _render_page
from system_core.mapinfo.queue import unique


def filename(name):
    clean = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name).strip(" .")[:130].rstrip(" .")
    if not clean:
        return "Лист"
    return "_" + clean if PureWindowsPath(clean).is_reserved() else clean


PDF_FORMATS = {"pdf", "pdf_layers", "raster_pdf"}


def destinations(base, name, sheets, p):
    taken = set()
    titles = [unique(filename(s["name"]), taken) for s in sheets] if len(sheets) > 1 else [name]
    items = []
    for fmt in p["to"]:
        ext = "pdf" if fmt in PDF_FORMATS else "tif" if fmt == "tiff" else fmt
        together = ext == "pdf" and p.get("bundle") in ("drawing", "queue")
        directory = base / fmt.upper()
        if not together and len(sheets) > 1:
            directory /= name
        for pos, title in enumerate([name] if together else titles):
            items.append({"format": fmt, "page": None if together else pos,
                          "path": str(directory / f"{title}.{ext}")})
    return items


def verify(doc, count, layered=False):
    if len(doc.pages) != count:
        raise ValueError(f"PDF — ожидалось страниц {count}, получено {len(doc.pages)}")
    groups = doc.Root.get("/OCProperties", {}).get("/OCGs")
    if layered:
        if not groups or any(g.get("/Type") != "/OCG" for g in groups):
            raise ValueError("TrueView не передал переключаемые слои PDF")
        return
    if groups or any(
            isinstance(o, pikepdf.Dictionary) and str(o.get("/Type")) in ("/OCG", "/OCMD")
            for o in doc.objects):
        raise ValueError("PDF содержит переключаемые слои")


def append_layers(out, doc, pages, title=None):
    # Import the catalog and pages from the same source to keep OCG references shared.
    out.pages.extend(pages)
    oc = out.copy_foreign(doc.make_indirect(doc.Root.OCProperties))
    if title is None:
        out.Root.OCProperties = oc
        return
    if "/OCProperties" not in out.Root:
        out.Root.OCProperties = pikepdf.Dictionary(OCGs=[], D=pikepdf.Dictionary(Order=[], OFF=[]))
    root = out.Root.OCProperties
    config = oc.get("/D", {})
    root.OCGs.extend(oc.OCGs)
    order = config.get("/Order") or oc.OCGs
    root.D.Order.append(pikepdf.Array([title, *order]))
    # A queue has one default configuration. Normalize each drawing to BaseState ON.
    if config.get("/BaseState") == "/OFF":
        enabled = {g.objgen for g in config.get("/ON", [])}
        root.D.OFF.extend([g for g in oc.OCGs if g.objgen not in enabled])
    else:
        root.D.OFF.extend(config.get("/OFF", []))
    for key in ("/RBGroups", "/Locked", "/AS"):
        if key in config:
            if key not in root.D:
                root.D[key] = pikepdf.Array()
            root.D[key].extend(config[key])


def assemble(volume, jobs, stage, check):
    layered = volume["format"] == "pdf_layers"
    count = 0
    with pikepdf.new() as out:
        for job in jobs:
            check()
            part = next(i for i in job["outputs"] if i["format"] == volume["format"])
            with pikepdf.open(part["stage"]) as source:
                verify(source, len(job["sheets"]), layered)
                if layered:
                    append_layers(out, source, source.pages, Path(job["dwg"]).stem)
                else:
                    out.pages.extend(source.pages)
                count += len(source.pages)
        check()
        out.save(stage, object_stream_mode=pikepdf.ObjectStreamMode.generate)
    with pikepdf.open(stage) as result:
        verify(result, count, layered)
    volume.update(stage=str(stage), bytes=stage.stat().st_size, pages=count)


def prepare_layers(pdf, job, check):
    with pikepdf.open(pdf) as doc:
        verify(doc, len(job["sheets"]), True)
        for index, item in enumerate(job["outputs"]):
            if item["format"] != "pdf_layers":
                continue
            check()
            stage = pdf.parent / f"layers-{index}.pdf"
            pos = item["page"]
            if pos is None:
                stage = pdf
            else:
                with pikepdf.new() as out:
                    append_layers(out, doc, [doc.pages[pos]])
                    out.save(stage)
                with pikepdf.open(stage) as part:
                    verify(part, 1, True)
            item.update(stage=str(stage), bytes=stage.stat().st_size)


def prepare(pdf, job, p, check, warn, layered=False):
    sheets = job["sheets"]
    if layered:
        prepare_layers(pdf, job, check)
    items = [] if layered else [item for item in job["outputs"] if item["format"] != "pdf_layers"]
    for i, item in enumerate(items):
        item["stage"] = str(pdf.parent / f"result-{i}.{Path(item['path']).suffix[1:]}")
    if not layered:
        with pikepdf.open(pdf) as doc:
            verify(doc, len(sheets))
            for item in items:
                if item["format"] != "pdf":
                    continue
                check()
                with pikepdf.new() as out:
                    if item["page"] is None:
                        out.pages.extend(doc.pages)
                    else:
                        out.pages.append(doc.pages[item["page"]])
                    out.save(item["stage"], object_stream_mode=pikepdf.ObjectStreamMode.generate)
    pngs, sizes = [], []
    with fitz.open(pdf) as doc:
        for n, (sheet, page) in enumerate(zip(sheets, doc)):
            check()
            rect = page.rect
            size = [round(v*25.4/72, 2) for v in (rect.width, rect.height)]
            if layered and "pdf_mm" in sheet and sheet["pdf_mm"] != size:
                raise ValueError(f"Different page sizes across PDF variants: {sheet['name']}")
            sheet["pdf_mm"] = size
            if max(abs(a-b) for a, b in zip(sorted(size), sorted(sheet["mm"]))) > 1:
                warn(f"{sheet['name']} — размер DWG {sheet['mm']} мм, PDF {size} мм. Проверь масштаб.")
            if not page.get_contents():
                raise ValueError(f"Пустая страница PDF — {sheet['name']}")
            scale = 600 / max(rect.width, rect.height)
            thumb = page.get_pixmap(matrix=fitz.Matrix(scale, scale))
            if min(thumb.samples) == 255:
                raise ValueError(f"Белая страница PDF — {sheet['name']}")
            if layered or not set(p["to"]) - {"pdf", "pdf_layers"}:
                continue
            dpi = int(p["raster_dpi"])
            png = pdf.parent / f"sheet-{n}.png"
            pngs.append(png)
            sizes.append((rect.width, rect.height))
            with _render_page(page, dpi) as image:
                check()
                if image.getextrema() == ((255, 255),)*3:
                    raise ValueError(f"Белая страница при {dpi} DPI — {sheet['name']}")
                if {"png", "raster_pdf"} & set(p["to"]):
                    image.save(png, dpi=(dpi, dpi), compress_level=3)
                for item in items:
                    if item["page"] == n and item["format"] == "tiff":
                        image.save(item["stage"], format="TIFF", compression="tiff_deflate", dpi=(dpi, dpi))
                    if item["page"] == n and item["format"] == "jpg":
                        image.save(item["stage"], quality=int(p["jpeg_quality"]), dpi=(dpi, dpi), subsampling=0)
                    if item["page"] == n and item["format"] == "png":
                        item["stage"] = str(png)
    if layered:
        return
    for item in items:
        check()
        pos = item["page"]
        if item["format"] == "raster_pdf":
            selected = pngs if pos is None else [pngs[pos]]
            # Keep the exact paper size despite rounding raster dimensions to whole pixels.
            pages = iter(sizes if pos is None else [sizes[pos]])
            def original_size(width, height, resolution):
                return next(pages) * 2
            with open(item["stage"], "wb") as out:
                img2pdf.convert(*(str(f) for f in selected), outputstream=out,
                                layout_fun=original_size)
        if item["format"] in ("pdf", "raster_pdf"):
            with pikepdf.open(item["stage"]) as made:
                verify(made, len(sheets) if pos is None else 1)
        item["bytes"] = Path(item["stage"]).stat().st_size
        if not item["bytes"]:
            raise ValueError(f"Пустой файл — {item['path']}")


def deliver(item, target):
    dest = Path(item["path"])
    if not dest.resolve().is_relative_to(target):
        raise ValueError(f"Путь за пределами назначения — {dest}")
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=dest.parent, delete=False, suffix=".part") as tmp:
        draft = Path(tmp.name)
    try:
        shutil.copyfile(item["stage"], draft)
        if draft.stat().st_size != item["bytes"]:
            raise IOError(str(dest))
        # Windows rename fails if another process created the target first.
        draft.rename(dest)
    finally:
        draft.unlink(missing_ok=True)
    item.pop("stage")
    item["published"] = True
