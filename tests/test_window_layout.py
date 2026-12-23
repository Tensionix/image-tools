"""Every operation of the manifest stands in the window once, and the layout names nothing else."""
from __future__ import annotations

import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path

from system_core.core import operation_model as model
from system_core.core import window_layout
from system_core.core.manifest import load_manifest

PROJECT = Path(__file__).resolve().parent.parent
ICONS = PROJECT / "config/hairline-icons.json"


def _both():
    manifest = load_manifest(PROJECT / "config" / "tool_manifest.yaml")
    operations = {node.id for node in model.all_nodes(manifest) if node.service}
    operations |= {operation.id for operation in manifest.maintenance_operations}
    return window_layout.load(PROJECT / "config"), operations


def test_every_operation_stands_in_the_window_once() -> None:
    layout, operations = _both()
    assert window_layout.problems(layout, operations) == []


def test_a_gap_in_the_layout_is_named() -> None:
    layout, operations = _both()
    assert window_layout.problems(layout, operations | {"a_new_operation"}) == ["stands nowhere in the window: a_new_operation"]
    assert window_layout.problems(layout, operations - {"watermark"}) == ["is not an operation of the manifest: watermark"]


def test_the_sections_are_the_ten_in_navigation_order() -> None:
    layout, _operations = _both()
    told = window_layout.describe(layout)
    assert [section["id"] for section in told["sections"]] == ["convert", "pdf", "mapinfo", "cad", "crop", "cut", "size", "dpi", "color", "photo_sheet", "sheets"]
    by_id = {section["id"]: section for section in told["sections"]}
    # Crop has its own section. Image and frame splitting are on Transform.
    assert by_id["crop"]["title_ru"] == "ТРАНСФОРМАЦИЯ"
    assert [place["op"] for place in by_id["crop"]["images"]] == ["rotate_angle", "add_margins", "split_half", "split_tiff"]
    assert [place["op"] for place in by_id["crop"]["quick"]] == ["quick_rotate_cw", "quick_rotate_ccw", "quick_rotate_180", "quick_flip_h", "quick_flip_v"]
    assert (by_id["cut"]["title"], by_id["cut"]["title_ru"]) == ("CROP", "ОБРЕЗКА")
    assert [place["op"] for place in by_id["cut"]["images"]] == ["trim_border", "smart_crop_white"]
    # SIZE makes pictures larger too (the owner, 14.10.2026): an exact size, quick A4 -> A3, x2, x3.
    assert [place["op"] for place in by_id["size"]["images"]] == ["downscale_percent", "resize_screen", "aspect_fit", "exact_size"]
    assert [place["op"] for place in by_id["size"]["quick"]] == ["quick_scale_a3", "quick_scale_x2", "quick_scale_x3"]
    assert [place["op"] for place in by_id["dpi"]["images"]] == ["plotter_size", "plotter_dpi_only"]
    assert [place["op"] for place in told["service"]] == ["formats", "info", "doctor"]


def test_every_icon_named_is_in_the_set() -> None:
    layout, _operations = _both()
    told = window_layout.describe(layout)
    named = {section["icon"] for section in told["sections"]}
    named |= {place["icon"] for section in told["sections"] for row in window_layout.ROWS for place in section[row]}
    named |= {place["icon"] for place in told["service"]}
    for path in (PROJECT / "Source").glob("*.axaml"):
        named.update(re.findall(r'<Path Classes="icon(?: compact)?" Tag="([^"]+)"',path.read_text(encoding="utf-8-sig")))
    html = (PROJECT / "Skill/action-tree.html").read_text(encoding="utf-8")
    named.update(re.findall(r'(?:data-symbol="|hairline\("|decorativeIcon\(")([\w-]+)"',html))
    named.update(("chevron-left", "chevron-right", "refresh-cw", "minimize-2", "plus", "check", "files"))
    pack = json.loads(ICONS.read_text(encoding="utf-8"))
    assert pack["source"] == "Hairline Icons" and pack["style"] == "Outline"
    assert "MIT License" in pack["license"] and "Hairline UI" in pack["license"]
    assert not named - pack["mapping"].keys()
    assert set(pack["mapping"].values()) == set(pack["artwork"])
    for sizes in pack["artwork"].values():
        for size in ("16", "20"):
            root = ET.fromstring(sizes[size])
            assert root.get("viewBox") == f"0 0 {size} {size}"
            assert root.get("stroke") == "currentColor"
            assert root.findall(".//{*}path") or root.findall(".//{*}circle")
            masks = {m.get("id") for m in root.findall(".//{*}mask")}
            for group in root.findall(".//{*}g"):
                assert group.get("mask") in {f"url(#{key})" for key in masks}
