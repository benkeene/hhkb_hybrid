# SPDX-License-Identifier: MIT

# VIA keymap (docs/via.md). Settings live in 0x08080700..0x08080CFF (eeprom_hhkb.c).
VIA_ENABLE = yes
EEPROM_DRIVER = custom

# Caps Word (QK_CAPS_WORD_TOGGLE, or both Shift keys together)
CAPS_WORD_ENABLE = yes

# Tap dance, combos and key overrides stored in the EEPROM (dyn_features.c).
# Build with -e HHKB_DYN_FEATURES=no to leave them out.
HHKB_DYN_FEATURES ?= yes
