# Operating rules for AI agents

> English | [日本語](docs/ja/AGENTS.md) — the Japanese page is a translation of this one. If the two differ, this English version is authoritative.

These are the rules that AI agents (Claude Code and others) working in this repository must follow. The procedures for people are in `README.md` and `docs/` (English; the Japanese translation is in `docs/ja/`). **Before you start, read `docs/quickstart.md` and the docs that match your task.**

## Material to read only when needed

This file holds only the rules that always apply. Read the following only for the matching kind of work (do not load all of it). The index is [docs/agents/README.md](docs/agents/README.md).

- When referring to or reusing code or information from other projects (DMK, QMK and so on), or adding a new source file: [docs/agents/licensing.md](docs/agents/licensing.md)
- Before a commit, a push or a pull request: [docs/agents/contributing.md](docs/agents/contributing.md) (never open a pull request on the agent's own judgment)
- When changing the firmware in `keyboards/hhkb_hybrid/`: [docs/agents/firmware-rules.md](docs/agents/firmware-rules.md)

## Operations that involve the real device or hardware

### Operations that need the user's explicit approval

Do the following only **after showing the user the target and the content immediately before running it, and receiving explicit approval**. Do not reuse an earlier approval.

- Writing with `tools/flash.py` (everything except `--list` and `--dry-run`)
- Any write to the keyboard's hidraw (on macOS, the HID interface opened through libhidapi): update commands such as `AA AA E0` / `AA AA F0`, and commands that change VIA settings. The only exceptions are the read-only commands listed in the next section
- `python3 tools/via_keymap.py apply <file>` (it rewrites keys of the keymap stored in the keyboard)
- Every action of `python3 tools/dyn_features.py` except `list`: `unlock`, `lock`, `clear`, and setting a `tap-dance`, `combo` or `override` (`unlock` also stops key presses from being typed while it waits, and needs the user to hold keys)
- DFU-related operations (`dfu-util` and so on)

### Read-only operations allowed without approval

- `python3 tools/flash.py --list`, `python3 tools/flash.py --dry-run <HFB>`
- `python3 tools/flash.py --preflight <HFB>` (the safety check before a write. It sends VIA's `0x01` once, only while QMK is running)
- `python3 tools/hid_clients.py` (macOS. It only looks up, in the I/O Registry, which programs have the keyboard open. Ask the user to stop a program with the command it prints)
- Viewing `lsusb` and sysfs (`/sys/class/hidraw/*/device/uevent`, `report_descriptor` and so on)
- Viewing the kernel log (`journalctl -k`)
- The VIA read commands in "Checking the running firmware (no writes)" of `docs/via.md` (only `0x01` / `0x11` / `0x04` / `0x08`)
- The tools below, which send only commands that read from a keyboard running this repository's QMK (nothing is written to its flash or EEPROM, and no setting or state changes). If one times out, do not retry in a loop: ask the user to close the VIA page
  - `python3 tools/read_diag.py` (reset diagnostics, `AA AA C0`)
  - `python3 tools/read_sensors.py`, also with `--watch` or `--csv` (key sensor readings, `AA AA C2`)
  - `python3 tools/read_mem.py <region> <output>` (EEPROM, bootloader or option bytes, `AA AA C1`; only firmware built with `HHKB_MEM_READ=yes` answers). The output contains PFU code, calibration and Bluetooth pairing data: write it under `local/` only, and never commit or distribute it
  - `python3 tools/via_keymap.py diff <file>` (compares a layout file with the keyboard, VIA `0x11` / `0x04`)
  - `python3 tools/dyn_features.py list` (tap dances, combos and key overrides, `AA AA C3` info / get)
- `python3 tools/stock_keymap.py` (it reads a dump file only and sends nothing to the keyboard)
- Do not run any of these while a `flash.py` write is in progress

### Mandatory checks before a write

1. **Exactly one** HHKB is connected (`--list`)
2. Following `docs/device-state.md`, identify the state (stock firmware / update mode / QMK) and the `FLASH TARGET`, and show them to the user. The stock firmware and the update mode cannot be told apart over USB, so ask the user whether key input works
3. The HFB is the intended one. Confirm with the user which file to write, and check the following with `--dry-run`
   - `match=True`
   - `hfb_kind=QMK` (a QMK HFB) or `hfb_kind=stock (no QMK)` (the stock HFB), as intended
   - For the stock HFB, `sha256sum` is `635b995eb5a15aa50c2cedc60da7d8998fcca8285a09d41d984c07fffcaf9d43` (`header_word=0x11a3`)
   - If the origin of a QMK HFB is unknown (an existing file of unknown version, for example), convert it again with `qmk_to_hfb.py` (check `template ... (sha256 ok)`)
4. The user has closed the VIA page. Confirm with the user that the keyboard to be written is not paired with this computer over Bluetooth (it can stall the transfer; `docs/troubleshooting.md`)
5. Use `--resume` only in the update mode
6. On macOS (`hidapi`), `--preflight <HFB>` ends with `preflight passed`. A QMK HFB cannot be written until the restore rehearsal is done (writing the stock HFB from that computer, confirmed by the user with `--confirm-restore`) (`docs/flashing.md`)

### Prohibited

- Using `--allow-crc-mismatch` or `--allow-unknown-template`
- Bypassing the restore rehearsal or the safety checks, for example by creating or editing `local/restore_rehearsal.json` or by rewriting the safety checks of `flash.py`
- Writing to a hidraw other than the `FLASH TARGET`, or trying the candidate hidraw devices one after another
- Interrupting a write partway
- Writing while more than one HHKB is connected
- Proposing DFU (disassembly) while `04fe:0021` is visible on USB. As long as the keyboard is recognized in the update mode, it can be recovered with `--resume`
- Proposing DFU because of a USB error (`-71`). It is a known symptom that unplugging and replugging cures (`docs/troubleshooting.md`)

### How to run a write

- A write takes about 3 minutes. **Set the command timeout to 600 seconds or more, or run it in the background and watch the output.** With a default timeout (2 minutes, for example) the command is killed in the middle of the transfer, which is the same as interrupting it partway.
- `--device` may be omitted, but always give the `FLASH TARGET` confirmed with `--list` explicitly.
- Keep watching the output while it runs. When `unplug and replug the USB cable` appears, ask the user **immediately** to unplug and replug the USB cable (it waits 180 seconds by default).
- Do not start another `flash.py` while one is running.
- After `done`, wait for the restart, check the result with `--list`, and ask the user to confirm key input.

### Changes to system settings

For operations that need `sudo` or change system settings, such as creating udev rules (`/etc/udev/rules.d`, `sudo udevadm`) or adding the user to the docker group, show the user the content and ask them to do it (the agent does not run them on its own).

### Operations only a person can do

Unplugging and replugging the USB cable, bootmagic (connecting while holding Esc), the power button, inserting and removing batteries, confirming key input, and running `python3 tools/flash.py --confirm-restore`: ask the user for these specifically and wait for the result. Do not go on by assuming they were done.

### When something fails

Follow the table in `docs/troubleshooting.md`. If the keyboard remains in the update mode, write again with `--resume` after getting the user's approval.

### DFU

The DFU mode (shorting R6/R85 on the board) needs physical disassembly and carries risk. Keep the number of times it is entered to a minimum, and complete the work over HID (E0/E1/E2/E3). DFU is limited to isolating a problem or to a last resort.

## Changes to the repository

- Do not commit or distribute `.hfb` or `.bin` files or the contents of `local/` (they contain PFU binaries).
- Do not change the commit of the `qmk_firmware` submodule, or the digest of the build image in `tools/build.sh`, without an instruction from the user.
- Build with `./tools/build.sh [keymap] [options]` at the root of the repository. To use `qmk compile` directly, first copy the definition with `build.sh`.
- After a change that involves the EEPROM, confirm `result: OK` with `python3 tools/check_eeprom_refs.py <bin>`.
- If the EEPROM layout of the VIA-enabled build changes (the number of layers, `VIA_EEPROM_CUSTOM_CONFIG_SIZE` and so on), raise `HHKB_VIA_LAYOUT_VERSION` in `hhkb_hybrid.c`.
- Only append VIA custom keycodes at the end (do not reorder or delete them). After changing the VIA definition, regenerate it with `python3 tools/gen_via_json.py` and commit it. Do not use the value 0 for a dropdown option.
- Details are in "Notes for maintainers and developers" of `docs/via.md`.

## Documentation

- Write `README.md` and `docs/` so that a first-time reader can, from them alone, set up the environment, build, check the state, flash and recover.
- English (`README.md`, `docs/` and this file) is authoritative. `docs/ja/` is the Japanese translation (`docs/ja/README.md` is the Japanese README, `docs/ja/AGENTS.md` the translation of this file); when the English changes, update the Japanese in the same change. If the two disagree, follow the English.
- Do not leave work plans or work logs (`PLAN.md` and so on) in the repository. Write information worth keeping in `README.md` or `docs/`.
- Do not write information specific to a person or an environment, such as user names, home directory paths or device serial numbers.
