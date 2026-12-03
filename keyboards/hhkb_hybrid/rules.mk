# SPDX-License-Identifier: MIT

# STM32L072RBT6 (not in QMK's MCU list; same settings as Duncaen's HHKB Classic port)
MCU_FAMILY = STM32
MCU_SERIES = STM32L0xx
MCU_STARTUP = stm32l0xx
MCU = cortex-m0plus
ARMV = 6

# Application at 0x08010000 (64KiB window written by the stock update)
MCU_LDSCRIPT = STM32L072xB_hhkb

# The PFU bootloader does not set VTOR before jumping to the application
ADEFS += -DCRT0_VTOR_INIT=1

# Custom capacitive matrix (ADC based) - see matrix.c
CUSTOM_MATRIX = lite
SRC += matrix.c

# nRF52832 Bluetooth module link (SPI1 slave)
SRC += nrf_spi.c
SRC += led_indicator.c
SRC += power.c

# Battery low-power run (4 MHz clock, scan every HHKB_LP_SCAN_INTERVAL_MS with
# WFI sleep in between, USB stopped, OpAmp and ADC off between scans). Enabled
# by default. Built with =no the low-power code is left out.
# Disable with: ./tools/build.sh <keymap> -e HHKB_LOW_POWER=no
HHKB_LOW_POWER ?= yes
ifeq ($(strip $(HHKB_LOW_POWER)), yes)
    OPT_DEFS += -DHHKB_LOW_POWER
endif

# Test build for the watchdog / fault fail-safe (docs/troubleshooting.md):
# Ctrl+Alt+Shift+F11 hangs the main loop, Ctrl+Alt+Shift+F12 raises a HardFault.
# Off by default; never for daily use. Enable with: -e HHKB_DIAG_TEST=yes
HHKB_DIAG_TEST ?= no
ifeq ($(strip $(HHKB_DIAG_TEST)), yes)
    OPT_DEFS += -DHHKB_DIAG_TEST
endif

# JIS-on-US correction (Ctrl+Alt+Shift+J). Enabled by default.
# Disable with: ./tools/build.sh <keymap> -e HHKB_JIS_US_TOGGLE=no
HHKB_JIS_US_TOGGLE ?= yes
ifeq ($(strip $(HHKB_JIS_US_TOGGLE)), yes)
    OPT_DEFS += -DHHKB_JIS_US_TOGGLE
endif

# Development: read-only memory read over Raw HID (data EEPROM, PFU bootloader,
# option bytes) for tools/read_mem.py. Off by default.
# Enable with: ./tools/build.sh <keymap> -e HHKB_MEM_READ=yes
HHKB_MEM_READ ?= no
ifeq ($(strip $(HHKB_MEM_READ)), yes)
    OPT_DEFS += -DHHKB_MEM_READ
endif

# Read-only key sensor readout over Raw HID (the last ADC reading and the
# actuation point of each key) for tools/read_sensors.py. Enabled by default.
# Disable with: ./tools/build.sh <keymap> -e HHKB_SENSOR_READ=no
HHKB_SENSOR_READ ?= yes
ifeq ($(strip $(HHKB_SENSOR_READ)), yes)
    OPT_DEFS += -DHHKB_SENSOR_READ
endif
