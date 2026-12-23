"""DWG workflows without a TrueView installation or network access."""
import io
import json
from pathlib import Path
from types import SimpleNamespace

import pymupdf as fitz
import pytest
from PIL import Image, ImageChops

from system_core.cad import bridge, service, output
from system_core.core.jobs import UserFacingError
from system_core.core import operation_model as model
from system_core.core.manifest import load_manifest


@pytest.fixture
def job(tmp_path):
    source = tmp_path / "input"
    source.mkdir()
    (source / "план.dwg").touch()
    app = tmp_path / "App/AudionImageTools.exe"
    app.parent.mkdir()
    app.touch()
    manifest = load_manifest(Path(__file__).resolve().parents[1] / "config/tool_manifest.yaml")
    node = next(op for op in model.all_nodes(manifest) if op.id == "cad_export")
    p = model.form_values(node)
    assert p["source_mode"] == "folders" and p["recursive"] and p["separate"]
    assert p["action"] == "export" and p["to"] == ["pdf"] and p["raster_dpi"] == "300"
    assert p["bundle"] == "single"
    p.update(input_path=str(source), output_path=str(tmp_path / "output"), folders=str(source))
    return SimpleNamespace(operation=SimpleNamespace(parameters=p), report_dir=tmp_path,
                           paths=SimpleNamespace(root=tmp_path, workspace=tmp_path / "work"),
                           log=lambda _: None, progress=lambda _: None, cancelled=lambda: False)


def drawing(*args):
    if args[1] == "--start":
        return {"viewer": "DWGTrueView.exe"}
    layout = dict(viewport=True, layers=["Оформление_Штамп"], inserts=[], text=True,
                  width=100, height=200, rectangles=[])
    return {"layouts": [dict(layout, name="А"), dict(layout, name="Б"),
                        dict(layout, name="Без рамки", layers=[])], "refs": []}


def test_plan_and_folder_lists(job, monkeypatch):
    p = job.operation.parameters
    root = Path(p["folders"])
    nested = root / "отдел"
    nested.mkdir()
    (nested / "второй.DWG").touch()
    (nested / "skip.bak").touch()
    p.update(folders=f'"{root}"\n"{root}"', action="plan")
    monkeypatch.setattr(bridge, "inspect", drawing)
    monkeypatch.setattr(bridge, "publish", lambda *a: pytest.fail("publisher started in plan"))
    data = service.run(job)
    assert data["sheet_count"] == 4 and not data["published"]
    assert data["drawings"][0]["omitted"] == ["Без рамки"]
    assert json.loads(Path(data["report"]).read_text(encoding="utf8"))["status"] == "planned"
    assert not Path(p["output_path"]).exists()
    p.update(recursive=False)
    assert service.run(job)["sheet_count"] == 2
    p.update(source_mode="files", files=[str(nested / "второй.DWG")], selection="names", layout_names="Б\nА")
    assert [s["name"] for s in service.run(job)["drawings"][0]["sheets"]] == ["Б", "А"]
    p.update(selection="all")
    assert service.run(job)["sheet_count"] == 3
    p.update(selection="names", layout_names="Нет такого листа")
    with pytest.raises(UserFacingError):
        service.run(job)


@pytest.mark.parametrize("bundle", ["single", "drawing"])
def test_all_formats_one_publish(job, monkeypatch, bundle):
    calls = []
    def publish(viewer, start, source, sheets, folder, *args):
        calls.append(source)
        folder.mkdir()
        path = folder / "sheets.pdf"
        with fitz.open() as doc:
            for rotation in (0, 270):
                page = doc.new_page(width=100, height=200)
                page.draw_rect((5, 5, 95, 195), color=(1, 0, 0))
                page.set_rotation(rotation)
            doc.save(path)
        return path
    monkeypatch.setattr(bridge, "publish", publish)
    monkeypatch.setattr(bridge, "inspect", drawing)
    p = job.operation.parameters
    p.update(bundle=bundle, to=["pdf", "png", "jpg", "raster_pdf"], raster_dpi="150", jpeg_quality=90)
    data = service.run(job)
    assert len(calls) == 1
    assert len(data["published"]) == (8 if bundle == "single" else 6)
    files = [Path(path) for path in data["published"]]
    png = [p for p in files if p.suffix == ".png"]
    assert [p.stem for p in png] == ["А", "Б"]
    rasters = [p for p in files if p.suffix == ".pdf" and "RASTER_PDF" in p.parts]
    vectors = [p for p in files if p.suffix == ".pdf" and "PDF" in p.parts]
    index = 0
    for raster, vector in zip(rasters, vectors):
        with fitz.open(raster) as doc, fitz.open(vector) as src:
            assert len(doc) == len(src) == (2 if bundle == "drawing" else 1)
            assert not src.get_ocgs()
            for page in doc:
                assert src[page.number].rect == page.rect
                assert src[page.number].get_drawings()
                image = doc.extract_image(page.get_images()[0][0])
                with Image.open(io.BytesIO(image["image"])) as im, Image.open(png[index]) as ref:
                    assert ImageChops.difference(im, ref).getbbox() is None
                index += 1
    assert index == 2
    with pytest.raises(UserFacingError, match="уже существует"):
        service.run(job)
    assert len(calls) == 1


