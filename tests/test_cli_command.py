"""The console command, run as a caller runs it.

Every case starts system_core\\cli.py of a stand - a copy of the configuration and of the engine in
a temporary folder - so the journals and reports of a run never land in the project.
"""
from __future__ import annotations

import json
import random
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any

import pytest
import pymupdf
from PIL import Image

PROJECT = Path(__file__).resolve().parent.parent
CONTROL = "::image::"


@pytest.fixture(scope="module")
def stand(tmp_path_factory: pytest.TempPathFactory) -> Path:
    root = tmp_path_factory.mktemp("command")
    shutil.copytree(PROJECT / "config", root / "config")
    shutil.copytree(PROJECT / "system_core", root / "system_core",
                    ignore=shutil.ignore_patterns("__pycache__", "jpegtran", "license"))
    return root


@pytest.fixture()
def pictures(tmp_path: Path) -> tuple[Path, Path]:
    source, target = tmp_path / "in", tmp_path / "out"
    (source / "sub").mkdir(parents=True)
    colour = random.Random(5)
    for number in range(6):
        picture = Image.new("RGB", (300, 200), (colour.randrange(256), colour.randrange(256), colour.randrange(256)))
        picture.save((source / "sub" if number > 3 else source) / f"p{number}.jpg", quality=90, dpi=(96, 96))
    return source, target


def cli(stand: Path, *args: str, cwd: Path | None = None) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-u", str(stand / "system_core" / "cli.py"), *args], cwd=str(cwd or stand),
                          capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)


def service_lines(output: str) -> list[dict[str, Any]]:
    return [json.loads(line[len(CONTROL):]) for line in output.splitlines() if line.startswith(CONTROL)]


def test_trim_folders_pdf_preset(stand: Path, tmp_path: Path) -> None:
    source = tmp_path / "Проект"
    first, second = source / "Листы", source / "Ещё" / "Листы"
    for folder in (first, second):
        folder.mkdir(parents=True)
    for number, dpi in [(1, 150), (10, 300), (2, 200)]:
        image = Image.new("RGB", (78, 60), "white")
        # A near-white frame tests exact trimming, even at a difference of one.
        image.paste((254, 254, 254), (4, 5, 74, 55))
        image.paste((number, 20, 30), (5, 6, 73, 54))
        image.save(first / f"{number}_лист.png", dpi=(dpi, dpi))
    Image.new("RGB", (48, 36), "green").save(second / "лист.png", dpi=(300, 300))
    before = {p: p.read_bytes() for p in source.rglob("*.png")}
    existing = tmp_path / "Листы.pdf"
    existing.write_bytes(b"previous result")
    done = cli(stand, "run", "--operation", "trim_folders_pdf", "--source", str(source), "--target", str(tmp_path))
    assert done.returncode == 0, done.stdout + done.stderr
    assert before == {p: p.read_bytes() for p in source.rglob("*.png")}
    assert existing.read_bytes() == b"previous result"
    books = sorted(tmp_path.glob("Листы (*).pdf"))
    assert len(books) == 2 and not list(tmp_path.glob(".audion-*"))
    counts = []
    for book in books:
        with pymupdf.open(book) as doc:
            counts.append(len(doc))
            if len(doc) == 1:
                continue
            for page, (number, dpi) in zip(doc, [(1, 150), (2, 200), (10, 300)], strict=True):
                assert page.rect.width == pytest.approx(70 * 72 / dpi, abs=0.001)
                assert page.rect.height == pytest.approx(50 * 72 / dpi, abs=0.001)
                (raster,) = page.get_images()
                assert raster[8] == "FlateDecode"
                pix = pymupdf.Pixmap(doc, raster[0])
                assert (pix.width, pix.height) == (70, 50)
                assert pix.pixel(0, 0) == (254, 254, 254)
                assert pix.pixel(10, 10) == (number, 20, 30)
    assert sorted(counts) == [1, 3]


def test_trim_folders_pdf_refuses_incomplete_book_and_nested_output(stand: Path, tmp_path: Path) -> None:
    src = tmp_path / "Photos"
    src.mkdir()
    Image.new("RGB", (64, 32)).save(src / "1.png")
    (src / "2.png").write_bytes(b"corrupt")
    for target in [src, src / "result", tmp_path]:
        run = cli(stand, "run", "--operation", "trim_folders_pdf", "--source", str(src), "--target", str(target))
        assert run.returncode != 0
    assert not list(tmp_path.rglob("*.pdf"))
    assert not list(tmp_path.rglob(".audion-*"))
    assert not (src / "result").exists()


