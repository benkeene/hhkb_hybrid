#!/usr/bin/env python3
"""Show and edit the tap dances, combos and key overrides of the via build.

The entries live in the keyboard (docs/via.md). Reading needs nothing; writing
needs the keyboard to be unlocked: run "unlock" and hold Esc and Return for
5 seconds. It stays unlocked until "lock" or until the keyboard restarts.

    python3 tools/dyn_features.py list                     # read only
    python3 tools/dyn_features.py unlock
    python3 tools/dyn_features.py tap-dance 0 --tap KC_ESC --hold KC_LCTL
    python3 tools/dyn_features.py combo 0 --keys KC_J KC_K --output KC_ESC
    python3 tools/dyn_features.py override 0 --mods shift --trigger KC_BSPC --replacement KC_DEL
    python3 tools/dyn_features.py tap-dance 0 --off         # empty the entry
    python3 tools/dyn_features.py clear                     # empty everything
    python3 tools/dyn_features.py lock

A tap dance does nothing until a key is assigned to it: put TD(n) on a key in
VIA with the "Any" key, as 0x5700 + n (TD(0) = 0x5700).

Key names: those of tools/via_keymap.py (KC_A, KC_ESC, ...), MO(n), TD(n),
a modifier around a key such as LSFT(KC_1), or 0xNNNN.
"""
import argparse
import re
import struct
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from hhkb_hid import QMK_REPORT_SIZE, get_backend  # noqa: E402
from read_diag import find_target  # noqa: E402
import via_keymap  # noqa: E402

CMD = 0xC3
OP_INFO, OP_GET, OP_SET, OP_UNLOCK, OP_LOCK, OP_CLEAR = range(6)
KINDS = {"tap-dance": 0, "combo": 1, "override": 2}
MOD_WRAP = {"LCTL": 0x0100, "LSFT": 0x0200, "LALT": 0x0400, "LGUI": 0x0800, "RCTL": 0x1100, "RSFT": 0x1200, "RALT": 0x1400, "RGUI": 0x1800}
MOD_BITS = {"lctl": 0x01, "lsft": 0x02, "lalt": 0x04, "lgui": 0x08, "rctl": 0x10, "rsft": 0x20, "ralt": 0x40, "rgui": 0x80,
            "ctrl": 0x11, "shift": 0x22, "alt": 0x44, "gui": 0x88}
KO_ENABLED = 0x80
KO_DEFAULT_OPTIONS = 0x07  # QMK ko_options_default: activate on the trigger, on the modifier, or when a blocking modifier is released
STATUS = {1: "bad request", 2: "the keyboard is locked: run 'unlock' first"}


def to_code(name: str) -> int:
    match = re.fullmatch(r"TD\((\d+)\)", name)
    if match:
        return 0x5700 | int(match.group(1))
    match = re.fullmatch(r"([LR](?:CTL|SFT|ALT|GUI))\((.+)\)", name)
    if match:
        inner = to_code(match.group(2))
        if inner > 0xFF:
            raise SystemExit(f"{name}: a modifier can only wrap a basic key.")
        return MOD_WRAP[match.group(1)] | inner
    return via_keymap.to_code(name)


def to_name(code: int) -> str:
    if 0x5700 <= code <= 0x57FF:
        return f"TD({code & 0xFF})"
    if 0x0100 <= code <= 0x1FFF:
        for name, bits in MOD_WRAP.items():
            if code & 0x1F00 == bits:
                return f"{name}({via_keymap.to_name(code & 0xFF)})"
    return via_keymap.to_name(code)


def mods(names: list[str]) -> int:
    value = 0
    for name in names:
        if name.lower() not in MOD_BITS:
            raise SystemExit(f"unknown modifier {name}: use {', '.join(MOD_BITS)}")
        value |= MOD_BITS[name.lower()]
    return value


