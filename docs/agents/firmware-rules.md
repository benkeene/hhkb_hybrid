# Rules for firmware changes

Background: [../en/hardware.md](../en/hardware.md),
[../en/via.md](../en/via.md) ("Notes for maintainers and developers"),
[../en/reverse-engineering/stm32-analysis.md](../en/reverse-engineering/stm32-analysis.md)
(section 4, the EEPROM map).

## EEPROM

- The data EEPROM (`0x08080000–0x080817FF`) holds per-unit factory calibration
  and the bootloader's boot flags. A wrong write can stop the keyboard from
  booting or lose calibration that exists nowhere else.
- The firmware may write only addresses listed in `tools/check_eeprom_refs.py`.
  Extending that list is a design decision: it needs the user's agreement and
  evidence that neither the stock application nor the PFU bootloader uses the
  region (write-routine trace, a dump of the unit, a round trip through stock).
- **Whatever the firmware writes outside the stock firmware's own data, it
  returns to the stock state (zero) before going back to stock** (the `F0`
  path). A new region must be added to that clearing code in the same change.
- Factory calibration (`0x08081000–0x080812FF`) is read only. Never write it.
- No EEPROM writes during normal typing; write only on a setting change, and
  only the words that changed (endurance: `docs/en/hardware.md`).
- After any EEPROM-related change run
  `python3 tools/check_eeprom_refs.py <bin>` and require `result: OK`. If the
  VIA storage layout moves, raise `HHKB_VIA_LAYOUT_VERSION`.

## Reading device memory

- Commands that only read (diagnostics, memory dumps) are allowed over Raw HID.
  Dumps contain PFU code, calibration and Bluetooth pairing data: save them
  under `local/` only.

## Build size and timing

- Link-time optimisation (`LTO_ENABLE=yes`) is an opt-in build option until it
  has been verified on hardware. It can inline across files and change the
  duration of busy-wait delays.
- Timing-sensitive code (matrix scan settle delays, the 4 MHz low-power path,
  the nRF SPI link) must not depend on how the optimiser lays out code: use
  timer-based or cycle-counted waits, keep hardware registers `volatile`, and
  re-test on hardware when optimisation settings change.

## Verification

- Build with `./tools/build.sh <keymap>` from the repository root.
- A change is "verified" only after it ran on hardware, and the docs say which
  paths were and were not tested. Flashing follows `AGENTS.md` without
  exception (explicit approval immediately before every write).
