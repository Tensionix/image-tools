"""Read the supported subset of classic MapInfo WOR files without running them."""
from __future__ import annotations

import hashlib
import math
import re
from dataclasses import dataclass
from pathlib import Path

NUMBER = r'[-+]?(?:\d+(?:\.\d*)?|\.\d+)'
POINT = re.compile(rf'\(\s*({NUMBER})\s*,\s*({NUMBER})\s*\)')
POSITION = re.compile(rf'^\s*(?:Create\s+(Frame|Rect|Line|Point)\s+)?\(\s*{NUMBER}\s*,', re.I)
REGION = re.compile(r'^\s*Create\s+Region\b(.*)$', re.I)
UNSUPPORTED_OBJECT = re.compile(
    r'^[ \t]*Create\b(?![ \t]+(?:frame|line|point|rect|pline|text|region)\b)', re.I | re.M)
TABLE = re.compile(r'^\s*Open Table "([^"]+)"(.*)$', re.I)
UNSAFE = re.compile(r'^\s*(?:delete|update|commit|drop|printwin|save|alter|pack|run|insert|export|'
                    r'kill|rename|write|call|register|import|add column|open file|set printer|'
                    r'set window .*printer|create table|close all|end mapinfo)\b', re.I)


def fingerprint(path):
    stat = path.stat()
    return str(path), stat.st_size, stat.st_mtime_ns


def coordinates(text):
    for line in text.splitlines():
        position = POSITION.match(line)
        if not position:
            continue
        points = [(float(x), float(y)) for x, y in POINT.findall(line)]
        # Stray symbols and rectangles wholly before the page origin do not
        # define the sheet. Keep them in the WOR so MapInfo clips the artwork.
        if points and (position[1] or "").lower() in ("point", "rect"):
            if all(x < 0 for x, _ in points) or all(y < 0 for _, y in points):
                continue
        yield from points


def region_centers(lines):
    """Validate classic WOR polygon blocks and locate their optional label centers."""
    centers = set()
    for index, line in enumerate(lines):
        region = REGION.match(line)
        if not region:
            continue

        def invalid(detail):
            return ValueError(f"Invalid Create Region at layout line {index+1}: {detail}")

        def count(value, minimum):
            value = value.strip()
            if not value.isdecimal() or len(value) > 10 or not minimum <= int(value) <= len(lines):
                raise invalid("invalid contour or vertex count")
            return int(value)

        pos = index + 1
        for _ in range(count(region[1], 1)):
            if pos >= len(lines):
                raise invalid("missing contour")
            vertices = count(lines[pos], 3)
            pos += 1
            for _ in range(vertices):
                if pos >= len(lines) or not POINT.fullmatch(lines[pos].strip()):
                    raise invalid("missing or invalid vertex")
                pos += 1
        if pos < len(lines) and lines[pos].lstrip().startswith("("):
            raise invalid("unexpected extra vertex")
        while pos < len(lines) and re.match(r'^\s*(?:Pen|Brush)\b', lines[pos], re.I):
            pos += 1
        if pos < len(lines) and re.match(r'^\s*Center\b', lines[pos], re.I):
            if not re.fullmatch(rf'\s*Center\s+{POINT.pattern}\s*', lines[pos], re.I):
                raise invalid("invalid center")
            centers.add(pos)
    return centers


