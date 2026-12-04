#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Generate the userbar link images of the READMEs (docs/assets/userbar-*.png).

A userbar is the 350x19 forum-signature banner: a colour gradient with diagonal
scanlines, a gloss highlight over the upper half, a 1 px black border, and
outlined pixel text aligned to the right, with a small icon on the left.

Everything is drawn from the tables in this file (the glyphs and icons are
pixel art written out below), using the standard library only, so the output
is identical on every computer. The PNGs are written at twice the size
(700x38) so that they stay sharp on high-density screens; show them with
width="350" height="19".

To add a bar, append to BARS, run this script, and link the new image from
README.md and docs/ja/README.md. To use a character that has no glyph yet, add
it to GLYPHS. `--check` writes nothing and fails if a committed image differs
from what this script would write.
"""
from __future__ import annotations

import argparse
import struct
import sys
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "docs" / "assets"

WIDTH, HEIGHT = 350, 19
SCALE = 2
MARGIN = 7  # between the border and the icon or the text
CENTRE_Y = 9

# Rows of each glyph, top to bottom; '#' is ink. Latin capitals are 5 px tall,
# kana 7 px and kanji 9 px; all are centred on CENTRE_Y.
GLYPHS = {
    "A": ".###. #...# ##### #...# #...#",
    "B": "####. #...# ####. #...# ####.",
    "C": ".#### #.... #.... #.... .####",
    "D": "####. #...# #...# #...# ####.",
    "E": "##### #.... ####. #.... #####",
    "F": "##### #.... ####. #.... #....",
    "G": ".#### #.... #..## #...# .####",
    "H": "#...# #...# ##### #...# #...#",
    "I": "##### ..#.. ..#.. ..#.. #####",
    "J": "....# ....# ....# #...# .###.",
    "K": "#...# #..#. ###.. #..#. #...#",
    "L": "#.... #.... #.... #.... #####",
    "M": "#...# ##.## #.#.# #...# #...#",
    "N": "#...# ##..# #.#.# #..## #...#",
    "O": ".###. #...# #...# #...# .###.",
    "P": "####. #...# ####. #.... #....",
    "Q": ".###. #...# #.#.# #..#. .##.#",
    "R": "####. #...# ####. #..#. #...#",
    "S": ".#### #.... .###. ....# ####.",
    "T": "##### ..#.. ..#.. ..#.. ..#..",
    "U": "#...# #...# #...# #...# .###.",
    "V": "#...# #...# #...# .#.#. ..#..",
    "W": "#...# #...# #.#.# ##.## #...#",
    "X": "#...# .#.#. ..#.. .#.#. #...#",
    "Y": "#...# .#.#. ..#.. ..#.. ..#..",
    "Z": "##### ...#. ..#.. .#... #####",
    " ": "... ... ... ... ...",
    ">": "#.. .#. ..# .#. #..",
    "-": "... ... ### ... ...",
    ".": ". . . . #",
    "/": "....# ...#. ..#.. .#... #....",
    "日": "####### #.....# #.....# #.....# ####### #.....# #.....# #.....# #######",
    "本": "....#.... ....#.... ######### ...###... ..#.#.#.. .#..#..#. #.#####.# ....#.... ....#....",
    "ク": "..#.... ..##### .#....# #....#. ....#.. ...#... .##....",
    "イ": ".....## ...##.. .###... #..#... ...#... ...#... ...#...",
    "ッ": "..... ..... #.#.# #.#.# ....# ...#. .##..",
    "ス": "######. .....#. ....#.. ...#... ..#.#.. .#...#. #.....#",
    "タ": "..#.... ..##### .#....# #.#..#. ...##.. ...#... .##....",
    "ー": "....... ....... ....... ####### ....... ....... .......",
    "ト": "#.... #.... ##... #.##. #.... #.... #....",
    "へ": "....... ....... ..#.... .#.#... #...#.. .....#. ......#",
    "の": "..####. .#.#..# #..#..# #..#..# #.#...# .#...#. ...##..",
    "正": "######### ....#.... ....#.... .#..#.... .#..####. .#..#.... .#..#.... .#..#.... #########",
    "純": "..#....#.. .#...##### #..#...#.. .##..#.#.# .#.#.#.#.# #####.##### ..#....#.. #.#.#..#.# #.#.#..###",
    "復": "..#..#.... .#.####### #.#..####. .#...#..#. ##...####. .#....#... .#...####. .#....##.. .#..##..##",
    "帰": "..#.#####. #.#.....#. #.#.#####. #.#.....#. #.#.###### #.#.#..#.# ..#..##### .#...#.#.# #......#..",
    "語": ".#...##### ####..#... .....####. .##...#.#. .....##### .##....... ####.##### #..#.#...# ####.#####",
}

# Icons, top to bottom. '#' is drawn like the text (foreground colour with an
# outline); the other letters are the colours of ICON_COLOURS; '.' is empty.
ICON_COLOURS = {"w": (255, 255, 255), "r": (200, 0, 30), "g": (60, 60, 60), "b": (20, 45, 115)}
ICONS = {
    "flag-jp": [
        "gggggggggggggggggg",
        "gwwwwwwwwwwwwwwwwg",
        "gwwwwwwwrrwwwwwwwg",
        "gwwwwwwrrrrwwwwwwg",
        "gwwwwwrrrrrrwwwwwg",
        "gwwwwwrrrrrrwwwwwg",
        "gwwwwwrrrrrrwwwwwg",
        "gwwwwwwrrrrwwwwwwg",
        "gwwwwwwwrrwwwwwwwg",
        "gwwwwwwwwwwwwwwwwg",
        "gggggggggggggggggg",
    ],
    "tile-en": [
        "gggggggggggggggggg",
        "gwwwwwwwwwwwwwwwwg",
        "gwwwwwwwwwwwwwwwwg",
        "gwwbbbbbwwbwwwbwwg",
        "gwwbwwwwwwbbwwbwwg",
        "gwwbbbbwwwbwbwbwwg",
        "gwwbwwwwwwbwwbbwwg",
        "gwwbbbbbwwbwwwbwwg",
        "gwwwwwwwwwwwwwwwwg",
        "gwwwwwwwwwwwwwwwwg",
        "gggggggggggggggggg",
    ],
    "play": [
        "#....",
        "##...",
        "###..",
        "####.",
        "#####",
        "####.",
        "###..",
        "##...",
        "#....",
    ],
    "undo": [
        "...#.......",
        "..##.......",
        ".#########.",
        "..##......#",
        "...#......#",
        "..........#",
        "..........#",
        "..########.",
    ],
}

BLUE = ((70, 120, 200), (15, 40, 110))
GREEN = ((70, 165, 90), (10, 80, 35))
AMBER = ((225, 150, 40), (130, 60, 5))

# (file name, text, (top colour, bottom colour), icon)
BARS = [
    ("userbar-ja.png", "DOCS IN 日本語", BLUE, "flag-jp"),
    ("userbar-en.png", "DOCS IN ENGLISH", BLUE, "tile-en"),
    ("userbar-quickstart.png", "START HERE > QUICKSTART", GREEN, "play"),
    ("userbar-restore.png", "RESTORE STOCK FIRMWARE", AMBER, "undo"),
    ("userbar-quickstart-ja.png", "クイックスタート", GREEN, "play"),
    ("userbar-restore-ja.png", "純正 FW への復帰", AMBER, "undo"),
]

FOREGROUND = (255, 255, 255)
OUTLINE = (0, 0, 0)
SCANLINE = 0.82  # brightness of every fourth diagonal
GLOSS = 70 / 255  # how much white the highlight adds
GLOSS_CENTRE_Y, GLOSS_RX, GLOSS_RY = -3, WIDTH / 2 + 40, 11


def render(text: str, colours, icon: str) -> list[list[tuple[int, int, int]]]:
    top, bottom = colours
    px = []
    for y in range(HEIGHT):
        t = y / (HEIGHT - 1)
        row = []
        for x in range(WIDTH):
            c = [top[k] * (1 - t) + bottom[k] * t for k in range(3)]
            if (x + y) % 4 == 0:
                c = [v * SCANLINE for v in c]
            row.append(tuple(int(v) for v in c))
        px.append(row)

    ink = set()  # pixels in the foreground colour, outlined afterwards
    art = ICONS[icon]
    top_y = CENTRE_Y - len(art) // 2
    for j, line in enumerate(art):
        for i, ch in enumerate(line):
            if ch == "#":
                ink.add((MARGIN + i, top_y + j))
            elif ch != ".":
                px[top_y + j][MARGIN + i] = ICON_COLOURS[ch]

    for y in range(HEIGHT):
        for x in range(WIDTH):
            dx, dy = (x - WIDTH / 2) / GLOSS_RX, (y - GLOSS_CENTRE_Y) / GLOSS_RY
            if dx * dx + dy * dy <= 1:
                px[y][x] = tuple(int(v + (255 - v) * GLOSS) for v in px[y][x])

    glyphs = [GLYPHS[ch].split() for ch in text]
    x = WIDTH - MARGIN - sum(len(g[0]) + 1 for g in glyphs) + 1
    if x < MARGIN + len(art[0]) + 4:
        raise SystemExit(f"error: the text does not fit: {text!r}")
    for g in glyphs:
        top_y = CENTRE_Y - len(g) // 2
        for j, line in enumerate(g):
            for i, ch in enumerate(line):
                if ch == "#":
                    ink.add((x + i, top_y + j))
        x += len(g[0]) + 1

    for ix, iy in ink:
        for ox in (-1, 0, 1):
            for oy in (-1, 0, 1):
                if (ix + ox, iy + oy) not in ink:
                    px[iy + oy][ix + ox] = OUTLINE
    for ix, iy in ink:
        px[iy][ix] = FOREGROUND

    for x in range(WIDTH):
        px[0][x] = px[HEIGHT - 1][x] = (0, 0, 0)
    for y in range(HEIGHT):
        px[y][0] = px[y][WIDTH - 1] = (0, 0, 0)
    return px


def png(px) -> bytes:
    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    raw = bytearray()
    for row in px:
        line = b"\x00" + b"".join(bytes(c) * SCALE for c in row)
        raw += line * SCALE
    header = struct.pack(">IIBBBBB", WIDTH * SCALE, HEIGHT * SCALE, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + chunk(b"IEND", b"")


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate the userbar link images of the READMEs.")
    parser.add_argument("--check", action="store_true", help="write nothing; fail if an image is out of date")
    args = parser.parse_args()

    stale = False
    for name, text, colours, icon in BARS:
        path = OUT_DIR / name
        data = png(render(text, colours, icon))
        if args.check:
            ok = path.exists() and path.read_bytes() == data
            stale |= not ok
            print(f"{'ok' if ok else 'OUT OF DATE'}: {path.relative_to(ROOT)}")
        else:
            OUT_DIR.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
            print(f"wrote {path.relative_to(ROOT)}")
    return 1 if stale else 0


if __name__ == "__main__":
    sys.exit(main())
