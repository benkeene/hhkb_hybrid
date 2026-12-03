#!/usr/bin/env python3
"""Compare a VIA layout file with the keymap in the keyboard, or write it to the keyboard.

For a keyboard running this repository's QMK built with the via keymap. The
file is what VIA's Save + Load tab saves, and what tools/stock_keymap.py writes.

    python3 tools/via_keymap.py diff  local/keymap.via.json   # read only
    python3 tools/via_keymap.py apply local/keymap.via.json   # writes the keys that differ

"diff" only reads (VIA command 0x04). "apply" changes the keymap stored in the
keyboard's EEPROM (VIA command 0x05), the same as assigning keys in VIA; only
keys that differ are written. Close the VIA page first.
"""
import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from hhkb_hid import QMK_REPORT_SIZE, get_backend  # noqa: E402
from read_diag import find_target  # noqa: E402
from stock_keymap import USAGE  # noqa: E402

ROWS, COLS = 4, 15
GET_KEYCODE, SET_KEYCODE, GET_LAYER_COUNT = 0x04, 0x05, 0x11
CODES = {name: usage for usage, name in USAGE.items()}
CODES.update({"KC_NO": 0x0000, "KC_TRNS": 0x0001, "KC_PWR": 0x00A5, "KC_MUTE": 0x00A8, "KC_VOLU": 0x00A9, "KC_VOLD": 0x00AA,
              "KC_MSTP": 0x00AD, "KC_EJCT": 0x00B0, "KC_BRIU": 0x00BD, "KC_BRID": 0x00BE})
NAMES = {code: name for name, code in CODES.items()}


def to_code(name: str) -> int:
    if name in CODES:
        return CODES[name]
    match = re.fullmatch(r"MO\((\d+)\)", name)
    if match and int(match.group(1)) < 32:
        return 0x5220 | int(match.group(1))
    if re.fullmatch(r"0x[0-9a-fA-F]{1,4}", name):
        return int(name, 16)
    raise SystemExit(f"key name not known to this tool: {name} (use VIA to load this file, or write the key as 0xNNNN)")


def to_name(code: int) -> str:
    if code in NAMES:
        return NAMES[code]
    if 0x5220 <= code <= 0x523F:
        return f"MO({code & 0x1F})"
    return f"0x{code:04x}"


def command(io, payload: list[int]) -> bytes:
    io.write(b"\x00" + bytes(payload).ljust(QMK_REPORT_SIZE, b"\x00"))
    for _ in range(20):  # about 2 seconds
        data = io.read(QMK_REPORT_SIZE + 1, 0.1)
        if not data:
            continue
        if len(data) == QMK_REPORT_SIZE + 1 and data[0] == 0:
            data = data[1:]
        if data[0] == payload[0] and bytes(data[1 : len(payload)])[:3] == bytes(payload[1:4]):
            return data
    raise SystemExit("timed out waiting for the keyboard (close the VIA page and retry).")


def main() -> int:
    parser = argparse.ArgumentParser(description="Compare a VIA layout file with the keyboard, or write it.")
    parser.add_argument("action", choices=["diff", "apply"])
    parser.add_argument("file", type=Path, help="VIA layout file (.json)")
    parser.add_argument("--device", help="QMK Raw HID interface (default: the FLASH TARGET of flash.py --list)")
    parser.add_argument("--backend", choices=["auto", "hidraw", "hidapi"], default="auto", help="HID access (see flash.py)")
    args = parser.parse_args()

    wanted = [[to_code(name) for name in layer] for layer in json.loads(args.file.read_text())["layers"]]
    if any(len(layer) != ROWS * COLS for layer in wanted):
        raise SystemExit(f"{args.file}: every layer must have {ROWS * COLS} keys.")

    backend = get_backend(args.backend)
    target = find_target(backend, args.device)
    io = backend.open(target)
    try:
        count = command(io, [GET_LAYER_COUNT])[1]
        if len(wanted) > count:
            raise SystemExit(f"the file has {len(wanted)} layers, the keyboard has {count}.")
        changes = []
        for layer, keys in enumerate(wanted):
            for index, code in enumerate(keys):
                row, col = divmod(index, COLS)
                answer = command(io, [GET_KEYCODE, layer, row, col])
                current = (answer[4] << 8) | answer[5]
                if current != code:
                    changes.append((layer, row, col, current, code))
        for layer, row, col, current, code in changes:
            print(f"layer {layer} row {row} col {col:2d}: {to_name(current):>8} -> {to_name(code)}")
        print(f"{len(changes)} key(s) differ.")
        if args.action == "apply":
            for layer, row, col, _, code in changes:
                command(io, [SET_KEYCODE, layer, row, col, code >> 8, code & 0xFF])
            for layer, row, col, _, code in changes:  # read back
                answer = command(io, [GET_KEYCODE, layer, row, col])
                if (answer[4] << 8) | answer[5] != code:
                    raise SystemExit(f"read-back mismatch at layer {layer} row {row} col {col}.")
            print(f"wrote {len(changes)} key(s); read back and verified.")
    finally:
        io.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