@dataclass
class Workspace:
    header: str
    prefix: str
    layouts: list[str]
    dependencies: list
    encoding: str
    digest: str

    def title(self, number):
        """Only literal layout window titles. Never evaluate MapBasic expressions."""
        titles = re.findall(
            r'(?im)^[ \t]*(?:Set[ \t]+Window[ \t]+FrontWindow\(\)[ \t]+|[ \t]+)'
            r'Title[ \t]+"((?:[^"\n]|"")*)"[ \t]*$', self.layouts[number-1])
        return titles[-1].replace('""', '"').strip() if titles else ""

    def bounds_inches(self, number):
        coords = list(coordinates(self.layouts[number-1]))
        if not coords:
            raise ValueError(f"No layout coordinates for report {number}")
        x, y = zip(*coords)
        if min(x) < 0 or min(y) < 0 or max(x+y) > 500:
            raise ValueError("Check layout origin and size (supported range 0..500 inches)")
        return max(x), max(y)

    def extent(self, number, dpi):
        return layout_pixels(self.bounds_inches(number), dpi)

    def write(self, dest, number, dpi, x, y, partial=False, correction=0):
        rows = []
        first_frame = True
        lines = self.layouts[number-1].splitlines()
        centers = region_centers(lines)
        for index, line in enumerate(lines):
            position = POSITION.match(line)
            if position or index in centers:
                frame = position and (position[1] or "").lower() == "frame"
                adjust = correction if first_frame and frame else 0
                if frame:
                    first_frame = False
                def move(match):
                    a, b = map(float, match.groups())
                    return f"({a+(adjust-x)/dpi:.9f},{b-y/dpi:.9f})"
                line = POINT.sub(move, line)
            if re.match(r'^\s*Zoom .*Extents To Fit', line, re.I):
                line = '  Zoom 25 Center (10,13) Extents To Fit'
            rows.append(line)
        text = (self.header if partial else self.prefix) + "\nLayout\n" + "\n".join(rows) + "\n"
        dest.write_text(text, encoding=self.encoding, newline="\r\n")


def inspect_wor(src: Path):
    data = src.read_bytes()
    marker = re.search(rb'(?im)^!Charset\s+([^\s]+)', data)
    encoding = {"windowscyrillic":"cp1251", "windowslatin1":"cp1252",
                "utf-8":"utf-8-sig", "utf8":"utf-8-sig"}.get(marker[1].decode().lower() if marker else "")
    if not encoding:
        raise ValueError(f"{src.name}: unsupported WOR charset")
    text = data.decode(encoding).replace("\r", "")
    if not text.startswith("!Workspace"):
        raise ValueError(f"{src.name}: invalid WOR header")
    text = re.split(r"(?im)^(?:Set Digitizer|Dim WorkspaceMaximizedWindow)\b", text)[0]
    deps, lines = [], []
    for line in text.splitlines():
        if UNSAFE.match(line) and line.strip().lower() != "run command uniquestringname":
            raise ValueError(f"{src.name}: unsupported command {line.strip()[:55]}")
        match = TABLE.match(line)
        if match:
            path = src.parent / match[1]
            if path.suffix.casefold() != ".tab":
                path = Path(str(path)+".TAB")
            path = path.resolve(strict=True)
            deps.append(fingerprint(path))
            for ext in (".dat",".map",".id",".ind",".dbf"):
                if path.with_suffix(ext).is_file():
                    deps.append(fingerprint(path.with_suffix(ext)))
            tail = re.sub(r'\s+Interactive\s*$', '', match[2], flags=re.I)
            line = f'Open Table "{path}"{tail}'
        elif re.match(r'^\s*open\s+table\b', line, re.I):
            raise ValueError(f"{src.name}: unsupported Open Table syntax")
        lines.append(line)
    prefix, *layouts = re.split(r'(?im)^[ \t]*Layout[ \t]*\n', "\n".join(lines))
    if not layouts:
        raise ValueError(f"{src.name}: no classic layout")
    for body in layouts:
        if not re.search(r'(?im)^\s*Set CoordSys Layout Units "in"', body):
            raise ValueError(f"{src.name}: expected layout coordinates in inches")
        if UNSUPPORTED_OBJECT.search(body):
            raise ValueError(f"{src.name}: unsupported layout object")
        region_centers(body.splitlines())
    return Workspace("\n".join(lines[:3]),prefix.rstrip(),layouts,deps,encoding,hashlib.sha256(data).hexdigest())


# Effective A4 geometry in device pixels, measured on the MapInfo 15 PDF driver.
# Check the printer, orientation, page and margins in the COM host before use.
def extent(cols, rows, dpi):
    return tuple(math.floor(n*dpi/600 + .5) for n in
                 (4960+(cols-1)*4677, 7015+(rows-1)*6732))


