from pathlib import Path
from types import SimpleNamespace

import pikepdf
import pymupdf as fitz
import pytest

from system_core.core import operation_model as model
from system_core.core.jobs import UserFacingError
from system_core.core.manifest import load_manifest
from system_core.documents import pdf_rasterize as raster


def test_default_resolution():
    manifest = load_manifest(Path(__file__).resolve().parents[1] / "config/tool_manifest.yaml")
    node = next(op for op in model.all_nodes(manifest) if op.id == "pdf_rasterize")
    assert model.form_values(node)["dpi"] == "200"


def test_geometry_and_default_visibility(tmp_path):
    source = tmp_path / "layers.pdf"
    target = tmp_path / "raster.pdf"
    with fitz.open() as doc:
        hidden = doc.add_ocg("Hidden", on=False)
        for rotation in (0, 90, 180, 270):
            page = doc.new_page(width=200, height=300)
            page.draw_rect((20, 35, 60, 75), fill=(1, 0, 0))
            page.draw_rect((90, 35, 130, 75), fill=(0, 1, 0), oc=hidden)
            page.set_cropbox(fitz.Rect(10, 20, 175, 260))
            page.set_rotation(rotation)
            doc.xref_set_key(page.xref, "UserUnit", "2")
        doc.new_page(width=200, height=1800)
        doc.save(source)
    original = source.read_bytes()
    assert raster.rasterize(source, target, 200, lambda: None, lambda _: None) == 5
    assert original == source.read_bytes()
    with fitz.open(source) as before, fitz.open(target) as after:
        assert not after.get_ocgs()
        for n, page in enumerate(after):
            assert (page.rect, page.rotation, page.mediabox, page.cropbox) == (
                before[n].rect, before[n].rotation, before[n].mediabox, before[n].cropbox)
            assert len(page.get_images()) == 1 and not page.get_drawings()
            page.set_rotation(0)
            assert page.get_images()[0][2:4] == (round(page.rect.width * 200 / 72), round(page.rect.height * 200 / 72))
            if n < 4:
                pix = page.get_pixmap()
                assert pix.pixel(55, 65) == (255, 0, 0)
                assert pix.pixel(200, 65) == (255, 255, 255)


def test_folder_cancel_and_refusal(tmp_path):
    src, dest = tmp_path / "in", tmp_path / "out"
    (src / "nested").mkdir(parents=True)
    with pikepdf.new() as pdf:
        pdf.add_blank_page(page_size=(72, 72))
        pdf.save(src / "nested/one.pdf")
        pdf.save(src / "protected.pdf", encryption=pikepdf.Encryption(owner="owner", user="secret"))
    settings = {"input_path": str(src), "output_path": str(dest), "dpi": "200"}
    ctx = SimpleNamespace(operation=SimpleNamespace(parameters=settings),
                          cancelled=lambda: False, log=lambda _: None, progress=lambda _: None)
    with pytest.raises(UserFacingError, match="Failed PDFs"):
        raster.run(ctx)
    assert not (dest / "protected.pdf").exists()
    assert (dest / "nested/one.pdf").exists()
    settings["input_path"] = str(src / "nested/one.pdf")
    ctx.cancelled = lambda: True
    with pytest.raises(UserFacingError, match="Cancelled"):
        raster.run(ctx)
    assert not (dest / "one.pdf").exists()
    ctx.cancelled = lambda: False
    assert raster.run(ctx)["files"][0]["pages"] == 1
    with pytest.raises(UserFacingError):
        raster.run(ctx)
