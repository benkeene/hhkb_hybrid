#!/usr/bin/env python3
"""Dump memory of a keyboard running this repository's QMK built with HHKB_MEM_READ=yes.

Sends "AA AA C1 <region> 00 <offset lo> <offset hi>" to the QMK Raw HID interface
and saves the answers. The firmware only reads memory for this command: nothing
is written to the keyboard's flash or EEPROM.

The EEPROM holds this unit's factory calibration and Bluetooth records, and the
bootloader is PFU's program: keep the files in local/ and do not distribute them.
"""
import argparse
import hashlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from hhkb_hid import QMK_REPORT_SIZE, get_backend  # noqa: E402
from read_diag import find_target  # noqa: E402

CMD = 0xC1
REGIONS = {"eeprom": (0, 0x1800), "bootloader": (1, 0x10000), "option-bytes": (2, 0x20)}


def read_chunk(io, region: int, offset: int) -> bytes:
    request = bytes([0xAA, 0xAA, CMD, region, 0x00, offset & 0xFF, offset >> 8])
    io.write(b"\x00" + request.ljust(QMK_REPORT_SIZE, b"\x00"))
    for _ in range(20):  # about 2 seconds
        data = io.read(QMK_REPORT_SIZE + 1, 0.1)
        if not data:
            continue
        if len(data) == QMK_REPORT_SIZE + 1 and data[0] == 0:
            data = data[1:]
        if data[:3] != bytes([0x55, 0x55, CMD]):
            continue  # not our answer
        if data[3] != 0x00:
            raise SystemExit("the firmware does not support the memory read (build it with -e HHKB_MEM_READ=yes).")
        if data[5] | (data[6] << 8) != offset:
            continue  # answer to another request
        return data[7 : 7 + data[4]]
    raise SystemExit("timed out waiting for the keyboard (close the VIA page and retry).")


def main() -> int:
    parser = argparse.ArgumentParser(description="Dump the EEPROM, the bootloader or the option bytes (read only).")
    parser.add_argument("region", choices=sorted(REGIONS))
    parser.add_argument("output", type=Path, help="file to write, for example local/eeprom.bin")
    parser.add_argument("--device", help="QMK Raw HID interface (default: the FLASH TARGET of flash.py --list)")
    parser.add_argument("--backend", choices=["auto", "hidraw", "hidapi"], default="auto", help="HID access (see flash.py)")
    args = parser.parse_args()

    region, size = REGIONS[args.region]
    backend = get_backend(args.backend)
    target = find_target(backend, args.device)
    passes = []
    io = backend.open(target)
    try:
        for _ in range(2):  # read twice and compare
            data = bytearray()
            while len(data) < size:
                chunk = read_chunk(io, region, len(data))
                if not chunk:
                    raise SystemExit(f"short read at offset 0x{len(data):x}.")
                data += chunk
            passes.append(bytes(data[:size]))
    finally:
        io.close()
    if passes[0] != passes[1]:
        raise SystemExit("the two reads differ; nothing saved. Retry.")
    args.output.write_bytes(passes[0])
    print(f"{args.region}: {size} bytes -> {args.output}  sha256={hashlib.sha256(passes[0]).hexdigest()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
