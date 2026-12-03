#!/usr/bin/env python3
"""Convert the stock firmware's keymap in an EEPROM dump into a VIA layout file.

The stock firmware keeps its keymap (including changes made with PFU's Keymap
Tool, and the DIP SW3-SW5 effects it has baked in) in the data EEPROM, and it
stays there while QMK runs. This script reads a dump made with
tools/read_mem.py and writes a file for "Load" on VIA's Save + Load tab.
It only reads the dump file: nothing is sent to the keyboard.

    python3 tools/read_mem.py eeprom local/eeprom.bin        # HHKB_MEM_READ build
    python3 tools/stock_keymap.py local/eeprom.bin --mode mac --show
    python3 tools/stock_keymap.py local/eeprom.bin --mode mac -o local/stock_keymap.via.json

Format (docs/reverse-engineering/stm32-analysis.md, section 4-4): one byte per
key per layer, a HID keyboard usage except for a few special codes; key number
= 60 - (position in LAYOUT_60_hhkb); three tables for the HHK / Mac / Win modes
selected by DIP SW1 / SW2.
"""
import argparse
import json
import sys
from pathlib import Path

EEPROM_SIZE = 0x1800
MODES = {"hhk": 0, "mac": 1, "win": 2}  # table number n
KEYS = 60
ROWS, COLS = 4, 15
ROW_LENGTHS = [15, 14, 13, 13, 5]
KEYBOARD_JSON = Path(__file__).resolve().parent.parent / "keyboards" / "hhkb_hybrid" / "keyboard.json"
VENDOR_PRODUCT_ID = (0x04FE << 16) | 0x0021
VIA_LAYERS = 8

USAGE = {0x28: "KC_ENT", 0x29: "KC_ESC", 0x2A: "KC_BSPC", 0x2B: "KC_TAB", 0x2C: "KC_SPC", 0x2D: "KC_MINS", 0x2E: "KC_EQL",
         0x2F: "KC_LBRC", 0x30: "KC_RBRC", 0x31: "KC_BSLS", 0x32: "KC_NUHS", 0x33: "KC_SCLN", 0x34: "KC_QUOT", 0x35: "KC_GRV",
         0x36: "KC_COMM", 0x37: "KC_DOT", 0x38: "KC_SLSH", 0x39: "KC_CAPS", 0x46: "KC_PSCR", 0x47: "KC_SCRL", 0x48: "KC_PAUS",
         0x49: "KC_INS", 0x4A: "KC_HOME", 0x4B: "KC_PGUP", 0x4C: "KC_DEL", 0x4D: "KC_END", 0x4E: "KC_PGDN", 0x4F: "KC_RGHT",
         0x50: "KC_LEFT", 0x51: "KC_DOWN", 0x52: "KC_UP", 0x53: "KC_NUM", 0x54: "KC_PSLS", 0x55: "KC_PAST", 0x56: "KC_PMNS",
         0x57: "KC_PPLS", 0x58: "KC_PENT", 0x62: "KC_P0", 0x63: "KC_PDOT", 0x64: "KC_NUBS", 0x65: "KC_APP",
         0x8A: "KC_INT4", 0x8B: "KC_INT5",
         0xE0: "KC_LCTL", 0xE1: "KC_LSFT", 0xE2: "KC_LALT", 0xE3: "KC_LGUI", 0xE4: "KC_RCTL", 0xE5: "KC_RSFT", 0xE6: "KC_RALT", 0xE7: "KC_RGUI"}
USAGE.update({0x04 + i: f"KC_{chr(ord('A') + i)}" for i in range(26)})
USAGE.update({0x1E + i: f"KC_{(i + 1) % 10}" for i in range(10)})
USAGE.update({0x3A + i: f"KC_F{i + 1}" for i in range(12)})
USAGE.update({0x59 + i: f"KC_P{i + 1}" for i in range(9)})
# Codes the stock firmware does not send as the keyboard usage of the same number.
SPECIAL = {0x01: "MO(1)", 0x02: "MO(1)", 0xA5: "MO(2)", 0xA6: "MO(3)",
           0xE8: "KC_VOLD", 0xE9: "KC_VOLU", 0xEA: "KC_MUTE", 0xEB: "KC_EJCT", 0xEC: "KC_BRID", 0xED: "KC_BRIU",
           0x66: "KC_PWR", 0x78: "KC_MSTP"}
RSHIFT, LCTRL = 0xE5, 0xE0
VIA_HEX = {"KC_NO": 0x0000, "KC_TRNS": 0x0001}


def table_offsets(n: int) -> list[int]:
    """EEPROM offsets of layers 0..3 of mode table n."""
    return [n * 0x100, n * 0x100 + 0x80, 0x1400 + n * 0x100, 0x1480 + n * 0x100]


