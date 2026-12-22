"""Delivery checks for files produced by this exporter. No conversion or uploads."""
from __future__ import annotations

from PIL import Image

LIMIT = 200_000_000


def evaluate(size, pages):
    issues = []
    if size > LIMIT:
        issues.append("больше 200 МБ")
    bad = [str(n) for n,pair in enumerate(pages,1)
           if not pair or len(pair)!=2 or not all(abs(float(d)-300)<=.05 for d in pair)]
    if not pages:
        issues.append("нет данных DPI")
    if bad:
        issues.append("проверь 300 DPI · " + ", ".join(bad))
    return dict(ok=not issues, bytes=size, dpi=pages, issues=issues)


def check_output(path, info):
    if info["format"] in ("pdf_screen", "pdf_print"):
        import pikepdf
        pages = []
        # The producer verifies image geometry and draws edge-to-edge without margins.
        with pikepdf.Pdf.open(path) as pdf:
            if len(pdf.pages)!=len(info["pages"]):
                raise ValueError("Incomplete PDF")
            for page,planned in zip(pdf.pages,info["pages"]):
                w,h = planned["pixels"]
                if info["format"]=="pdf_screen":
                    obj = next(iter(page.Resources.XObject.values()))
                    w,h = int(obj.Width),int(obj.Height)
                left,bottom,right,top = map(float,page.MediaBox)
                pages.append([72*w/(right-left),72*h/(top-bottom)])
    else:
        with Image.open(path) as image:
            # TIFF can return Pillow IFDRational values. Persist plain numbers in every report.
            dpi = image.info.get("dpi")
            pages = [[float(axis) for axis in dpi] if dpi else None]
    return evaluate(path.stat().st_size,pages)