def files(folder: Path) -> list[str]:
    return sorted(path.relative_to(folder).as_posix() for path in folder.rglob("*") if path.is_file()) if folder.exists() else []


def test_describe_tells_the_whole_manifest(stand: Path) -> None:
    done = cli(stand, "describe")
    assert done.returncode == 0
    told = json.loads(done.stdout)
    assert told["operations"] == 62 and told["language"] == "en"
    assert told["version"] == json.loads((PROJECT / "config" / "version.json").read_text(encoding="utf-8"))["version"]
    size = next(node for node in told["nodes"] if node["id"] == "size")
    first = size["children"][0]
    routes = {field["id"]: field["route"] for field in first["fields"]}
    assert routes["input_path"] == "source" and routes["output_path"] == "target" and routes["scale_mode"] == ""
    assert cli(stand, "version").stdout.strip() == told["version"]
    # The layout of the window comes with it, including the service of the header.
    layout = told["layout"]
    pdf = next(section for section in layout["sections"] if section["id"] == "pdf")
    preset = next(op for page in pdf["pages"] for op in page["operations"] if op["id"] == "trim_folders_pdf")
    raster = next(op for page in pdf["pages"] for op in page["operations"] if op["id"] == "pdf_rasterize")
    assert not raster["direct"]
    assert not preset["direct"] and not preset["fields"]
    assert [effect["text_ru"] for effect in preset["effects"]] == ["Без потерь", "Берём исходный DPI", "По PDF на папку"]
    assert len(layout["sections"]) == 11 and [node["id"] for node in layout["service"]] == ["formats", "info", "doctor"]
    # A page is an operation with its form; the Source and the Target are not fields of a form.
    page = next(section for section in layout["sections"] if section["id"] == "size")["pages"][0]
    form = page["operations"][0]
    assert (page["id"], page["row"], form["direct"]) == ("downscale_percent", "images", False)
    assert form["file_settings"] is True
    assert "input_path" not in {field["id"] for field in form["fields"]}
    tones = {option["value"]: option["tone"] for field in form["fields"] if field["id"] == "scale_mode" for option in field["options"]}
    assert tones == {"percent-25": "process", "percent-50": "process", "custom": "warn", "target-mb": "warn"}
    # The quick buttons of conversion stand on its page and run at once.
    quick = [node["id"] for node in layout["sections"][0]["pages"][0]["operations"] if node["direct"]]
    assert quick == ["quick_jpg_75", "quick_png", "quick_gray_png", "quick_2160_jpg", "quick_169_jpg"]


def test_an_operation_runs_and_tells_how_far_it_is(stand: Path, pictures: tuple[Path, Path], tmp_path: Path) -> None:
    source, target = pictures
    result = tmp_path / "result.json"
    done = cli(stand, "run", "--operation", "downscale_percent", "--source", str(source), "--target", str(target),
               "--live", "--result", str(result))
    assert done.returncode == 0, done.stdout[-1500:] + done.stderr[-500:]
    told = service_lines(done.stdout)
    assert "started" in told[0] and told[-1]["finished"]["outcome"] == "done"
    shares = [line["progress"] for line in told if "progress" in line]
    assert shares == sorted(shares) and shares[-1] == 1.0, f"the share done never goes back: {shares}"
    pulses = [line["activity"] for line in told if "activity" in line]
    assert pulses and pulses[-1].startswith("Processing: 100% · 6 / 6")
    assert not any("%|" in line for line in done.stdout.splitlines()), "the bar of the engine is told as progress, not as lines"
    assert "deprecated" not in done.stdout
    assert files(target) == ["p0.png", "p1.png", "p2.png", "p3.png", "sub/p4.png", "sub/p5.png"]
    outcome = json.loads(result.read_text(encoding="utf-8"))
    assert (outcome["outcome"], outcome["ok"], outcome["operation"]) == ("done", True, "downscale_percent")