def stock_layers(eeprom: bytes, n: int) -> list[list[int]]:
    """Four layers of 60 stock codes in LAYOUT_60_hhkb order (position p = key number 60 - p)."""
    return [[eeprom[offset + KEYS - p] for p in range(KEYS)] for offset in table_offsets(n)]


def to_via(layers: list[list[int]]) -> tuple[list[list[str]], list[str]]:
    notes: list[str] = []
    result = []
    for number, layer in enumerate(layers):
        names = []
        for p, code in enumerate(layer):
            base = layers[0][p]
            if code in SPECIAL:
                name = SPECIAL[code]
            elif code == 0:
                # While Fn is held the stock firmware still treats a base-layer
                # right Shift as Shift when the Fn-layer code is 0.
                name = "KC_TRNS" if number == 1 and base == RSHIFT else "KC_NO"
            elif code in USAGE:
                name = USAGE[code]
            else:
                name = f"0x{code:04x}"
                notes.append(f"layer {number} position {p}: stock code 0x{code:02x} has no known name; written as the HID usage {name}")
            if number == 1 and base == LCTRL and name != "KC_LCTL":
                if code:
                    notes.append(f"layer 1 position {p}: the stock firmware keeps a base-layer left Control as Control while Fn is held; written as KC_TRNS (stock code 0x{code:02x})")
                name = "KC_TRNS"
            names.append(name)
        result.append(names)
    return result, notes


def physical_order() -> list[tuple[int, int]]:
    layout = json.loads(KEYBOARD_JSON.read_text())["layouts"]["LAYOUT_60_hhkb"]["layout"]
    return [tuple(key["matrix"]) for key in layout]


def show(names: list[str]) -> str:
    lines, index = [], 0
    for length in ROW_LENGTHS:
        lines.append("  " + " ".join(f"{name.removeprefix('KC_'):>5}" for name in names[index : index + length]))
        index += length
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Convert the stock keymap in an EEPROM dump into a VIA layout file (reads the dump only).")
    parser.add_argument("dump", type=Path, help="EEPROM dump from tools/read_mem.py (6144 bytes)")
    parser.add_argument("--mode", choices=sorted(MODES), required=True,
                        help="stock mode whose table to read: DIP SW1/SW2 OFF/OFF or ON/ON = hhk, ON/OFF = win, OFF/ON = mac")
    parser.add_argument("-o", "--output", type=Path, help="VIA layout file to write, for example local/stock_keymap.via.json")
    parser.add_argument("--show", action="store_true", help="print the decoded layers")
    args = parser.parse_args()

    eeprom = args.dump.read_bytes()
    if len(eeprom) != EEPROM_SIZE:
        raise SystemExit(f"{args.dump} is {len(eeprom)} bytes; an EEPROM dump is {EEPROM_SIZE} bytes.")
    layers = stock_layers(eeprom, MODES[args.mode])
    if not any(layers[0]):
        raise SystemExit(f"the {args.mode} table is empty in this dump (never written by the stock firmware).")
    via_layers, notes = to_via(layers)

    used = [number for number, layer in enumerate(layers) if any(layer)]
    print(f"stock {args.mode} table: layers with keys: {used}")
    if eeprom[0x1360]:
        notes.append("0x08081360 is not zero: the stock firmware remaps the mode at start-up (Fn+Ctrl+W / M), so the active table may differ from the DIP switches")
    notes.append("modifier combinations (stock table B, 0x08080700-) are not converted: QMK keeps its own settings in that area, so a dump made on QMK no longer holds them")
    notes.append("the stock table already includes the DIP SW3-SW5 effects; the Bluetooth key combinations are not in the table (QMK has its own)")
    if args.show:
        for number in used:
            print(f"layer {number}:")
            print(show(via_layers[number]))
    for note in notes:
        print(f"note: {note}")

    if args.output:
        order = physical_order()

        def flat(names: list[str]) -> list[str]:
            grid = [["KC_NO"] * COLS for _ in range(ROWS)]
            for (row, col), name in zip(order, names):
                grid[row][col] = name
            return [name for line in grid for name in line]

        out_layers = [flat(via_layers[number]) if number in used else ["KC_TRNS"] * (ROWS * COLS) for number in range(4)]
        out_layers += [["KC_TRNS"] * (ROWS * COLS) for _ in range(VIA_LAYERS - 4)]
        document = {"name": "HHKB Hybrid QMK", "vendorProductId": VENDOR_PRODUCT_ID, "macros": [""] * 16, "layers": out_layers, "encoders": []}
        args.output.write_text(json.dumps(document, indent=1) + "\n")
        print(f"wrote {args.output} (load it on VIA's Save + Load tab)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
