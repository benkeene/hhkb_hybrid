#!/usr/bin/env python3
"""Show the key sensor readings of a keyboard running this repository's QMK.

Sends "AA AA C2 <kind> 00 <first key>" to the QMK Raw HID interface and prints,
for every key, the last ADC reading and the actuation point, laid out like the
keyboard. The firmware only reads RAM for this command: nothing is written to
the keyboard's flash or EEPROM. Needs firmware built with HHKB_SENSOR_READ
(the default).

    python3 tools/read_sensors.py            # one snapshot
    python3 tools/read_sensors.py --watch    # refresh until Ctrl-C
    python3 tools/read_sensors.py --csv      # key,row,col,reading,actuation
"""
import argparse
import json
import struct
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from hhkb_hid import QMK_REPORT_SIZE, get_backend  # noqa: E402
from read_diag import find_target  # noqa: E402

CMD = 0xC2
ROWS, COLS = 4, 15
KEYS = ROWS * COLS
KEYBOARD_JSON = Path(__file__).resolve().parent.parent / "keyboards" / "hhkb_hybrid" / "keyboard.json"
# Physical rows of LAYOUT_60_hhkb (keys per row) and short labels of the default legends.
ROW_LENGTHS = [15, 14, 13, 13, 5]
LABELS = (
    "Esc 1 2 3 4 5 6 7 8 9 0 - = \\ ` "
    "Tab Q W E R T Y U I O P [ ] BS "
    "Ctl A S D F G H J K L ; ' Ent "
    "LSh Z X C V B N M , . / RSh Fn "
    "LA LG Spc RG RA"
).split()


def read_table(io, kind: int) -> list[int]:
    values: list[int] = []
    while len(values) < KEYS:
        first = len(values)
        io.write(b"\x00" + bytes([0xAA, 0xAA, CMD, kind, 0x00, first]).ljust(QMK_REPORT_SIZE, b"\x00"))
        for _ in range(20):  # about 2 seconds
            data = io.read(QMK_REPORT_SIZE + 1, 0.1)
            if not data:
                continue
            if len(data) == QMK_REPORT_SIZE + 1 and data[0] == 0:
                data = data[1:]
            if data[:3] != bytes([0x55, 0x55, CMD]) or data[5] != first:
                continue  # not our answer
            if data[3] != 0x00:
                raise SystemExit("the firmware does not support the sensor readout (build it with HHKB_SENSOR_READ=yes).")
            count = data[4]
            if not count:
                raise SystemExit(f"short answer at key {first}.")
            values += struct.unpack_from(f"<{count}H", data, 6)
            break
        else:
            raise SystemExit("timed out waiting for the keyboard (close the VIA page and retry).")
    return values[:KEYS]


def physical_keys() -> list[tuple[int, int]]:
    layout = json.loads(KEYBOARD_JSON.read_text())["layouts"]["LAYOUT_60_hhkb"]["layout"]
    return [tuple(key["matrix"]) for key in layout]


def render(readings: list[int], actuation: list[int], keys) -> str:
    lines = ["key: reading / actuation point  (* = above the actuation point)"]
    index = 0
    for length in ROW_LENGTHS:
        cells = []
        for _ in range(length):
            row, col = keys[index]
            i = col * ROWS + row
            mark = "*" if readings[i] > actuation[i] else " "
            cells.append(f"{LABELS[index]:>3}{mark}{readings[i]:4d}/{actuation[i]:4d}")
            index += 1
        lines.append("  ".join(cells))
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Show the key sensor readings (read only).")
    parser.add_argument("--watch", action="store_true", help="refresh until Ctrl-C")
    parser.add_argument("--interval", type=float, default=0.2, help="seconds between refreshes with --watch")
    parser.add_argument("--csv", action="store_true", help="print one line per key instead of the layout")
    parser.add_argument("--device", help="QMK Raw HID interface (default: the FLASH TARGET of flash.py --list)")
    parser.add_argument("--backend", choices=["auto", "hidraw", "hidapi"], default="auto", help="HID access (see flash.py)")
    args = parser.parse_args()

    keys = physical_keys()
    backend = get_backend(args.backend)
    target = find_target(backend, args.device)
    io = backend.open(target)
    try:
        actuation = read_table(io, 1)
        while True:
            readings = read_table(io, 0)
            if args.csv:
                print("key,row,col,reading,actuation")
                for index, (row, col) in enumerate(keys):
                    i = col * ROWS + row
                    print(f"{LABELS[index]},{row},{col},{readings[i]},{actuation[i]}")
            else:
                if args.watch:
                    print("\x1b[H\x1b[2J", end="")
                print(render(readings, actuation, keys))
            if not args.watch:
                break
            time.sleep(args.interval)
    except KeyboardInterrupt:
        pass
    finally:
        io.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