def mod_names(value: int) -> str:
    names = []
    for both in ("ctrl", "shift", "alt", "gui"):
        if value & MOD_BITS[both] == MOD_BITS[both]:
            names.append(both)
            value &= ~MOD_BITS[both]
    names += [name for name, bit in MOD_BITS.items() if bit & value and bin(bit).count("1") == 1]
    return "+".join(names) or "-"


def command(io, op: int, kind: int = 0, index: int = 0, entry: bytes = b"") -> bytes:
    io.write(b"\x00" + (bytes([0xAA, 0xAA, CMD, op, 0x00, kind, index]) + entry).ljust(QMK_REPORT_SIZE, b"\x00"))
    for _ in range(30):  # about 3 seconds
        data = io.read(QMK_REPORT_SIZE + 1, 0.1)
        if not data:
            continue
        if len(data) == QMK_REPORT_SIZE + 1 and data[0] == 0:
            data = data[1:]
        if data[:3] != bytes([0x55, 0x55, CMD]):
            continue
        if data[3]:
            if op == OP_INFO:
                raise SystemExit("this firmware has no tap dance / combo / key override storage (via build with HHKB_DYN_FEATURES).")
            raise SystemExit(STATUS.get(data[3], f"status {data[3]}"))
        return data
    raise SystemExit("timed out waiting for the keyboard (close the VIA page and retry).")


def info(io) -> dict:
    data = command(io, OP_INFO)
    return {"version": data[4], "counts": [data[5], data[6], data[7]], "unlocked": bool(data[8] & 1), "waiting": bool(data[8] & 2),
            "valid": bool(data[8] & 4), "blank": bool(data[8] & 8), "held": data[9]}


def describe(kind: int, entry: bytes) -> str | None:
    if not any(entry):
        return None
    if kind == 0:
        tap, hold, double, tap_hold, term = struct.unpack("<5H", entry)
        parts = [f"{label} {to_name(code)}" for label, code in (("tap", tap), ("hold", hold), ("double tap", double), ("tap then hold", tap_hold)) if code]
        return ", ".join(parts) + (f", term {term} ms" if term else "")
    if kind == 1:
        *keys, output = struct.unpack("<5H", entry)
        return " + ".join(to_name(code) for code in keys if code) + f" -> {to_name(output)}"
    trigger, replacement, layers, trigger_mods, negative, _suppressed, options = struct.unpack("<3H4B", entry)
    text = f"{mod_names(trigger_mods)} + {to_name(trigger)} -> {to_name(replacement)}"
    if negative:
        text += f", not with {mod_names(negative)}"
    if layers != 0xFFFF:
        text += f", layers 0x{layers:04x}"
    return text + ("" if options & KO_ENABLED else " (disabled)")


