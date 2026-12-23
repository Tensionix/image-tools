"""Render the agent's action tree from the installed program's console catalogue."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import subprocess
import sys
import tempfile
from pathlib import Path, PureWindowsPath


ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = Path(__file__).with_name("action-tree.html")
SEED_MARKER = "__AUDION_IMAGE_TOOLS_SEED__"
INPUT_TYPES = ("image", "pdf", "mapinfo", "cad", "office", "all")
PICKERS = {"source-folder": "source", "target-folder": "target"}
FIELD_KEYS = (
    "id", "kind", "default", "min", "max", "step", "whole", "required", "min_selected", "accept_single",
    "placeholder", "rows", "presentation", "primary_formats", "visible_if", "visible_if_any", "hidden_if", "disabled_if", "disabled_if_any", "enabled_if",
)


def describe() -> dict:
    done = subprocess.run(
        [sys.executable, "-B", str(ROOT / "system_core" / "cli.py"), "describe", "--language", "ru"],
        cwd=ROOT, capture_output=True, encoding="utf-8", timeout=30,
    )
    if done.returncode != 0:
        raise ValueError(done.stderr.strip() or done.stdout.strip() or "Не удалось прочитать каталог программы")
    return json.loads(done.stdout)


def sheet_data(source: str) -> dict:
    """Snapshot only the selected source. The chat can recalculate for any target DPI locally."""
    try:
        done = subprocess.run(
            [sys.executable, "-B", str(ROOT / "system_core" / "cli.py"), "pdf-sheets", "--source", source],
            cwd=ROOT, capture_output=True, encoding="utf-8", timeout=60, check=True,
        )
        return json.loads(done.stdout)
    except (OSError, ValueError, subprocess.SubprocessError):
        return {"sheets": [], "error": True}


def action_field(raw: dict) -> dict:
    field = {key: raw[key] for key in FIELD_KEYS if key in raw}
    field["label"] = raw.get("label_ru") or raw["label"]
    if raw.get("hint_ru"):
        field["help"]=raw["hint_ru"]
    if raw["id"]=="algorithm" and raw.get("hint_ru","").startswith("• "):
        field["tips"]=[s.removeprefix("• ") for s in raw["hint_ru"].splitlines()]
    if raw.get("options"):
        field["options"] = [
            {"value": option["value"], "label": option.get("label_ru") or option["label"],
             **({"help": option["tooltip_ru"]} if option.get("tooltip_ru") else {})}
            for option in raw["options"]
        ]
    return field


def action_sections(catalogue: dict) -> list[dict]:
    sections = []
    office_actions = []
    for section in catalogue["layout"]["sections"]:
        actions = []
        for page in section["pages"]:
            for operation in page["operations"]:
                if operation["kind"] != "safe":
                    continue
                media = page["formats"]
                if not media:
                    # The PDF section puts its page commands alongside the image-to-PDF converter.
                    from_images = operation["id"] in {"images_to_pdf", "trim_folders_pdf"}
                    media = ["pdf"] if section["id"] == "pdf" and not from_images else ["image"]
                if section["id"] in {"mapinfo", "cad"}:
                    media = [section["id"]]
                action = {
                    "id": operation["id"],
                    "name": operation["title_ru"] or operation["title"],
                    "icon": operation.get("icon") or page.get("icon") or section["icon"],
                    "direct": operation["direct"],
                    "file_settings": operation.get("file_settings", False),
                    "media": media,
                    "effects": operation.get("effects", []),
                    "sheet_preview": operation.get("sheet_preview"),
                    "fields": [action_field(field) for field in operation["fields"] if not field.get("route")],
                }
                if {"docx", "pptx"}.intersection(media):
                    action["original_section"] = section["id"]
                    office_actions.append(action)
                else:
                    actions.append(action)
        title = section["title_ru"] or section["title"]
        sections.append({
            "id": section["id"],
            "label": title if title in {"DPI", "PDF", "CAD"} else ("MapInfo" if section["id"] == "mapinfo" else title.lower().capitalize()),
            "icon": section.get("icon") or "folder",
            "actions": actions,
        })
    if office_actions:
        office_actions.sort(key=lambda action: action["id"] != "docs_shrink")
        ids = [section["id"] for section in sections]
        after = next((key for key in ("cad", "mapinfo", "pdf") if key in ids), "pdf")
        sections.insert(ids.index(after) + 1 if after in ids else len(ids), {
            "id": "office",
            "label": "DOCX и PPTX",
            "icon": "files",
            "actions": office_actions,
        })
    return sections


def valid_selection(field: dict, value: object) -> bool:
    kind = field["kind"]
    options = [option["value"] for option in field.get("options", ())]
    if kind == "radio":
        return any(type(value) is type(option) and value == option for option in options)
    if kind == "checkbox":
        return isinstance(value, bool)
    if kind == "checkboxes":
        return isinstance(value, list) and len(value) >= field["min_selected"] and all(item in options for item in value)
    if kind in {"number", "slider", "quality"}:
        if value == "" and not field["required"]:
            return True
        if type(value) not in (int, float) or not math.isfinite(value):
            return False
        return (not field["whole"] or value % 1 == 0) and field.get("min", -math.inf) <= value <= field.get("max", math.inf)
    return isinstance(value, str)


def read_plan(path: Path | None) -> dict:
    if path is None:
        return {"steps": []}
    plan = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(plan, dict) or not isinstance(plan.get("steps"), list):
        raise ValueError("План должен содержать список steps")
    return plan


def individual_values(raw: object, action: dict, fields: dict) -> dict:
    if not isinstance(raw, dict) or (raw and not action["file_settings"]):
        raise ValueError("Для этого шага нельзя задать параметры отдельных файлов")
    result = {}
    names = set()
    for name, changes in raw.items():
        path = PureWindowsPath(name)
        if not path.parts or path.anchor or ".." in path.parts or path in names or ":" in name:
            raise ValueError(f"Ожидается уникальный путь относительно входной папки: {name}")
        names.add(path)
        if not isinstance(changes, dict):
            raise ValueError(f"Проверь параметры файла {name}")
        normalized = {}
        for key, value in changes.items():
            field = fields.get(key)
            if not field:
                raise ValueError(f"Неизвестный параметр {key} для файла {name}")
            if field.get("accept_single") and isinstance(value, str):
                value = [value]
            if not valid_selection(field, value):
                raise ValueError(f"Проверь параметр {key} для файла {name}")
            normalized[key] = value
        if normalized:
            result[path.as_posix()] = normalized
    return result


def initial_steps(plan: dict, sections: list[dict]) -> list[dict]:
    actions = {action["id"]: action for section in sections for action in section["actions"]}
    steps = []
    for number, step in enumerate(plan["steps"], start=1):
        if not isinstance(step, dict) or not isinstance(step.get("id"), str) or step["id"] not in actions:
            raise ValueError(f"Действие шага {number} отсутствует в актуальном каталоге")
        values = step.get("values", {})
        fields = {field["id"]: field for field in actions[step["id"]]["fields"]}
        if step["id"] == "mapinfo_export" and isinstance(values, dict) and "trusted" in values:
            values = {key: value for key, value in values.items() if key != "trusted"}
        if not isinstance(values, dict) or values.keys() - fields.keys():
            raise ValueError(f"Параметры шага {number} не совпадают с каталогом")
        values = dict(values)
        if step["id"] == "mapinfo_export":
            if str(ROOT) not in sys.path:
                sys.path.insert(0, str(ROOT))
            from system_core.core.operation_model import mapinfo_values
            values = mapinfo_values(values)
        if step["id"] == "pdf_rasterize" and type(values.get("dpi")) is int:
            values["dpi"] = str(values["dpi"])
        if step["id"] == "cad_export" and type(values.get("raster_dpi")) is int:
            values["raster_dpi"] = str(values["raster_dpi"])
        if step["id"] in {"mapinfo_export", "cad_export"}:
            for key in ("files", "folders"):
                if isinstance(values.get(key), list):
                    if not all(isinstance(row, str) and not any(c in row for c in "\r\n\0") for row in values[key]):
                        raise ValueError(f"На шаге {number} нужен один путь на элемент {key}")
                    values[key] = "\n".join(values[key])
        for key, value in values.items():
            field = fields[key]
            if field.get("accept_single") and isinstance(value, str):
                value = [value]
                values[key] = value
            if not valid_selection(field, value):
                raise ValueError(f"На шаге {number} значение параметра {key} не соответствует каталогу")
        files = individual_values(step.get("file_params", {}), actions[step["id"]], fields)
        steps.append({"id": step["id"], "values": values, **({"file_params": files} if files else {})})
    return steps


def select_folder(picker: str, current: str) -> str | None:
    app = ROOT / "App" / "AudionImageTools.exe"
    fallback = ROOT / ("input" if PICKERS[picker] == "source" else "output")
    start = ROOT / Path(current).expanduser() if current else fallback
    with tempfile.TemporaryDirectory(prefix="audion-image-picker-") as directory:
        receipt = Path(directory) / "selection.json"
        result = subprocess.run(
            [str(app), "--pick-path", picker, str(start), str(receipt)], cwd=ROOT,
            capture_output=True, encoding="utf-8", errors="replace",
        )
        if result.returncode or not receipt.is_file():
            raise OSError(result.stderr.strip() or "Не удалось открыть диалог выбора папки Audion Image Tools.")
        selected = json.loads(receipt.read_text(encoding="utf-8"))
    if selected is None:
        return None
    if not isinstance(selected, str) or not Path(selected).is_absolute():
        raise ValueError("Диалог должен вернуть путь к папке.")
    folder = Path(selected).resolve(strict=True)
    if not folder.is_dir():
        raise ValueError("Выбери папку.")
    return str(folder)


def render(out: Path, input_type: str, plan: Path | None, *, source: str = "", target: str = "",
           resume: Path | None = None, pick_path: str | None = None) -> Path:
    path = out.expanduser().resolve()
    if path.suffix.lower() != ".html" or path == TEMPLATE.resolve() or path.is_relative_to(ROOT / "input"):
        raise ValueError("Укажи отдельный HTML-файл вне папки input")
    template = TEMPLATE.read_text(encoding="utf-8")
    if template.count(SEED_MARKER) != 1:
        raise ValueError("В шаблоне должна быть одна точка вставки каталога")
    catalogue = describe()
    sections = action_sections(catalogue)
    saved = read_plan(resume or plan)
    steps = initial_steps(saved, sections)
    saved_folders = saved.get("folders", {}) if resume else saved
    if not isinstance(saved_folders, dict):
        raise ValueError("Папки задания должны быть объектом folders.")
    folders = {
        "source": source or saved_folders.get("source", ""),
        "target": target or saved_folders.get("target", ""),
    }
    if any(not isinstance(folder, str) or "\0" in folder for folder in folders.values()):
        raise ValueError("Пути к папкам должны быть строками.")
    if pick_path:
        route = PICKERS[pick_path]
        selected = select_folder(pick_path, folders[route])
        if selected is not None:
            folders[route] = selected
    if resume and saved.get("source") in INPUT_TYPES:
        input_type = saved["source"]
    seed = {
        "version": catalogue["version"],
        "icons": json.loads((ROOT / "config/hairline-icons.json").read_text(encoding="utf-8")),
        "source": input_type,
        "sections": sections,
        "steps": steps,
        "folders": folders,
    }
    if input_type=="mapinfo" or any(s["id"]=="mapinfo_export" for s in steps):
        params=next((step["values"] for step in steps if step["id"]=="mapinfo_export"),{})
        if params.get("kind_input","wor")=="wor":
            try:
                reply=subprocess.run(
                    [sys.executable,"-B",str(ROOT/"system_core"/"cli.py"),"mapinfo-pens","--params","-"],
                    input=json.dumps(dict(params,input_path=folders["source"],pen="auto")),
                    encoding="utf-8",capture_output=True,check=True,timeout=20,cwd=ROOT)
                seed["pen_data"]=json.loads(reply.stdout)
                seed["pen_params"]={key:params.get(key,default) for key,default in
                    (("source_mode","folders"),("files",""),("folders",""),("recursive",False))}
            except (OSError,ValueError,subprocess.SubprocessError):
                pass
    if folders["source"] and (input_type in ("pdf", "all") or any(
            step["id"] in ("pdf_dpi_raise", "docs_dpi_raise") for step in steps)):
        seed["print_data"] = sheet_data(folders["source"])
    if resume:
        step = saved.get("step", -1)
        seed["position"] = {
            "sheet": saved.get("sheet", 0) if not pick_path else 0,
            "branch": saved.get("branch", ""),
            "step": step if type(step) is int and -1 <= step < len(steps) else -1,
            "question": saved.get("question", ""),
        }
    # Text supplied as a parameter must remain JSON data, even inside a script element.
    snapshot = json.dumps(seed, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    seed["revision"] = hashlib.sha256(snapshot.encode("utf-8")).hexdigest()
    payload = json.dumps(seed, ensure_ascii=False, separators=(",", ":"), allow_nan=False).replace("<", r"\u003c")
    document = template.replace(SEED_MARKER, payload)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(document, encoding="utf-8")
    return path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True, help="Absolute path to the preview HTML fragment")
    parser.add_argument("--input-type", choices=INPUT_TYPES, default="all")
    saved = parser.add_mutually_exclusive_group()
    saved.add_argument("--plan", type=Path, help="Optional JSON object with the steps already chosen in the chat")
    saved.add_argument("--resume", type=Path, help="JSON state from the action tree's folder request")
    parser.add_argument("--source", default="", help="Input path already supplied in the chat")
    parser.add_argument("--target", default="", help="Output folder already supplied in the chat")
    parser.add_argument("--pick-path", choices=PICKERS, help="Open the program's folder picker")
    args = parser.parse_args()
    try:
        path = render(args.out, args.input_type, args.plan, source=args.source, target=args.target,
                      resume=args.resume, pick_path=args.pick_path)
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        parser.error(str(error))
    ref = {"path": path.as_posix(), "title": "Дерево действий Audion Image Tools"}
    print("visualize" + json.dumps(ref, ensure_ascii=False) + "")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
