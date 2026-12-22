"""Bundle the two optical sizes of Hairline Outline used by the desktop and Skill.

Run with runtime/python.exe Source/Tools/build_icons.py [-Sets <Audion Icons>].
An installed copy needs only the generated catalogue, not the external source tree.
"""
import argparse
import json
from pathlib import Path
import sys
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from system_core.core import window_layout

# Keep the public layout keys stable across artwork changes.
ALIASES = {
    "repeat-2": "repeat",
    "rotate-cw-square": "sync",
    "flip-horizontal-2": "flip-horizontal",
    "flip-vertical-2": "flip-vertical",
    "ruler-dimension-line": "pencil-ruler",
}
CONTROLS = """
arrow-left check chevron-down chevron-left chevron-right chevron-up copy corner-up-left
eraser file-image file-stack file-text files folder folder-input folder-open folder-output
grip-vertical history list list-plus maximize-2 message-square-text minimize-2 pin plus
refresh-cw settings square sun trash-2 undo-2 x zap
""".split()
DESTINATION = ROOT / "config/hairline-icons.json"


def used_keys():
    layout = window_layout.describe(window_layout.load(ROOT / "config"))
    names = set(CONTROLS)
    for section in layout["sections"]:
        names.add(section["icon"])
        for row in window_layout.ROWS:
            names.update(item["icon"] for item in section[row])
    names.update(item["icon"] for item in layout["service"])
    return sorted(names - {""})


def read_icon(path, size):
    svg = path.read_text(encoding="utf-8-sig").strip()
    root = ET.fromstring(svg)
    if root.get("viewBox") != f"0 0 {size} {size}" or root.get("stroke") != "currentColor":
        raise ValueError(f"Unexpected icon grid or colour in {path}")
    for part in root.iter():
        kind = part.tag.rsplit("}", 1)[-1]
        if kind not in {"svg", "g", "mask", "rect", "path", "circle"} or "transform" in part.attrib:
            raise ValueError(f"Unsupported geometry in {path}: {kind}")
        if kind == "rect" and part.get("fill") != "#fff":
            raise ValueError(f"Expected a white mask base in {path}")
    return svg


def bundle(source):
    meta = json.loads((source / "meta.json").read_text(encoding="utf-8-sig"))
    equivalents = {item["lucide"]:item["name"] for item in meta["icons"] if item.get("lucide")}
    mapping = {key:ALIASES.get(key, equivalents.get(key, key)) for key in used_keys()}
    artwork = {
        name:{str(size):read_icon(source / "SVG" / str(size) / "Outline" / f"{name}.svg", size)
              for size in (16, 20)}
        for name in sorted(set(mapping.values()))
    }
    return {
        "source":meta["name"], "version":meta["version"], "style":"Outline",
        "license":(source / "LICENSE").read_text(encoding="utf-8-sig").strip(),
        "mapping":mapping, "artwork":artwork,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("-Sets", type=Path, default=Path("E:/TOOLS/Audion Icons"))
    args = parser.parse_args()
    data = bundle(args.Sets / "Hairline-Icons")
    DESTINATION.write_text(json.dumps(data, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    print(f"Hairline Outline: {len(data['mapping'])} keys, {len(data['artwork'])} icons at 16 and 20")