def test_downscale_uses_individual_scales_and_formats(stand: Path, pictures: tuple[Path, Path], tmp_path: Path) -> None:
    source, target = pictures
    plan = tmp_path / "individual.json"
    plan.write_text(json.dumps({
        "p0.jpg": {"scale_mode": "percent-50"},
        "p3.jpg": {"scale_mode": "target-mb", "target_mb": 0.1, "to": "jpg"},
        "sub/p4.jpg": {"scale_mode": "custom", "custom_percent": 80, "to": "jpg", "jpeg_quality": 75},
    }), encoding="utf-8")
    done = cli(stand, "run", "--operation", "downscale_percent", "--source", str(source), "--target", str(target),
               "--set", "scale_mode=percent-25", "--file-params", str(plan), "--live")
    assert done.returncode == 0, done.stdout + done.stderr
    assert files(target) == ["p0.png", "p1.png", "p2.png", "p3.jpg", "sub/p4.jpg", "sub/p5.png"]
    expected = {"p0.png": (150, 100), "p1.png": (75, 50), "p3.jpg": (300, 200), "sub/p4.jpg": (240, 160)}
    for name, size in expected.items():
        with Image.open(target / name) as image:
            assert image.size == size
    shares = [line["progress"] for line in service_lines(done.stdout) if "progress" in line]
    assert shares == sorted(shares) and shares[-1] == 1.0


@pytest.mark.parametrize("changes", [
    {"../p0.jpg": {"scale_mode": "percent-25"}},
    {"p0.jpg": {"output_path": "other"}},
    {"p0.jpg": {"scale_mode": "custom", "custom_percent": 401}},
])
def test_invalid_file_settings_are_refused_before_running(
        stand: Path, pictures: tuple[Path, Path], tmp_path: Path, changes: dict[str, Any]) -> None:
    source, target = pictures
    plan = tmp_path / "individual.json"
    plan.write_text(json.dumps(changes), encoding="utf-8")
    done = cli(stand, "run", "--operation", "downscale_percent", "--source", str(source), "--target", str(target),
               "--file-params", str(plan))
    assert done.returncode == 2
    assert not target.exists() and not service_lines(done.stdout)


def test_a_batch_is_one_live_line_for_the_window_and_every_line_for_a_console(stand: Path, pictures: tuple[Path, Path], tmp_path: Path) -> None:
    source, target = pictures
    done = cli(stand, "run", "--operation", "quick_strip_meta", "--source", str(source), "--target", str(target), "--live")
    assert done.returncode == 0, done.stdout[-1500:]
    journal = [line for line in done.stdout.splitlines() if not line.startswith(CONTROL)]
    assert not any(line.startswith("[OK") for line in journal), journal
    assert not any(line.startswith("Parameters:") for line in journal), "the parameters stay in the log file"
    assert any(line.startswith("6 of 6 pictures without EXIF and GPS") for line in journal), journal
    pulses = [line["activity"] for line in service_lines(done.stdout) if "activity" in line]
    assert pulses and pulses[-1].startswith("Processing: 100% · 6 / 6") and pulses[-1].endswith(".jpg"), pulses
    # The log file of the operation keeps every line, without colour codes.
    log = max((stand / "logs").glob("*_quick_strip_meta.log"), key=lambda path: path.stat().st_mtime).read_text(encoding="utf-8")
    assert log.count("[OK ") == 6 and "\x1b" not in log
    console = cli(stand, "run", "--operation", "quick_strip_meta", "--source", str(source), "--target", str(tmp_path / "again"))
    assert sum(1 for line in console.stdout.splitlines() if line.startswith("[OK ")) == 6
    assert "\x1b" not in console.stdout, "a pipe that did not ask for colours gets the text alone"


def test_a_console_gets_the_bar_as_before(stand: Path, pictures: tuple[Path, Path]) -> None:
    source, target = pictures
    done = cli(stand, "run", "--operation", "downscale_percent", "--source", str(source), "--target", str(target))
    assert done.returncode == 0
    assert any("%|" in line for line in done.stdout.splitlines())
    assert not any("activity" in line for line in service_lines(done.stdout))


def test_every_format_ticked_is_a_run_of_its_own(stand: Path, pictures: tuple[Path, Path]) -> None:
    source, target = pictures
    done = cli(stand, "run", "--operation", "convert_images", "--source", str(source), "--target", str(target),
               "--set", "to=jpg,png", "--live")
    assert done.returncode == 0, done.stdout[-1500:]
    assert {name.split("/")[0] for name in files(target)} == {"jpg", "png"}
    shares = [line["progress"] for line in service_lines(done.stdout) if "progress" in line]
    assert shares == sorted(shares) and shares[-1] == 1.0
    assert any(0.4 <= share <= 0.6 for share in shares), f"the first of two runs is a half of the work: {shares}"


