"""Change PDF print dimensions, keeping every raster at its native pixel size."""
from __future__ import annotations

import math
import tempfile
from collections import defaultdict
from decimal import Decimal
from pathlib import Path

import pikepdf

from .placements import Picture, Placement, Scan, discover_documents, pdf_image_size, pdf_refusal, scan_pdf
from .raise_dpi import Change, Outcome


def _protected(page) -> bool:
    return bool(page.obj.get("/Annots")) or "/VP" in page.obj or "/LGIDict" in page.obj


def _sheet_mm(page) -> tuple[float, float]:
    """Visible page at actual size, with CropBox, rotation and UserUnit applied."""
    x0, y0, x1, y1 = map(float, page.mediabox)
    a, b, c, d = map(float, page.cropbox)
    mm = float(page.obj.get("/UserUnit", 1)) * 25.4 / 72
    dims = ((min(x1, c) - max(x0, a)) * mm, (min(y1, d) - max(y0, b)) * mm)
    return dims[::-1] if int(page.obj.get("/Rotate", 0)) % 180 else dims


def sheet_preview(source: Path, dpi: int = 300, limit: int = 500) -> dict:
    """Read drawing matrices without decoding poster-sized rasters or writing a copy."""
    import pymupdf

    if not 1 <= dpi <= 2400:
        raise ValueError("DPI outside 1..2400")
    rows = []
    for path in discover_documents(source, ("pdf",)):
        name = path.name if source.is_file() else str(path.relative_to(source))
        if len(rows) >= limit:
            return {"sheets": rows, "truncated": True}
        try:
            if pdf_refusal(path):
                rows.append(dict(file=name, page=0, issue="refused"))
                continue
            with pikepdf.open(path) as pdf, pymupdf.open(path) as doc:
                for number, page in enumerate(doc, 1):
                    if len(rows) >= limit:
                        return {"sheets": rows, "truncated": True}
                    sheet = pdf.pages[number - 1]
                    w, h = _sheet_mm(sheet)
                    ppies = [Placement(path, "", Picture("", (info["width"], info["height"])),
                                       pdf_image_size(info)).ppi for info in page.get_image_info()]
                    if any(not v or not math.isfinite(v) for v in ppies) or min(w, h) <= 0:
                        rows.append(dict(file=name, page=number, issue="unknown"))
                        continue
                    ppi = min(ppies, default=0)
                    factor = ppi / dpi if ppi else 1
                    x0, y0, x1, y1 = map(float, sheet.mediabox)
                    rows.append(dict(file=name, page=number, width_mm=w, height_mm=h, ppi=ppi,
                                     factor=factor, after_width_mm=w * factor, after_height_mm=h * factor,
                                     protected=_protected(sheet), min_factor=1 / min(x1-x0, y1-y0),
                                     max_factor=14400 / max(x1-x0, y1-y0)))
        except Exception:
            rows.append(dict(file=name, page=0, issue="unreadable"))
    return {"sheets": rows, "truncated": False}


def _scale_sheet(page, factor: float) -> None:
    # Coordinates of links, form fields and geographic viewports live outside the
    # content stream. Do not silently detach them from the drawing.
    if _protected(page):
        raise ValueError("annotations or geospatial coordinates require a separate transform")
    scale = Decimal(f"{factor:.12f}")
    # Resolve inherited boxes before changing MediaBox. Missing boxes keep their defaults.
    boxes = {key: page.obj[key] for key in ("/CropBox", "/BleedBox", "/TrimBox", "/ArtBox") if key in page.obj}
    boxes["/MediaBox"] = page.mediabox
    for key, box in boxes.items():
        page.obj[key] = pikepdf.Array([Decimal(str(x)) * scale for x in box])
    left, bottom, right, top = map(float, page.mediabox)
    if min(right - left, top - bottom) < 1 or max(right - left, top - bottom) > 14400:
        raise ValueError("resulting PDF page outside 1..14400 points")
    matrix = f"q\n{scale:f} 0 0 {scale:f} 0 0 cm\n".encode("ascii")
    page.contents_add(matrix, prepend=True)
    page.contents_add(b"\nQ\n")


def _check_copy(original: Scan, copy: Path, factors: dict[str, float], dpi: int) -> None:
    after = scan_pdf(copy)
    if after.refusal or len(original.placements) != len(after.placements):
        raise ValueError(after.refusal or "number of drawings changed")
    with pikepdf.open(original.document) as a, pikepdf.open(copy) as b:
        if b.check_pdf_syntax() or len(a.pages) != len(b.pages):
            raise ValueError("PDF syntax or page count changed")
        checked = set()
        for old, new in zip(original.placements, after.placements):
            if (old.place != new.place or old.picture.pixels != new.picture.pixels or
                    not new.ppi or not math.isclose(new.ppi, old.ppi / factors[old.place], rel_tol=2e-6) or
                    new.ppi < dpi - 0.001):
                raise ValueError(f"{old.place}: unexpected placement or resolution")
            pair = old.picture.part, new.picture.part
            if pair in checked or pair == ("inline", "inline"):
                continue
            checked.add(pair)
            x, y = (doc.get_object((int(part.split()[1]), 0)) for doc, part in zip((a, b), pair))
            # qpdf may losslessly compress a previously unfiltered image.
            if x.read_raw_bytes() != y.read_raw_bytes() and ("/Filter" in x or x.read_bytes() != y.read_bytes()):
                raise ValueError(f"{old.place}: raster data changed")


def scale_pages(found: Scan, output: Path, dpi: int, step=None) -> Outcome:
    """Set each sheet's lowest effective PPI. Publish only a fully verified copy."""
    if found.kind != "pdf" or not found.placements or dpi <= 0 or output.resolve() == found.document.resolve():
        return Outcome(found.document, None, "refused", "requires a PDF with raster images, positive DPI and a separate output")
    result = Outcome(found.document, output)
    by_page = defaultdict(list)
    for placement in found.placements:
        if not placement.ppi or not math.isfinite(placement.ppi):
            return Outcome(found.document, None, "refused", f"{placement.place}: image size is unknown")
        by_page[placement.place].append(placement)
    factors = {}
    try:
        output.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=output.parent, prefix=".dpi-") as work:
            copy = Path(work) / "check.pdf"
            with pikepdf.open(found.document) as doc:
                for number, page in enumerate(doc.pages, 1):
                    name = f"page {number}"
                    if name not in by_page:
                        result.notes.append(f"{name}: no raster, unchanged")
                        continue
                    group = by_page[name]
                    factor = min(p.ppi for p in group) / dpi
                    factors[name] = factor
                    before = _sheet_mm(page)
                    if factor != 1:
                        _scale_sheet(page, factor)
                    after = _sheet_mm(page)
                    result.notes.append(f"{name}: {before[0]:.1f} x {before[1]:.1f} -> "
                                        f"{after[0]:.1f} x {after[1]:.1f} mm" + (", scale changed" if factor != 1 else ""))
                    for p in group:
                        size = p.picture.pixels
                        result.changes.append(Change(f"{name} {p.picture.part}", f"page scale {factor:.8g}",
                                                     size, size, p.ppi, p.ppi / factor, p.picture.stored, p.picture.stored))
                doc.save(copy)
            _check_copy(found, copy, factors, dpi)
            result.check(True, f"page size set for {len(factors)} sheets at {dpi} ppi, raster dimensions and streams preserved")
            if step:
                for _ in found.pictures:
                    step()
            copy.replace(output)
        return result
    except Exception as error:
        return Outcome(found.document, None, "failed", f"{type(error).__name__}: {error}")
