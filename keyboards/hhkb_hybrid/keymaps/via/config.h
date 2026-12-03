// SPDX-License-Identifier: MIT
#pragma once

/* EEPROM range of eeprom_hhkb.c: the VIA window (stock keymap table B,
   0x08080700..0x08080CFF, 1536 B) and the settings block after it
   (0x08080D00..0x08080FFF, 768 B, dyn_features.c). VIA keeps to the window. */
#define EEPROM_SIZE 2304
#define DYNAMIC_KEYMAP_EEPROM_MAX_ADDR 1535

/* Entries of dyn_features.c, 10 bytes each in the settings block. Changing a
   count moves the entries after it: raise BLOCK_VERSION in dyn_features.c. */
#define HHKB_TAP_DANCE_ENTRIES 16
#define HHKB_COMBO_ENTRIES 16
#define HHKB_KEY_OVERRIDE_ENTRIES 16
/* Keys to hold for 5 s to unlock writing the entries: Esc and Return, {row, col}. */
#define HHKB_UNLOCK_KEYS {{1, 0}, {3, 14}}

/* 0: Base, 1: Fn, 2..7: free. The Bluetooth key combos (Fn+Ctrl+1..4, Fn+Q, ...)
   check layer 1, so keep Fn there. Changing the count moves the EEPROM layout. */
#define DYNAMIC_KEYMAP_LAYER_COUNT 8

/* 2 bytes of keyboard settings for the VIA "HHKB" menu (layout in hhkb_hybrid.c,
   docs/via.md). Changing the size moves the EEPROM layout. */
#define VIA_EEPROM_CUSTOM_CONFIG_SIZE 2

/* Caps Word: pressing both Shift keys turns it on. */
#define BOTH_SHIFTS_TURNS_ON_CAPS_WORD