@pytest.mark.parametrize(("operation", "settings", "dpi"), [
    ("plotter_size", ("--set", "side=short", "--set", "target_mm=254"), 20),
    ("plotter_dpi_only", ("--set", "dpi_preset=custom", "--set", "dpi_custom=450"), 450),
])
def test_dpi_is_written_to_every_selected_format(stand: Path, tmp_path: Path, operation: str,
                                                 settings: tuple[str, ...], dpi: int) -> None:
    source = tmp_path / "source.png"
    Image.new("RGB", (300, 200), "blue").save(source, dpi=(96, 96))
    target = tmp_path / "formats.batch"
    args = ("run", "--operation", operation, "--source", str(source), *settings)
    done = cli(stand, *args, "--target", str(target), "--set", "to=jpg,png,tiff")
    assert done.returncode == 0, done.stdout + done.stderr
    assert {item.name for item in target.iterdir()} == {"jpg", "png", "tiff"}
    for folder, kind in (("jpg", "JPEG"), ("png", "PNG"), ("tiff", "TIFF")):
        (output,) = (target / folder).iterdir()
        with Image.open(output) as image:
            assert image.format == kind and image.size == (300, 200)
            assert image.info["dpi"] == pytest.approx((dpi, dpi), abs=0.02)

    params = tmp_path / "former-params.json"
    params.write_text(json.dumps({"to": "png"}), encoding="utf-8")
    single = tmp_path / "single"
    done = cli(stand, *args, "--target", str(single), "--params", str(params))
    assert done.returncode == 0, done.stdout + done.stderr
    assert files(single) == ["source.png"]


def test_one_file_may_be_the_source(stand: Path, pictures: tuple[Path, Path]) -> None:
    source, target = pictures
    done = cli(stand, "run", "--operation", "downscale_percent", "--source", str(source / "p0.jpg"), "--target", str(target))
    assert done.returncode == 0, done.stdout[-1500:]
    assert files(target) == ["p0.png"]


@pytest.mark.parametrize(("operation", "common", "patch", "other_patch", "densities"), [
    ("plotter_size", ("--set", "target_mm=254"),
     {"side": "long", "target_mm": 127}, {"target_mm": 127}, (20, 60, 40)),
    ("plotter_dpi_only", ("--set", "dpi_preset=custom", "--set", "dpi_custom=450"),
     {"dpi_preset": "150"}, {"dpi_custom": 525}, (450, 150, 525)),
])
def test_individual_print_settings_and_format_lists(stand, pictures, tmp_path, operation, common, patch,
                                                   other_patch, densities):
    source, target = pictures
    plan = tmp_path / "individual.json"
    plan.write_text(json.dumps({
        "p0.jpg": {**patch, "to": ["jpg", "tiff"]},
        "sub/p4.jpg": {**other_patch, "to": "png"},
    }), encoding="utf-8")
    done = cli(stand, "run", "--operation", operation, "--source", str(source), "--target", str(target),
               "--set", "to=jpg,png", *common, "--file-params", str(plan))
    assert done.returncode == 0, done.stdout + done.stderr
    assert done.stdout.count("Run 1/1") == 1
    common_dpi, first_dpi, fourth_dpi = densities
    expected = {f"{fmt}/{name}.{fmt}": common_dpi
                for name in ("p1", "p2", "p3", "sub/p5") for fmt in ("jpg", "png")}
    expected.update({"jpg/p0.jpg": first_dpi, "tiff/p0.tiff": first_dpi, "sub/p4.png": fourth_dpi})
    assert files(target) == sorted(expected)
    for name, dpi in expected.items():
        with Image.open(target / name) as image:
            assert image.size == (300, 200)
            assert image.info["dpi"] == pytest.approx((dpi, dpi), abs=0.02)


