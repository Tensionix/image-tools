"""Render the agent's action tree from the installed program's console catalogue."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import subprocess
import sys
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = Path(__file__).with_name("action-tree.html")
SEED_MARKER = "__AUDION_IMAGE_TOOLS_SEED__"
INPUT_TYPES = ("image", "pdf", "office", "all")
PICKERS = {"source-folder": "source", "target-folder": "target"}
FIELD_KEYS = (
    "id", "kind", "default", "min", "max", "step", "whole", "required", "min_selected", "accept_single",
    "placeholder", "visible_if", "visible_if_any", "hidden_if", "disabled_if", "disabled_if_any", "enabled_if",
)


def describe() -> dict:
    done = subprocess.run(
        [sys.executable, "-B", str(ROOT / "system_core" / "cli.py"), "describe", "--language", "ru"],
        cwd=ROOT, capture_output=True, encoding="utf-8", timeout=30,
    )
    if done.returncode != 0:
        raise ValueError(done.stderr.strip() or done.stdout.strip() or "Не удалось прочитать каталог программы")
    return json.loads(done.stdout)


def action_field(raw: dict) -> dict:
    field = {key: raw[key] for key in FIELD_KEYS if key in raw}
    field["label"] = raw.get("label_ru") or raw["label"]
    if raw.get("options"):
        field["options"] = [
            {"value": option["value"], "label": option.get("label_ru") or option["label"]}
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
                    media = ["pdf"] if section["id"] == "pdf" and operation["id"] != "images_to_pdf" else ["image"]
                action = {
                    "id": operation["id"],
                    "name": operation["title_ru"] or operation["title"],
                    "direct": operation["direct"],
                    "media": media,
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
            "label": title if title in {"DPI", "PDF"} else title.lower().capitalize(),
            "icon": section.get("icon") or "folder",
            "actions": actions,
        })
    if office_actions:
        office_actions.sort(key=lambda action: action["id"] != "docs_shrink")
        pdf_index = next((index for index, section in enumerate(sections) if section["id"] == "pdf"), len(sections) - 1)
        sections.insert(pdf_index + 1, {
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
        return value in options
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


def initial_steps(plan: dict, sections: list[dict]) -> list[dict]:
    actions = {action["id"]: action for section in sections for action in section["actions"]}
    steps = []
    for number, step in enumerate(plan["steps"], start=1):
        if not isinstance(step, dict) or not isinstance(step.get("id"), str) or step["id"] not in actions:
            raise ValueError(f"Действие шага {number} отсутствует в актуальном каталоге")
        values = step.get("values", {})
        fields = {field["id"]: field for field in actions[step["id"]]["fields"]}
        if not isinstance(values, dict) or values.keys() - fields.keys():
            raise ValueError(f"Параметры шага {number} не совпадают с каталогом")
        for key, value in values.items():
            field = fields[key]
            if field.get("accept_single") and isinstance(value, str):
                value = [value]
                values[key] = value
            if not valid_selection(field, value):
                raise ValueError(f"На шаге {number} значение параметра {key} не соответствует каталогу")
        steps.append({"id": step["id"], "values": values})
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
        "source": input_type,
        "sections": sections,
        "steps": steps,
        "folders": folders,
    }
    if resume:
        step = saved.get("step", -1)
        seed["position"] = {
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