@dataclass(frozen=True)
class Grid:
    pages: tuple
    size: tuple
    xs: tuple
    ys: tuple
    dpi: int

    @property
    def count(self):
        return len(self.xs)*len(self.ys)


def layout_pixels(bounds, dpi):
    return tuple(math.ceil(side*dpi)+2 for side in bounds)


ADAPTIVE_MAX_DPI = 300
ADAPTIVE_MIN_DPI = 50
NATIVE_DPI = (ADAPTIVE_MAX_DPI, 200, 150, 125, 100)
NATIVE_SIDE = 20_000
TILE_SIDE = 19_500
RECOVERY_PIXELS = 240_000_000


def native_steps(doc, layout):
    """Use the padded device surface, including the last partial A4 page."""
    bounds = doc.bounds_inches(layout)
    # Probe geometry only. Below the normal steps keep the best fit and, if
    # needed, one smaller recovery surface. Never render every integer DPI.
    last = None
    for dpi in (*NATIVE_DPI, *range(NATIVE_DPI[-1]-1, ADAPTIVE_MIN_DPI-1, -1)):
        width, height = layout_pixels(bounds, dpi)
        if max(width,height) > NATIVE_SIDE:
            continue
        grid = geometry(width,height,dpi,"native")
        if max(grid.size) > NATIVE_SIDE:
            continue
        if dpi < NATIVE_DPI[-1] and last is not None and not fits_recovery(grid):
            continue
        yield width,height,grid
        last = grid
        if dpi <= NATIVE_DPI[-1] and fits_recovery(grid):
            return


def fits_recovery(grid):
    return max(grid.size) <= NATIVE_SIDE and math.prod(grid.size) <= RECOVERY_PIXELS


def geometry(width, height, dpi, mode, period=0):
    def cover(size, first, more):
        # Match the printer's half-up rounding, even at the exact edge of a page.
        return max(1, math.ceil(((size-.5)*600/dpi-first)/more)+1)
    whole = cover(width,4960,4677), cover(height,7015,6732)
    w,h = extent(*whole,dpi)
    if mode == "native":
        return Grid(whole,(w,h),(0,),(0,),dpi)
    if mode == "direct" or (mode == "auto" and max(w,h)<=NATIVE_SIDE):
        if max(w,h)>NATIVE_SIDE:
            raise ValueError("Direct export exceeds 20,000 pixels per side. Use automatic or tiled mode.")
        return Grid(whole,(w,h),(0,),(0,),dpi)
    # A strip may span the entire short side. Keep the measured overlap grids
    # for large two-dimensional layouts at 300/600 DPI.
    cols=min(whole[0],max(1,int((TILE_SIDE*600/dpi-4960)//4677)+1))
    rows=min(whole[1],max(1,int((TILE_SIDE*600/dpi-7015)//6732)+1))
    if min(w,h)>TILE_SIDE and dpi in (300,600):
        cols,rows=(5,4) if dpi==300 else (3,2)
    if mode=="tiles" and whole[0]<=cols and whole[1]<=rows:
        if whole[1]>1:
            rows=whole[1]-1
        elif whole[0]>1:
            cols=whole[0]-1
        else:
            raise ValueError("This report already fits on one A4 page")
    w,h=extent(cols,rows,dpi)
    if max(w,h)>TILE_SIDE:
        raise ValueError("A single tile exceeds 19,500 px")
    def positions(length, side, axis):
        if length<=side:
            return (0,)
        unit=math.lcm(dpi,period) if period else dpi
        overlap = max(256, round(side*.028))
        step=((side-overlap)//unit)*unit
        if not period and dpi==300 and axis=="x":
            step=min(step,9600)
        if step<=0:
            raise ValueError("Hatch period incompatible with device size")
        return tuple(range(0,length-side+step,step))
    return Grid((cols,rows),(w,h),positions(width,w,"x"),positions(height,h,"y"),dpi)