def test_individual_splits_use_their_own_mode_direction_count_and_format(stand, pictures, tmp_path):
    source, target = pictures
    plan = tmp_path / "individual.json"
    plan.write_text(json.dumps({
        "p0.jpg": {"mode": "grid", "rows": 2, "columns": 3, "to": "jpg", "jpeg_quality": 90},
        "sub/p4.jpg": {"orientation": "horizontal", "parts": 4},
    }), encoding="utf-8")
    done = cli(stand, "run", "--operation", "split_half", "--source", str(source), "--target", str(target),
               "--file-params", str(plan))
    assert done.returncode == 0, done.stdout + done.stderr
    expected = {f"p0_{part:02d}.jpg": (100, 100) for part in range(1, 7)}
    expected.update({f"p4_{part:02d}.png": (300, 50) for part in range(1, 5)})
    expected.update({f"{name}_{part:02d}.png": (150, 200)
                     for name in ("p1", "p2", "p3", "p5") for part in (1, 2)})
    assert files(target) == sorted(expected)
    for name, size in expected.items():
        with Image.open(target / name) as image:
            assert image.size == size


def test_individual_turns_apply_each_angle_and_canvas(stand, pictures, tmp_path):
    source, target = pictures
    plan = tmp_path / "individual.json"
    plan.write_text(json.dumps({
        "p0.jpg": {"angle": -3.5, "fill": "transparent"},
        "sub/p4.jpg": {"angle": "4,5", "fit": "keep", "fill": "black", "to": "tiff"},
    }), encoding="utf-8")
    done = cli(stand, "run", "--operation", "rotate_angle", "--source", str(source), "--target", str(target),
               "--set", "angle=0", "--set", "to=png", "--file-params", str(plan))
    assert done.returncode == 0, done.stdout + done.stderr
    assert files(target) == ["p0.png", "p1.png", "p2.png", "p3.png", "sub/p4.tiff", "sub/p5.png"]
    for original, output, angle, expand, mode, fill in (
        ("p0.jpg", "p0.png", -3.5, True, "RGBA", (0, 0, 0, 0)),
        ("p1.jpg", "p1.png", 0, True, "RGB", (255, 255, 255)),
        ("sub/p4.jpg", "sub/p4.tiff", 4.5, False, "RGB", (0, 0, 0)),
    ):
        with Image.open(source / original) as before, Image.open(target / output) as after:
            expected = before.convert(mode).rotate(-angle, resample=Image.Resampling.BICUBIC, expand=expand, fillcolor=fill)
            assert (after.mode, after.size, after.tobytes()) == (mode, expected.size, expected.tobytes())


@pytest.mark.parametrize("patch", [{"dpi_preset": "custom"}, {"to": []}])
def test_invalid_individual_print_settings_refuse_the_batch(stand, pictures, tmp_path, patch):
    source, target = pictures
    plan = tmp_path / "individual.json"
    plan.write_text(json.dumps({"p0.jpg": patch}), encoding="utf-8")
    done = cli(stand, "run", "--operation", "plotter_dpi_only", "--source", str(source), "--target", str(target),
               "--file-params", str(plan))
    assert done.returncode == 2
    assert not target.exists() and not service_lines(done.stdout)


def test_images_to_pdf_writes_a_pdf_for_each_image(stand: Path, pictures: tuple[Path, Path]) -> None:
    source, target = pictures
    Image.new("RGB", (180, 120), "red").save(source / "p0.png", dpi=(96, 96))
    Image.new("RGB", (180, 120), "blue").save(source / "sub" / "p0.png", dpi=(96, 96))

    done = cli(stand, "run", "--operation", "images_to_pdf", "--source", str(source), "--target", str(target),
               "--set", "bundle=files", "--set", "mode=jpg90")
    assert done.returncode == 0, done.stdout[-1500:] + done.stderr[-500:]
    assert files(target) == [
        "images/p0.pdf", "images/p0_2.pdf", "images/p1.pdf", "images/p2.pdf", "images/p3.pdf",
        "images/sub/p0.pdf", "images/sub/p4.pdf", "images/sub/p5.pdf",
    ]
    for path in target.rglob("*.pdf"):
        with pymupdf.open(path) as pdf:
            assert pdf.page_count == 1, path


