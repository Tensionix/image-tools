"""Plan paper layouts and publish one checked set per DWG."""
import json
from pathlib import Path
import tempfile
import uuid

from system_core.core.jobs import UserFacingError
from system_core.core.lines import item, tally
from system_core.mapinfo.queue import lines, paths, unique, walk
from . import bridge
from .output import PDF_FORMATS, assemble, deliver, destinations, filename, prepare


def framed(layout):
    names = " ".join(layout["layers"] + layout["inserts"]).casefold()
    stamp = any(k in names for k in ("штамп", "рамк", "формат", "frame", "border", "titleblock", "title block"))
    dims = sorted((layout["width"], layout["height"]))
    rectangle = min(dims) > 0 and any(
        all(.78 <= side / paper <= 1.02 for side, paper in
            zip(sorted((r["width"], r["height"])), dims))
        for r in layout["rectangles"])
    return (stamp or rectangle) and (layout["viewport"] or bool(layout["inserts"])) and (
        layout["text"] or bool(layout["inserts"]))


def select(layouts, mode, wanted):
    if mode == "names":
        lookup = {s["name"].casefold(): s for s in layouts}
        return [lookup[name] for name in wanted if name in lookup]
    return [s for s in layouts if mode == "all" or framed(s)]


def sources(p, target, check):
    mode = p["source_mode"]
    roots = paths(p.get(mode), p["input_path"], mode, ".dwg", target)
    seen, groups = set(), {}
    taken = set()
    for root in roots:
        folder = root if root.is_dir() else root.parent
        if folder not in groups:
            groups[folder] = unique(filename(folder.name or folder.drive[:1]), taken)
        files = [root] if root.is_file() else walk(root, p.get("recursive"), set(roots), ".dwg", check)
        for src in files:
            if src in seen:
                continue
            seen.add(src)
            group = Path(groups[folder]) / src.parent.relative_to(folder) if p["separate"] else Path()
            yield src, group


