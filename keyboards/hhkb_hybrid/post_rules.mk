# SPDX-License-Identifier: MIT

# EEPROM restricted to the stock keymap table B window (eeprom_hhkb.c), used by
# the via keymap. post_rules.mk runs after the keymap's rules.mk, so the final
# EEPROM_DRIVER is visible here.
ifeq ($(strip $(EEPROM_DRIVER)), custom)
    SRC += eeprom_hhkb.c
endif

# Tap dance, combos and key overrides edited at run time (dyn_features.c). Set
# by the via keymap; needs the custom EEPROM driver.
ifeq ($(strip $(HHKB_DYN_FEATURES)), yes)
    TAP_DANCE_ENABLE = yes
    COMBO_ENABLE = yes
    KEY_OVERRIDE_ENABLE = yes
    SRC += dyn_features.c
    OPT_DEFS += -DHHKB_DYN_FEATURES -DTAPPING_TERM_PER_KEY
endif
