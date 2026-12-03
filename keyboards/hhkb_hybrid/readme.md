# HHKB Professional Hybrid (QMK)

> English | [日本語](readme.ja.md) — the Japanese page is a translation of this one. If the two differ, this English version is authoritative.

A QMK board definition that replaces the stock firmware of the HHKB Professional Hybrid (`PD-KB800` series, US layout).

- MCU: STM32L072RBT6 (Cortex-M0+, 128 KiB flash / 20 KiB RAM / built-in EEPROM)
- Placement: starts at `0x08010000`, within 64 KiB (the PFU bootloader at `0x08000000..0x0800FFFF` is left unchanged)
- Bluetooth: through the nRF52832 (EYSHCNZWZ). Both USB and BT are supported
- USB ID: `04fe:0021` (the same as stock). QMK is told apart by the product name "HHKB Hybrid QMK" / bcdDevice 0.20 (the stock application and the PFU update mode are "HHKB-Hybrid" / 0.01)

## Entering the update mode / returning to stock

- **bootmagic**: connecting while holding Esc enters the update mode of the PFU bootloader (used to return to the stock firmware). It resets the QMK settings, and in the `via` keymap it also zeroes the stock keymap table B (the VIA storage area) and the settings block after it.
- From a running QMK, `tools/flash.py` moves to the update mode by itself when a write starts (`AA AA E0` for a QMK HFB; `AA AA F0`, which erases table B, for the stock HFB).
- Entering the update mode with `Fn+Esc` is disabled to prevent accidents. Assigning the `QK_BOOT` key in VIA lets you enter the update mode, but it does not erase table B, so **do not use it to return to stock**.
- Before moving to the update mode, the keyboard disconnects USB and waits 500 ms (the same for E0 / F0 / QK_BOOT / bootmagic).

## Keymaps

- `default`: no VIA (the EEPROM is transient).
- `via`: VIA-enabled. Settings are stored in `0x08080700–0x08080CFF` (the stock keymap table B) by the dedicated driver `eeprom_hhkb.c`. Tap dances, combos and key overrides are stored by `dyn_features.c` in the settings block after it, `0x08080D00–0x08080FFF`. Details: [docs/via.md](../../docs/via.md).

## How start-up works

The PFU bootloader jumps to the application only when the boot flag in the EEPROM and the CRC16 (= HFB header64) match. A raw write over DFU does not update the CRC, so **always write with the HID update (E0–E3)**. Details: [docs/hardware.md](../../docs/hardware.md).

## Build and flash

From the top of the repository:

```sh
./tools/build.sh            # or ./tools/build.sh via
python3 tools/qmk_to_hfb.py qmk_firmware/.build/hhkb_hybrid_default.bin local/HHKB800_FW_A048.hfb local/hhkb_hybrid_default.hfb
python3 tools/flash.py --list
python3 tools/flash.py --device /dev/hidrawN local/hhkb_hybrid_default.hfb
```

The steps in detail: [quickstart.md](../../docs/quickstart.md) (the overall flow), [setup.md](../../docs/setup.md), [build.md](../../docs/build.md), [flashing.md](../../docs/flashing.md), [restore-stock.md](../../docs/restore-stock.md), [via.md](../../docs/via.md).

## Fail-safe / notes on start-up

- The IWDG (about 7 seconds) is started right after start-up and fed in the main loop. On an IWDG reset caused by a hang, or on a CPU exception (HardFault, an interrupt without a handler), `__early_init` records it in the diagnostics record in RAM (`boards/HHKB_HYBRID/hhkb_diag.h`) and starts QMK again. Only when such a reset happens 3 times in a row before 60 seconds of normal operation does the keyboard enter the update mode (entering it after one would drop to the keyboard built into the bootloader on a power cycle, and QMK would not start until it is flashed again; [docs/device-state.md](../../docs/device-state.md)).
- The diagnostics record can be read over Raw HID with `AA AA C0 <offset> 00` (`tools/read_diag.py`).
- Bootmagic is active only on USB power (a start from the power button is also a software reset that passes through bootmagic, so this keeps a misread Esc on battery power from resetting the settings and entering the update mode).
- The PFU bootloader jumps with SysTick running and interrupts disabled, and hands over its own clock and NVIC settings. `__early_init` in `boards/HHKB_HYBRID/board.c` clears the pending SysTick/PendSV, clears the NVIC and switches from the PLL back to MSI before ChibiOS initializes the clocks. Without this, the keyboard stops on an unregistered SysTick exception right after `chSysInit` enables interrupts.
- The IWDG does not stop during STOP, so during STOP the keyboard wakes periodically with LPTIM1 to feed it (`power.c`).

## References

- Duncaen `qmk_firmware` branch `hhkb_classic` (`keyboards/hhkb/classic`) — the base of the matrix and ADC implementation