def run(ctx):
    p = dict(ctx.operation.parameters)
    target = Path(p["output_path"]).resolve()
    token = uuid.uuid4().hex[:12]
    report = ctx.report_dir / f"cad-{token}.json"
    data = {"report": str(report), "status": "planning", "drawings": [], "skipped": [],
            "warnings": [], "errors": [], "published": []}
    app = ctx.paths.root / "App/AudionImageTools.exe"

    def check():
        if ctx.cancelled():
            raise InterruptedError("Остановлено")

    def save():
        report.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf8")

    def warn(message):
        if message not in data["warnings"]:
            data["warnings"].append(message)
            ctx.log("[WARN] " + message)

    def failure(src, error):
        message = f"{src} — {error}"
        data["errors"].append(message)
        ctx.log("[ERR] " + message)

    try:
        if not app.is_file():
            raise ValueError("Для чтения DWG нужен App/AudionImageTools.exe")
        if not p.get("to"):
            raise ValueError("Выбери хотя бы один формат")
        files = list(sources(p, target, check))
        if not files:
            raise ValueError("Не найдено ни одного DWG")
        wanted = list(dict.fromkeys(s.strip().casefold() for s in lines(p.get("layout_names")) if s.strip()))
        workspace = ctx.paths.workspace / "cad"
        workspace.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=workspace, prefix="cad-", ignore_cleanup_errors=True) as temp:
            scratch = Path(temp)
            jobs = data["drawings"]
            names = {}
            reserved = set()
            found = set()
            volumes = {}
            if p.get("bundle") == "queue":
                for fmt in p["to"]:
                    if fmt in PDF_FORMATS:
                        path = target / fmt.upper() / "Collection.pdf"
                        volumes[fmt] = {"format": fmt, "path": str(path)}
                data["volumes"] = list(volumes.values())
            start_page = 1
            for pos, (src, group) in enumerate(files, 1):
                check()
                ctx.progress(.35 * (pos - 1) / len(files))
                try:
                    drawing = bridge.inspect(app, src, scratch / f"{pos}.json", check)
                except (OSError, ValueError) as exc:
                    check()
                    failure(src, exc)
                    continue
                layouts = drawing["layouts"]
                selected = select(layouts, p["selection"], wanted)
                omitted = [s["name"] for s in layouts if s not in selected]
                if not selected:
                    data["skipped"].append({"dwg": str(src), "layouts": omitted})
                    continue
                sheets = [{"name": s["name"], "mm": [round(s["width"], 2), round(s["height"], 2)]}
                          for s in selected]
                found.update(s["name"].casefold() for s in selected)
                name = unique(filename(src.stem), names.setdefault(group, set()))
                outputs = destinations(target / group, name, sheets, p)
                missing = sorted({Path(r).name for r in drawing["refs"] if r and
                                  not (src.parent / r).is_file()})
                if missing:
                    warn(f"{src.name} — проверь внешние ссылки: " + ", ".join(missing))
                jobs.append({"dwg": str(src), "sheets": sheets, "omitted": omitted,
                             "outputs": outputs, "missing_refs": missing})
                ctx.log(f"DWG · {pos}/{len(files)} · {src.name} · Листов {len(sheets)}")
                for s in sheets:
                    ctx.log(f"  {s['name']} · {s['mm'][0]} × {s['mm'][1]} мм")
                for out in outputs:
                    if out["format"] in volumes:
                        volume = volumes[out["format"]]
                        out.update(path=volume["path"], first_page=start_page,
                                   last_page=start_page + len(sheets) - 1)
                        if Path(out["path"]) in reserved:
                            continue
                    dest = Path(out["path"])
                    if dest in reserved or not dest.resolve().is_relative_to(target):
                        raise ValueError(f"Назначение занято или недоступно — {dest}")
                    if dest.exists():
                        if p["action"] == "export":
                            raise ValueError(f"Файл уже существует — {dest}")
                        warn(f"Файл уже существует — {dest}")
                    reserved.add(dest)
                start_page += len(sheets)
            if p["selection"] == "names" and set(wanted) - found:
                raise ValueError("Не найдены вкладки — " + ", ".join(sorted(set(wanted) - found)))
            passes = []
            if set(p["to"]) - {"pdf_layers"}:
                passes.append("flat")
            if "pdf_layers" in p["to"]:
                passes.append("layers")
            data["passes"] = passes
            data["sheet_count"] = sum(len(j["sheets"]) for j in jobs)
            ctx.log(f"DWG · {len(jobs)} / {len(files)} · Листов {data['sheet_count']} · Файлов {len(reserved)}")
            ctx.log(f"План — {report}")
            data["status"] = "planned"
            save()
            if not jobs:
                raise ValueError("Листы не найдены. Проверь план и режим отбора вкладок.")
            if p["action"] == "export":
                start = scratch / f"start-{token}.json"
                viewer = bridge.inspect(app, "--start", start, check)["viewer"]
                if not viewer:
                    raise ValueError("Укажи DWG TrueView в SETTINGS → CAD")
                data.update(status="exporting", viewer=viewer)
                ctx.log("TrueView · " + viewer)
                publish_share = .55 if volumes else .65
                for n, job in enumerate(jobs, 1):
                    check()
                    src = Path(job["dwg"])
                    ctx.log(f"[{n}/{len(jobs)}] TrueView · {src.name}")
                    def note(message):
                        warn(f"{src.name} — {message}")
                    try:
                        for index, mode in enumerate(passes, 1):
                            check()
                            ctx.progress(.35 + publish_share * ((n - 1) + (index - 1) / len(passes)) / len(jobs))
                            ctx.log(f"TrueView · {src.name} · {index}/{len(passes)} · {mode}")
                            layered = mode == "layers"
                            pdf = bridge.publish(viewer, start.with_suffix(".dwg"), src, job["sheets"],
                                                 scratch / f"job{n}-{mode}", p.get("ignore_shx", True),
                                                 check, note, layered)
                            prepare(pdf, job, p, check, note, layered)
                        for out in job["outputs"]:
                            check()
                            if out["format"] in volumes:
                                continue
                            deliver(out, target)
                            data["published"].append(out["path"])
                            ctx.log(item("OK", out["path"], at=len(data["published"]), of=len(reserved)))
                    except Exception as exc:
                        check()
                        failure(src, exc)
                    ctx.progress(.35 + publish_share * n / len(jobs))
                    save()
                if volumes and not data["errors"]:
                    for k, (fmt, volume) in enumerate(volumes.items(), 1):
                        ctx.log(f"Сборка PDF · {k}/{len(volumes)} · {fmt}")
                        assemble(volume, jobs, scratch / f"{fmt}.pdf", check)
                        ctx.progress(.9 + .08 * k / len(volumes))
                    for volume in volumes.values():
                        check()
                        deliver(volume, target)
                        data["published"].append(volume["path"])
                        ctx.log(item("OK", volume["path"], at=len(data["published"]), of=len(reserved)))
                ctx.log(tally(len(data["published"]), len(reserved), "files"))
                data["status"] = "done"
            if data["errors"]:
                raise ValueError(f"Ошибок обработки DWG — {len(data['errors'])}")
            return data
    except Exception as exc:
        data.update(status="stopped" if ctx.cancelled() else "failed", error=str(exc))
        raise UserFacingError(f"{exc} ({report})", data) from exc
    finally:
        for drawing in data["drawings"]:
            for out in drawing["outputs"]:
                out.pop("stage", None)
        for volume in data.get("volumes", []):
            volume.pop("stage", None)
        save()