@pytest.mark.parametrize("args, said", [
    (["--operation", "watermark"], "Fill in: Watermark text"),
    (["--operation", "downscale_percent", "--set", "nothing=1"], "no field 'nothing'"),
    (["--operation", "downscale_percent", "--set", "algorithm=cubic"], "not one of its options"),
    (["--operation", "downscale_percent", "--set", "input_path=D:\\x"], "--source and --target"),
    (["--operation", "trim_border", "--set", "tolerance=-1"], "minimum is 0"),
    # "nan" passed every limit and 1.5 a whole field: the engine was started and failed (the audit of 15.10.2026, F11).
    (["--operation", "docs_shrink", "--set", "keep_png_kb=nan"], "enter a number"),
    (["--operation", "docs_shrink", "--set", "keep_png_kb=1.5"], "enter a whole number"),
    (["--operation", "no_such_operation"], "no operation"),
])
def test_a_wrong_call_runs_nothing(stand: Path, pictures: tuple[Path, Path], args: list[str], said: str) -> None:
    source, target = pictures
    done = cli(stand, "run", *args, "--source", str(source), "--target", str(target))
    assert done.returncode == 2 and said in done.stderr, done.stderr
    assert not service_lines(done.stdout) and files(target) == []
    assert len(files(source)) == 6


def test_a_target_inside_the_source_is_a_wrong_call(stand: Path, pictures: tuple[Path, Path]) -> None:
    # The copies of a run would be read as its originals and land on them (the audit of 15.10.2026, F01).
    source, _ = pictures
    done = cli(stand, "run", "--operation", "downscale_percent", "--source", str(source), "--target", str(source / "sub"))
    assert done.returncode == 2 and "inside the Source" in done.stderr, done.stderr
    assert not service_lines(done.stdout) and files(source / "sub") == ["p4.jpg", "p5.jpg"]


def test_a_stop_asked_before_the_start_begins_nothing(stand: Path, pictures: tuple[Path, Path], tmp_path: Path) -> None:
    source, target = pictures
    signal, result = tmp_path / "stop", tmp_path / "result.json"
    signal.write_text("", encoding="utf-8")
    done = cli(stand, "run", "--operation", "downscale_percent", "--source", str(source), "--target", str(target),
               "--cancel-file", str(signal), "--result", str(result))
    assert done.returncode == 130
    assert service_lines(done.stdout)[-1]["finished"]["outcome"] == "stopped"
    assert json.loads(result.read_text(encoding="utf-8"))["outcome"] == "stopped"
    assert files(target) == []


def test_a_stop_is_seen_while_the_engine_is_silent(stand: Path, tmp_path: Path) -> None:
    """Until 3.0.0 a stop was looked at only after a line of output: a silent engine ran to its end."""
    sys.path.insert(0, str(PROJECT))
    from system_core.core.jobs import JobContext
    from system_core.core.manifest import Operation
    from system_core.core.paths import get_project_paths
    from system_core.services import image_tools_gui as service

    asked = threading.Event()
    context = JobContext(get_project_paths(stand), Operation("probe", "probe", "", "x:y"), tmp_path / "probe.log", tmp_path,
                         None, None, asked.is_set)
    threading.Timer(0.6, asked.set).start()
    began = time.monotonic()
    code = service._run_cli(context, [sys.executable, "-c", "import time; time.sleep(60)"])
    assert code != 0 and time.monotonic() - began < 10
    assert "Stop requested: ending the engine" in (tmp_path / "probe.log").read_text(encoding="utf-8")


def test_a_run_leaves_no_empty_report_folder(stand: Path, pictures: tuple[Path, Path]) -> None:
    source, target = pictures
    before = set(files(stand / "report")) | {path.name for path in (stand / "report").glob("*")} if (stand / "report").exists() else set()
    done = cli(stand, "run", "--operation", "downscale_percent", "--source", str(source), "--target", str(target))
    assert done.returncode == 0
    left = {path.name for path in (stand / "report").glob("*")} - before
    assert not left, f"an operation that writes no report leaves no folder for it: {left}"
    assert any(path.name.endswith("_downscale_percent.log") for path in (stand / "logs").glob("*.log"))


def test_describe_tells_what_the_engine_can_do_here(stand: Path) -> None:
    """The badges of the header: HEIC, AVIF, RAW, Word, PowerPoint - each with a tooltip in both languages."""
    told = json.loads(cli(stand, "describe").stdout)
    rows = {row["id"]: row for row in told["abilities"]}
    assert list(rows) == ["heic", "avif", "raw", "word", "powerpoint"]
    for row in rows.values():
        assert isinstance(row["ok"], bool) and row["tip"] and row["tip_ru"] and row["text"]
    # The environment of the project carries the readers of HEIC and RAW.
    assert rows["heic"]["ok"] and rows["raw"]["ok"]


