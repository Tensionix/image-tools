"""Trim to the frame, then make one lossless, naturally ordered PDF per folder."""
from __future__ import annotations

import os
import re
import tempfile
from pathlib import Path

from PIL import ImageOps

from . import pdf_utils
from .io_utils import discover_inputs, open_image, write_json_report
from .pipeline import save_image, trim_border

try:
    from ..core.lines import item, tally
    from ..core.paths import routes_cross
except ImportError:  # main.py loads the packages at top level
    from core.lines import item, tally
    from core.paths import routes_cross


def _order(path: Path) -> tuple:
    parts = re.split(r'(\d+)', path.name.casefold())
    return tuple(int(part) if i % 2 else part for i, part in enumerate(parts)), path.name


def _publish(pdf: Path, target: Path, name: str) -> Path:
    """Only publish a complete file. Never replace a result, even in concurrent runs."""
    index = 1
    while True:
        suffix = '' if index == 1 else f' ({index})'
        result = target / f'{name}{suffix}.pdf'
        try:
            if os.name == 'nt':
                pdf.rename(result)  # On Windows rename refuses an existing file.
            else:
                os.link(pdf, result)
            return result
        except FileExistsError:
            index += 1


def _page(src: Path, temp: Path) -> Path:
    with open_image(src) as image:
        if getattr(image, 'n_frames', 1) != 1:
            raise ValueError('Split multi-frame images before assembling a PDF')
        if image.mode not in {'1', 'L', 'LA', 'P', 'RGB', 'RGBA'}:
            raise ValueError(f'Cannot preserve {image.mode} in this lossless PNG workflow')
        ImageOps.exif_transpose(image, in_place=True)
        cropped = trim_border(image, tolerance=0, safety_margin_mm=0)
        return save_image(cropped, temp, 'png', metadata_source=image)


def cmd_trim_folders_pdf(args) -> int:
    source, target = Path(args.input), Path(args.destination)
    if not source.is_dir():
        print(item('ERR', source, 'Choose a source folder'))
        return 1
    if reason := routes_cross(source, target, allow_parent_target=True):
        print(item('ERR', target, reason))
        return 1
    if pdf_utils.img2pdf is None:
        print(item('ERR', source, 'Lossless assembly requires img2pdf'))
        return 1

    groups: dict[Path, list[Path]] = {}
    for path in discover_inputs(source):
        groups.setdefault(path.parent, []).append(path)
    if not groups:
        print(item('ERR', source, 'No supported images found'))
        return 1

    target.mkdir(parents=True, exist_ok=True)
    total = sum(map(len, groups.values()))
    results = []
    offset = 0
    for folder, files in groups.items():
        files.sort(key=_order)
        row = {'folder': str(folder), 'pages': [f.name for f in files]}
        results.append(row)
        current = folder
        try:
            # One image at a time bounds peak memory on large sheets. Unique
            # page names also handle a.png and a.jpg in the same folder.
            with tempfile.TemporaryDirectory(dir=args.work_dir or target, prefix='.pages-') as tmp:
                pages = []
                for i, current in enumerate(files, 1):
                    pages.append(_page(current, Path(tmp) / f'{i:06}.png'))
                    print(item('OK', current.name, 'trimmed', offset + i, total), flush=True)
                current = folder
                pdf = Path(tmp) / 'book.pdf'
                pdf_utils.images_to_pdf_from_paths(pages, pdf, mode='lossless')
                result = _publish(pdf, target, folder.name)
                row['output'] = str(result)
                print(item('OK', result, f'{len(pages)} pages, lossless'), flush=True)
        except Exception as error:
            row['error'] = f'{current}: {error}'
            print(item('ERR', current, str(error)), flush=True)
        offset += len(files)
    done = sum('output' in row and 'error' not in row for row in results)
    write_json_report(Path(args.log_dir), {'command': 'trim-folders-pdf', 'results': results})
    print(tally(done, len(groups), 'folders assembled'))
    return 0 if done == len(groups) else 1