def main() -> int:
    parser = argparse.ArgumentParser(description="Show and edit tap dances, combos and key overrides (via build).")
    parser.add_argument("--device", help="QMK Raw HID interface (default: the FLASH TARGET of flash.py --list)")
    parser.add_argument("--backend", choices=["auto", "hidraw", "hidapi"], default="auto", help="HID access (see flash.py)")
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("list", help="show the state and every entry in use (read only)")
    sub.add_parser("unlock", help="allow writing: hold Esc and Return for 5 seconds when asked")
    sub.add_parser("lock", help="forbid writing again")
    sub.add_parser("clear", help="empty every entry (needs unlock)")
    p = sub.add_parser("tap-dance", help="set tap dance n (needs unlock); assign TD(n) to a key in VIA")
    p.add_argument("index", type=int)
    for option in ("--tap", "--hold", "--double-tap", "--tap-hold"):
        p.add_argument(option)
    p.add_argument("--term", type=int, default=0, help="tapping term in ms, 50-2000 (default: the firmware's, 200)")
    p.add_argument("--off", action="store_true", help="empty the entry")
    p = sub.add_parser("combo", help="set combo n (needs unlock)")
    p.add_argument("index", type=int)
    p.add_argument("--keys", nargs="+", default=[], help="2 to 4 keys pressed together")
    p.add_argument("--output")
    p.add_argument("--off", action="store_true", help="empty the entry")
    p = sub.add_parser("override", help="set key override n (needs unlock)")
    p.add_argument("index", type=int)
    p.add_argument("--mods", nargs="+", default=[], help="modifiers that must be held: shift ctrl alt gui (either side), or lsft rsft ...")
    p.add_argument("--trigger")
    p.add_argument("--replacement")
    p.add_argument("--not-mods", nargs="+", default=[], help="modifiers that must not be held")
    p.add_argument("--off", action="store_true", help="empty the entry")
    args = parser.parse_args()

    entry = bytes(10)  # --off: an empty entry
    if args.action in KINDS and not args.off:
        if args.action == "tap-dance":
            codes = [to_code(name) if name else 0 for name in (args.tap, args.hold, args.double_tap, args.tap_hold)]
            if not any(codes):
                raise SystemExit("give at least one of --tap --hold --double-tap --tap-hold (or --off).")
            if args.term and not 50 <= args.term <= 2000:
                raise SystemExit("--term must be 50-2000 ms.")
            entry = struct.pack("<5H", *codes, args.term)
        elif args.action == "combo":
            if not 2 <= len(args.keys) <= 4 or not args.output:
                raise SystemExit("give --keys with 2 to 4 keys and --output (or --off).")
            keys = [to_code(name) for name in args.keys] + [0] * (4 - len(args.keys))
            entry = struct.pack("<5H", *keys, to_code(args.output))
        else:
            if not args.mods or not args.trigger or not args.replacement:
                raise SystemExit("give --mods, --trigger and --replacement (or --off).")
            held = mods(args.mods)
            entry = struct.pack("<3H4B", to_code(args.trigger), to_code(args.replacement), 0xFFFF, held, mods(args.not_mods), held, KO_ENABLED | KO_DEFAULT_OPTIONS)

    backend = get_backend(args.backend)
    io = backend.open(find_target(backend, args.device))
    try:
        state = info(io)
        if args.action == "list":
            storage = "blank (no entries)" if state["blank"] else "ok" if state["valid"] else "NOT VALID: the entries are ignored and will be emptied by the next write"
            print(f"storage: {storage}; {'unlocked' if state['unlocked'] else 'locked'}")
            for name, kind in KINDS.items():
                used = 0
                for index in range(state["counts"][kind]):
                    text = describe(kind, bytes(command(io, OP_GET, kind, index)[6:16]))
                    if text:
                        used += 1
                        print(f"  {name} {index}: {text}")
                print(f"{name}: {used} of {state['counts'][kind]} in use")
        elif args.action == "unlock":
            if state["unlocked"]:
                print("already unlocked.")
                return 0
            command(io, OP_UNLOCK)
            print("Hold Esc and Return together for 5 seconds (within 30 seconds). Keys are not typed meanwhile.")
            while True:
                time.sleep(0.5)
                state = info(io)
                if state["unlocked"]:
                    print("unlocked (the blue LED flashed three times). It stays unlocked until 'lock' or a restart.")
                    break
                if not state["waiting"]:
                    raise SystemExit("not unlocked: the keys were not held for 5 seconds in time.")
                print(f"  holding: {state['held']} s", end="\r", flush=True)
        elif args.action == "lock":
            command(io, OP_LOCK)
            print("locked.")
        elif args.action == "clear":
            command(io, OP_CLEAR)
            print("every entry is empty.")
        else:
            kind = KINDS[args.action]
            if not 0 <= args.index < state["counts"][kind]:
                raise SystemExit(f"{args.action} index must be 0-{state['counts'][kind] - 1}.")
            answer = command(io, OP_SET, kind, args.index, entry)
            if bytes(answer[6:16]) != entry:
                raise SystemExit("read-back mismatch.")
            print(f"{args.action} {args.index}: {describe(kind, entry) or 'empty'} (written and read back)")
            if args.action == "tap-dance" and any(entry):
                print(f"  assign it to a key in VIA with the Any key: 0x{0x5700 | args.index:04x}")
    finally:
        io.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