def test_mapinfo_tiff_fgis_publishes_whole_batch(stand: Path, tmp_path: Path) -> None:
    source, target = tmp_path/"source", tmp_path/"export"
    source.mkdir()
    Image.new("RGB", (240, 180), "white").save(source/"01.png", dpi=(300, 300))
    result = tmp_path/"result.json"
    done = cli(stand, "run", "--operation", "mapinfo_export", "--source", str(source),
               "--target", str(target), "--set", "kind_input=png", "--set", "action=export",
               "--set", "trim=false", "--set", "fgis_check=true", "--set", "to=png,tiff,pdf_screen",
               "--result", str(result))
    assert done.returncode == 0, done.stdout + done.stderr
    data = json.loads(result.read_text(encoding="utf-8-sig"))["data"]
    assert data["status"] == "done" and len(data["published"]) == 3
    assert all(Path(name).is_file() for name in data["published"])
    assert all(item["fgis"]["ok"] for item in data["outputs"])
    tiff = next(out for out in data["outputs"] if out["format"] == "tiff")
    assert tiff["fgis"]["dpi"][0] == pytest.approx([300, 300], abs=.05)


@pytest.mark.parametrize("changes", [
    {"native_label_300": "false"}, {"fgis_check": "false"}, {"trim": "false"},
    {"native_dpi": "custom", "native_custom_dpi": ""},
])
def test_mapinfo_invalid_types_stop_before_open(stand: Path, tmp_path: Path, changes: dict) -> None:
    params = tmp_path/"plan.json"
    params.write_text(json.dumps(dict(export_mode="native", native_dpi_mode="fixed", **changes)))
    done = cli(stand, "run", "--operation", "mapinfo_export", "--params", str(params))
    assert done.returncode == 2 and not service_lines(done.stdout)


def test_skill_catalogue_roundtrip(stand: Path) -> None:
    import runpy
    script = runpy.run_path(str(PROJECT/"Skill/render_action_tree.py"))
    catalogue = json.loads(cli(stand, "describe", "--language", "ru").stdout)
    sections = script["action_sections"](catalogue)
    actions = {a["id"]:a for section in sections for a in section["actions"]}
    raw = {o["id"]:o for s in catalogue["layout"]["sections"] for p in s["pages"]
           for o in p["operations"] if o["kind"]=="safe"}
    assert actions.keys() == raw.keys()
    for key, op in raw.items():
        assert actions[key]["file_settings"] == bool(op.get("file_settings"))
        fields = {f["id"]:f for f in op["fields"] if not f.get("route")}
        assert list(fields) == [f["id"] for f in actions[key]["fields"]]
        for field in actions[key]["fields"]:
            original = fields[field["id"]]
            assert original["default"] == field["default"]
            assert [v["value"] for v in original.get("options", [])] == [v["value"] for v in field.get("options", [])]

    def load(step):
        return script["initial_steps"]({"steps":[step]}, sections)[0]

    assert load({"id":"mapinfo_export","values":{"trusted":True,"action":"export"}})["values"]=={"action":"export"}
    for key in ("files", "folders"):
        values = {"source_mode":key, key:["P:/первый", "P:/второй"], "native_dpi":150, "tolerance":3, "rectangles":"1,1,2,2"}
        result = load({"id":"mapinfo_export", "values":values})["values"]
        assert result[key] == "P:/первый\nP:/второй" and result["native_dpi"] == "150"
        assert (result["trim_mode"],result["rect_unit"]) == ("corner","px")
        with pytest.raises(ValueError):
            load({"id":"mapinfo_export", "values":{key:["a\nb"]}})
    files = {"Листы/01.png":{"scale_mode":"percent-25"}}
    assert load({"id":"downscale_percent","file_params":files})["file_params"] == files
    single = load({"id":"plotter_size","file_params":{"a.png":{"to":"png"}}})
    assert single["file_params"]["a.png"]["to"] == ["png"]
    for op, bad in [("mapinfo_export",files),("downscale_percent",{"../bad.png":{}}),
                    ("downscale_percent",{"a.png":{"output_path":"x"}}),
                    ("downscale_percent",{"a.png":{"custom_percent":401}})]:
        with pytest.raises(ValueError):
            load({"id":op,"file_params":bad})
