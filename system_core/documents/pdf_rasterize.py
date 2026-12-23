"""Render default PDF visibility into one lossless RGB image per page."""
from pathlib import Path
import tempfile
import zlib

import pikepdf
import pymupdf as fitz

from system_core.core.jobs import UserFacingError
from system_core.core.paths import routes_cross
from system_core.core.lines import item
from system_core.documents.placements import pdf_refusal
from system_core.image_tools.pdf_utils import discover_pdfs


def _pixels(page, dpi, check):
    # Render unrotated. The output page carries its own /Rotate and /UserUnit.
    page.set_rotation(0)
    rect = page.rect
    w, h = (max(1, round(length * dpi / 72)) for length in (rect.width, rect.height))
    matrix = fitz.Matrix(w / rect.width, h / rect.height)
    view = page.get_displaylist()
    compressor = zlib.compressobj(4)
    chunks = []
    # Render overlapping bands and compress the interior rows in order.
    step = max(1, min(4096, 8_000_000 // w))
    for y in range(0, h, step):
        check()
        end = min(y + step, h)
        clip = fitz.Rect(0, max(y - 4, 0), w, min(h, end + 4)) * ~matrix
        pix = view.get_pixmap(matrix=matrix, clip=clip, colorspace=fitz.csRGB, alpha=False)
        if pix.x or pix.y > y or pix.y + pix.height < end or pix.width < w:
            raise ValueError("Incomplete raster band")
        start = (y - pix.y) * pix.stride
        data = pix.samples_mv
        if pix.stride == w * 3:
            chunks.append(compressor.compress(data[start:start + (end - y) * pix.stride]))
        else:
            for row in range(end - y):
                offset = start + row * pix.stride
                chunks.append(compressor.compress(data[offset:offset + w * 3]))
        del data, pix
    chunks.append(compressor.flush())
    return w, h, b"".join(chunks)


def _box(values):
    return tuple(float(n) for n in values)


def rasterize(source, dest, dpi, check, log):
    refusal = pdf_refusal(source)
    if refusal:
        raise ValueError(refusal)
    expected = []
    with pikepdf.open(source) as src, fitz.open(source) as pdf, pikepdf.new() as out:
        if not len(pdf) or len(pdf) != len(src.pages):
            raise ValueError("PDF page count mismatch")
        for n, original in enumerate(src.pages):
            check()
            media = _box(original.mediabox)
            x0, y0, x1, y1 = _box(original.cropbox)
            crop = (max(media[0], x0), max(media[1], y0), min(media[2], x1), min(media[3], y1))
            x, y, right, top = crop
            if x >= right or y >= top:
                raise ValueError(f"Empty CropBox on page {n + 1}")
            page = pdf[n]
            unit = float(original.obj.get("/UserUnit", 1))
            angle = page.rotation
            w, h, compressed = _pixels(page, dpi, check)
            image = out.make_stream(compressed, Type=pikepdf.Name.XObject, Subtype=pikepdf.Name.Image,
                                    Width=w, Height=h, ColorSpace=pikepdf.Name.DeviceRGB,
                                    BitsPerComponent=8, Filter=pikepdf.Name.FlateDecode)
            target = out.add_blank_page()
            target.MediaBox = list(media)
            target.CropBox = list(crop)
            target.Rotate = angle
            if unit != 1:
                target.UserUnit = unit
            for key in ("/BleedBox", "/TrimBox", "/ArtBox"):
                if key in original.obj:
                    target.obj[key] = list(_box(original.obj[key]))
            target.Resources = pikepdf.Dictionary(XObject=pikepdf.Dictionary(Im=image))
            target.Contents = out.make_stream(
                f"q {right-x:.8f} 0 0 {top-y:.8f} {x:.8f} {y:.8f} cm /Im Do Q".encode("ascii"))
            expected.append((media, crop, angle, unit, w, h))
            scale = unit * 25.4 / 72
            log(f"{source.name} · {n+1}/{len(pdf)} · {w} × {h} px · {dpi} DPI · {angle}° · "
                f"MediaBox {(media[2]-media[0])*scale:.2f} × {(media[3]-media[1])*scale:.2f} mm · "
                f"CropBox {(right-x)*scale:.2f} × {(top-y)*scale:.2f} mm")
        check()
        out.save(dest, min_version="1.6")
    with pikepdf.open(dest) as made:
        if len(made.pages) != len(expected):
            raise ValueError("Incomplete PDF")
        for page, (media, crop, angle, unit, w, h) in zip(made.pages, expected):
            check()
            im = page.Resources.XObject.Im
            if (int(im.Width), int(im.Height)) != (w, h) or int(page.Rotate) != angle or any(
                    abs(a-b) > 0.00001 for a, b in zip(_box(page.mediabox) + _box(page.cropbox) +
                    (float(page.obj.get("/UserUnit", 1)),), media + crop + (unit,))):
                raise ValueError("PDF geometry mismatch")
    return len(expected)


def run(ctx):
    p = ctx.operation.parameters
    source = Path(p["input_path"]).resolve()
    target = Path(p["output_path"]).resolve()
    dpi = int(p["dpi"])
    conflict = routes_cross(source, target)
    if conflict:
        raise UserFacingError(conflict)
    docs = discover_pdfs(source)
    if not docs:
        raise UserFacingError("No PDF files found")
    data = {"dpi": dpi, "files": [], "errors": []}

    def check():
        if ctx.cancelled():
            raise InterruptedError("Cancelled")

    for n, path in enumerate(docs, 1):
        try:
            check()
            dest = target / (path.name if source.is_file() else path.relative_to(source))
            if not dest.resolve().is_relative_to(target) or dest.exists():
                raise ValueError(f"Output unavailable or already exists: {dest}")
            dest.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(dir=dest.parent) as folder:
                draft = Path(folder) / "pages.pdf"
                count = rasterize(path, draft, dpi, check, ctx.log)
                check()
                draft.rename(dest)
            data["files"].append({"source": str(path), "path": str(dest), "pages": count,
                                  "source_bytes": path.stat().st_size, "bytes": dest.stat().st_size})
            ctx.log(item("OK", str(dest), f"{count} pages", n, len(docs)))
        except InterruptedError as exc:
            raise UserFacingError(str(exc), data) from exc
        except Exception as exc:
            data["errors"].append(f"{path}: {exc}")
            ctx.log("[ERR] " + data["errors"][-1])
        ctx.progress(n / len(docs))
    if data["errors"]:
        raise UserFacingError(f"Failed PDFs: {len(data['errors'])}", data)
    return data