def test_dsd_and_names(tmp_path):
    spec = bridge.dsd(tmp_path / "файл.dwg", [{"name": "А"}, {"name": "Б"}], tmp_path)
    assert "IncludeLayer=FALSE" in spec and "Type=6" in spec and "Layout=Б" in spec
    assert spec.index("Layout=А") < spec.index("Layout=Б")
    with pytest.raises(ValueError):
        bridge.dsd(tmp_path / "file.dwg", [{"name": "a\n[Target]"}], tmp_path)
    assert output.filename("../a:b") == "_a_b"
    assert output.filename("CON") == "_CON"


def test_cancel_and_conflicts(job, monkeypatch):
    monkeypatch.setattr(bridge, "inspect", drawing)
    job.cancelled = lambda: True
    with pytest.raises(UserFacingError, match="Остановлено"):
        service.run(job)
    job.cancelled = lambda: False
    job.operation.parameters["output_path"] = job.operation.parameters["folders"]
    with pytest.raises(UserFacingError):
        service.run(job)


def test_layered_volumes_and_tiff(job, monkeypatch):
    root = Path(job.operation.parameters["folders"])
    (root / "ещё.dwg").touch()
    monkeypatch.setattr(bridge, "inspect", drawing)
    calls = []

    def publish(viewer, start, src, sheets, folder, skip, check, note, layered):
        calls.append(layered)
        folder.mkdir()
        path = folder / "sheets.pdf"
        with fitz.open() as doc:
            oc = doc.add_ocg("Plan") if layered else 0
            if layered:
                hidden = doc.add_ocg("Hidden", on=False)
            for i in range(2):
                page = doc.new_page(width=100 + i * 20, height=200)
                page.draw_rect((0, 0, 40, 40), color=(1, 0, 0), fill=(1, 0, 0), oc=oc)
                if layered:
                    page.draw_rect((50, 0, 90, 40), fill=(0, 1, 0), oc=hidden)
            doc.save(path)
        return path

    monkeypatch.setattr(bridge, "publish", publish)
    p = job.operation.parameters
    p.update(bundle="queue", to=["pdf", "pdf_layers", "raster_pdf", "png", "tiff"], raster_dpi="150")
    progress = []
    logs = []
    job.progress = progress.append
    job.log = logs.append
    data = service.run(job)
    assert progress == sorted(progress) and max(progress) < 1
    assert all("[OK " not in line for line in logs[:next(i for i, line in enumerate(logs) if "TrueView" in line)])
    assert calls == [False, True, False, True]
    assert len(data["published"]) == 11 and len(data["volumes"]) == 3
    assert [v["pages"] for v in data["volumes"]] == [4, 4, 4]
    for v in data["volumes"]:
        with fitz.open(v["path"]) as doc:
            assert [p.rect.width for p in doc] == [100, 120, 100, 120]
            assert len(doc.get_ocgs()) == (4 if v["format"] == "pdf_layers" else 0)
            for page in doc:
                pix = page.get_pixmap()
                assert pix.pixel(10, 10) == (255, 0, 0) and pix.pixel(60, 10) == (255, 255, 255)
    for path in map(Path, data["published"]):
        if path.suffix == ".tif":
            png = path.parents[2] / "PNG" / path.parent.name / (path.stem + ".png")
            with Image.open(path) as im, Image.open(png) as expected:
                assert im.info["dpi"] == (150, 150)
                assert ImageChops.difference(im, expected).getbbox() is None

    p.update(bundle="single", to=["pdf_layers"])
    calls.clear()
    result = service.run(job)
    assert calls == [True, True] and len(result["published"]) == 4
    for path in result["published"]:
        with fitz.open(path) as doc:
            assert len(doc) == 1 and len(doc.get_ocgs()) == 2
    assert "IncludeLayer=TRUE" in bridge.dsd(root / "a.dwg", [{"name": "A"}], root, True)


def test_no_partial_volume(job, monkeypatch):
    root = Path(job.operation.parameters["folders"])
    (root / "extra.dwg").touch()
    monkeypatch.setattr(bridge, "inspect", drawing)

    def publish(viewer, start, src, sheets, folder, *args):
        if src.stem == "план":
            raise ValueError("Damaged input")
        folder.mkdir()
        with fitz.open() as doc:
            for _ in sheets:
                doc.new_page().insert_text((40, 40), "ok")
            doc.save(folder / "pages.pdf")
        return folder / "pages.pdf"

    monkeypatch.setattr(bridge, "publish", publish)
    job.operation.parameters.update(bundle="queue")
    with pytest.raises(UserFacingError):
        service.run(job)
    assert not list(Path(job.operation.parameters["output_path"]).rglob("*.pdf"))
