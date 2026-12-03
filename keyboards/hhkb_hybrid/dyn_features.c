// SPDX-License-Identifier: GPL-2.0-or-later
/* Tap dance, combos and key overrides that are edited at run time.
 *
 * The tap dance state machine, the entry formats and the way a stored keycode is
 * pressed (a key event at a position outside the matrix) are adapted from
 * vial-qmk quantum/vial.c (GPL-2.0-or-later, commit dd43959ae5c0). The Vial
 * protocol itself is not implemented: the entries are read and written with the
 * AA AA C3 command below (tools/dyn_features.py).
 *
 * Storage: the settings block 0x08080D00..0x08080FFF, EEPROM offsets 1536..2303
 * right after the VIA window. The stock firmware and the PFU bootloader never
 * write it (docs/reverse-engineering/stm32-analysis.md, 4-3); it is zeroed with
 * the VIA window before a return to the stock firmware (eeprom_driver_erase).
 *
 *   +0  magic 0xD7   +1  layout version   +2  CRC-16 of the entries (LE)
 *   +4  tap dance entries, then combos, then key overrides, 10 bytes each
 *
 * A block whose header is all zero is blank: no entries. A header that does not
 * match (magic, version, CRC) is ignored in the same way, and the entries are
 * zeroed before the next write. Nothing is written at start-up or while typing:
 * only the "set" and "clear" commands write.
 */
#include "quantum.h"
#include "eeprom.h"
#include "process_tap_dance.h"
#include "process_combo.h"
#include "process_key_override.h"
#include "keymap_introspection.h"
#include "led_indicator.h"
#include "dyn_features.h"
#include <string.h>

#define BLOCK_BASE    1536 /* EEPROM offset: 0x08080D00 */
#define BLOCK_SIZE    768
#define BLOCK_MAGIC   0xD7
#define BLOCK_VERSION 1
#define HEADER_SIZE   4
#define ENTRY_SIZE    10
#define TD_ADDR       (BLOCK_BASE + HEADER_SIZE)
#define COMBO_ADDR    (TD_ADDR + ENTRY_SIZE * HHKB_TAP_DANCE_ENTRIES)
#define KO_ADDR       (COMBO_ADDR + ENTRY_SIZE * HHKB_COMBO_ENTRIES)
#define ENTRIES_END   (KO_ADDR + ENTRY_SIZE * HHKB_KEY_OVERRIDE_ENTRIES)
#define ENTRIES_SIZE  (ENTRIES_END - TD_ADDR)
_Static_assert(ENTRIES_END <= BLOCK_BASE + BLOCK_SIZE, "entries exceed the settings block");
_Static_assert(BLOCK_BASE + BLOCK_SIZE <= EEPROM_SIZE, "the settings block is outside the EEPROM driver's range");
_Static_assert(DYNAMIC_KEYMAP_EEPROM_MAX_ADDR < BLOCK_BASE, "the VIA data overlaps the settings block");

typedef struct {
    uint16_t on_tap, on_hold, on_double_tap, on_tap_hold, term;
} td_entry_t;
typedef struct {
    uint16_t input[4];
    uint16_t output;
} combo_entry_t;
typedef struct {
    uint16_t trigger, replacement, layers;
    uint8_t  trigger_mods, negative_mod_mask, suppressed_mods, options; /* options bit 7: enabled */
} ko_entry_t;
_Static_assert(sizeof(td_entry_t) == ENTRY_SIZE && sizeof(combo_entry_t) == ENTRY_SIZE && sizeof(ko_entry_t) == ENTRY_SIZE, "entry size");

enum { KIND_TAP_DANCE = 0, KIND_COMBO, KIND_KEY_OVERRIDE, KIND_COUNT };
static const uint16_t kind_addr[KIND_COUNT]  = {TD_ADDR, COMBO_ADDR, KO_ADDR};
static const uint8_t  kind_count[KIND_COUNT] = {HHKB_TAP_DANCE_ENTRIES, HHKB_COMBO_ENTRIES, HHKB_KEY_OVERRIDE_ENTRIES};

/* ---- storage ---- */

static bool block_valid; /* header and CRC match: the entries are used */
static bool block_blank; /* header all zero */

static uint16_t entries_crc(void) {
    uint16_t crc = 0xFFFF; /* CRC-16/CCITT-FALSE */
    for (uint16_t a = TD_ADDR; a < ENTRIES_END; a++) {
        crc ^= (uint16_t)eeprom_read_byte((const uint8_t *)(uintptr_t)a) << 8;
        for (uint8_t bit = 0; bit < 8; bit++) {
            crc = (crc & 0x8000) ? (uint16_t)((crc << 1) ^ 0x1021) : (uint16_t)(crc << 1);
        }
    }
    return crc;
}

static void check_block(void) {
    uint8_t header[HEADER_SIZE];
    eeprom_read_block(header, (const void *)BLOCK_BASE, HEADER_SIZE);
    block_blank = !(header[0] | header[1] | header[2] | header[3]);
    block_valid = header[0] == BLOCK_MAGIC && header[1] == BLOCK_VERSION && (header[2] | (header[3] << 8)) == entries_crc();
}

static void zero_entries(void) {
    static const uint8_t zero[ENTRY_SIZE] = {0};
    for (uint16_t a = TD_ADDR; a < ENTRIES_END; a += ENTRY_SIZE) {
        eeprom_update_block(zero, (void *)(uintptr_t)a, ENTRY_SIZE);
    }
}

static void write_header(void) {
    uint16_t crc                 = entries_crc();
    uint8_t  header[HEADER_SIZE] = {BLOCK_MAGIC, BLOCK_VERSION, crc & 0xFF, crc >> 8};
    eeprom_update_block(header, (void *)BLOCK_BASE, HEADER_SIZE);
    block_valid = true;
    block_blank = false;
}

/* An entry of a block that is not valid reads as empty. */
static bool entry_get(uint8_t kind, uint8_t index, void *entry) {
    memset(entry, 0, ENTRY_SIZE);
    if (kind >= KIND_COUNT || index >= kind_count[kind]) {
        return false;
    }
    if (block_valid) {
        eeprom_read_block(entry, (const void *)(uintptr_t)(kind_addr[kind] + ENTRY_SIZE * index), ENTRY_SIZE);
    }
    return true;
}

static bool entry_set(uint8_t kind, uint8_t index, const void *entry) {
    if (kind >= KIND_COUNT || index >= kind_count[kind]) {
        return false;
    }
    if (!block_valid) {
        zero_entries(); /* leftovers of an unknown layout */
    }
    eeprom_update_block(entry, (void *)(uintptr_t)(kind_addr[kind] + ENTRY_SIZE * index), ENTRY_SIZE);
    write_header();
    return true;
}

/* ---- pressing a stored keycode ---- */

#define MAGIC_POS 240 /* a key position outside the matrix */
static uint16_t magic_keycode;

uint16_t keymap_key_to_keycode(uint8_t layer, keypos_t key) {
    if (key.row == MAGIC_POS && key.col == MAGIC_POS) {
        return magic_keycode;
    }
    if (key.row < MATRIX_ROWS && key.col < MATRIX_COLS) {
        return keycode_at_keymap_location(layer, key.row, key.col);
    }
    return KC_NO;
}

static void keycode_event(uint16_t keycode, bool pressed) {
    magic_keycode = keycode;
    if (keycode <= QK_MODS_MAX) {
        if (pressed) {
            register_code16(keycode);
        } else {
            unregister_code16(keycode);
        }
    } else {
        action_exec((keyevent_t){.type = KEY_EVENT, .key = {.row = MAGIC_POS, .col = MAGIC_POS}, .pressed = pressed, .time = timer_read() | 1});
    }
}
#define kc_down(kc) keycode_event((kc), true)
#define kc_up(kc)   keycode_event((kc), false)

static void kc_tap(uint16_t keycode) {
    kc_down(keycode);
    wait_ms(TAP_CODE_DELAY);
    kc_up(keycode);
}

/* ---- tap dance ---- */

enum { SINGLE_TAP = 1, SINGLE_HOLD, DOUBLE_TAP, DOUBLE_HOLD, DOUBLE_SINGLE_TAP, MORE_TAPS };
static uint8_t dance_state[HHKB_TAP_DANCE_ENTRIES];
extern tap_dance_action_t tap_dance_actions[HHKB_TAP_DANCE_ENTRIES];

static uint8_t dance_step(const tap_dance_state_t *state) {
    if (state->count == 1) {
        return (state->interrupted || !state->pressed) ? SINGLE_TAP : SINGLE_HOLD;
    }
    if (state->count == 2) {
        return state->interrupted ? DOUBLE_SINGLE_TAP : state->pressed ? DOUBLE_HOLD : DOUBLE_TAP;
    }
    return MORE_TAPS;
}

static void on_each_tap(tap_dance_state_t *state, void *user_data) {
    td_entry_t td;
    entry_get(KIND_TAP_DANCE, (uintptr_t)user_data, &td);
    if (!td.on_tap) {
        return;
    }
    if (state->count == 3) {
        kc_tap(td.on_tap);
        kc_tap(td.on_tap);
        kc_tap(td.on_tap);
    } else if (state->count > 3) {
        kc_tap(td.on_tap);
    }
}

/* The keycode held down between "finished" and "reset" for a step. */
static uint16_t dance_keycode(const td_entry_t *td, uint8_t step, bool *tap_first) {
    *tap_first = false;
    switch (step) {
        case SINGLE_TAP:
            return td->on_tap;
        case SINGLE_HOLD:
            return td->on_hold ? td->on_hold : td->on_tap;
        case DOUBLE_TAP:
            if (td->on_double_tap) {
                return td->on_double_tap;
            }
            *tap_first = td->on_tap != 0;
            return td->on_tap;
        case DOUBLE_HOLD:
            if (td->on_tap_hold) {
                return td->on_tap_hold;
            }
            *tap_first = td->on_tap != 0;
            return td->on_hold ? td->on_hold : td->on_tap;
        case DOUBLE_SINGLE_TAP:
            *tap_first = td->on_tap != 0;
            return td->on_tap;
        default:
            return KC_NO;
    }
}

static void on_finished(tap_dance_state_t *state, void *user_data) {
    uint8_t    index = (uintptr_t)user_data;
    td_entry_t td;
    bool       tap_first;
    entry_get(KIND_TAP_DANCE, index, &td);
    dance_state[index] = dance_step(state);
    uint16_t keycode   = dance_keycode(&td, dance_state[index], &tap_first);
    if (tap_first) {
        kc_tap(td.on_tap);
    }
    if (keycode) {
        kc_down(keycode);
    }
}

static void on_reset(tap_dance_state_t *state, void *user_data) {
    uint8_t    index = (uintptr_t)user_data;
    td_entry_t td;
    bool       tap_first;
    entry_get(KIND_TAP_DANCE, index, &td);
    uint16_t keycode   = dance_keycode(&td, dance_state[index], &tap_first);
    dance_state[index] = 0;
    if (keycode) {
        wait_ms(TAP_CODE_DELAY);
        kc_up(keycode);
    }
}

uint16_t get_tapping_term(uint16_t keycode, keyrecord_t *record) {
    if (keycode >= QK_TAP_DANCE && keycode <= QK_TAP_DANCE_MAX) {
        td_entry_t td;
        if (entry_get(KIND_TAP_DANCE, keycode & 0xFF, &td) && td.term >= 50 && td.term <= 2000) {
            return td.term;
        }
    }
    return TAPPING_TERM;
}

/* ---- combos and key overrides: RAM copies that QMK reads ---- */

extern combo_t  key_combos[HHKB_COMBO_ENTRIES];
static uint16_t combo_keys[HHKB_COMBO_ENTRIES][5]; /* 4 keys and COMBO_END */

static void reload_combos(void) {
    memset(combo_keys, 0, sizeof(combo_keys));
    memset(key_combos, 0, sizeof(combo_t) * HHKB_COMBO_ENTRIES);
    for (uint8_t i = 0; i < HHKB_COMBO_ENTRIES; i++) {
        combo_entry_t entry;
        entry_get(KIND_COMBO, i, &entry);
        memcpy(combo_keys[i], entry.input, sizeof(entry.input));
        key_combos[i].keys    = combo_keys[i];
        key_combos[i].keycode = entry.output;
    }
}

static bool    ko_never; /* false: what a disabled entry's `enabled` points at */
key_override_t hhkb_key_overrides[HHKB_KEY_OVERRIDE_ENTRIES];

static void reload_key_overrides(void) {
    for (uint8_t i = 0; i < HHKB_KEY_OVERRIDE_ENTRIES; i++) {
        ko_entry_t      entry;
        key_override_t *ko = &hhkb_key_overrides[i];
        entry_get(KIND_KEY_OVERRIDE, i, &entry);
        memset(ko, 0, sizeof(*ko));
        ko->trigger           = entry.trigger;
        ko->trigger_mods      = entry.trigger_mods;
        ko->layers            = entry.layers;
        ko->negative_mod_mask = entry.negative_mod_mask;
        ko->suppressed_mods   = entry.suppressed_mods;
        ko->replacement       = entry.replacement;
        ko->options           = entry.options & 0x3F;
        ko->enabled           = (entry.options & 0x80) ? NULL : &ko_never;
    }
}

static void reload(void) {
    reload_combos();
    reload_key_overrides();
}

void dyn_features_init(void) {
    check_block();
    for (uintptr_t i = 0; i < HHKB_TAP_DANCE_ENTRIES; i++) {
        tap_dance_actions[i].fn.on_each_tap       = on_each_tap;
        tap_dance_actions[i].fn.on_dance_finished = on_finished;
        tap_dance_actions[i].fn.on_reset          = on_reset;
        tap_dance_actions[i].user_data            = (void *)i;
    }
    reload();
}

/* ---- unlock: hold two keys to prove that a person is at the keyboard ---- */

#define UNLOCK_WINDOW_MS 30000 /* how long an unlock request waits for the keys */
#define UNLOCK_HOLD_MS   5000
static const uint8_t unlock_keys[][2] = HHKB_UNLOCK_KEYS; /* {row, col} */

static bool     unlocked;
static bool     unlock_pending;
static uint32_t unlock_requested;
static uint32_t unlock_hold_start;

void dyn_features_task(void) {
    if (!unlock_pending) {
        return;
    }
    if (timer_elapsed32(unlock_requested) >= UNLOCK_WINDOW_MS) {
        unlock_pending = false;
        return;
    }
    bool holding = true;
    for (uint8_t i = 0; i < ARRAY_SIZE(unlock_keys); i++) {
        holding = holding && matrix_is_on(unlock_keys[i][0], unlock_keys[i][1]);
    }
    if (!holding) {
        unlock_hold_start = timer_read32();
    } else if (timer_elapsed32(unlock_hold_start) >= UNLOCK_HOLD_MS) {
        unlocked       = true;
        unlock_pending = false;
        led_show_flashes(3);
    }
}

bool dyn_features_blocking_keys(void) {
    return unlock_pending;
}

/* ---- AA AA C3 <op> 00 <kind> <index> <entry: 10 bytes> ----
   Answer: 55 55 C3 <status> ... ; status 00 ok, 01 bad request, 02 locked.
   op 0 info:   <version> <tap dances> <combos> <key overrides> <flags> <hold s>
                flags bit0 unlocked, bit1 unlock waiting, bit2 block valid, bit3 block blank
   op 1 get:    <kind> <index> <entry>
   op 2 set:    writes the entry (unlocked only), answers like get
   op 3 unlock: start waiting for the unlock keys (30 s); they must be held for 5 s
   op 4 lock
   op 5 clear:  zero the whole block (unlocked only) */
enum { OP_INFO = 0, OP_GET, OP_SET, OP_UNLOCK, OP_LOCK, OP_CLEAR };
enum { ST_OK = 0, ST_BAD = 1, ST_LOCKED = 2 };

void dyn_features_command(const uint8_t *data, uint8_t length, uint8_t *response) {
    uint8_t op = data[3], kind = data[5], index = data[6];
    response[3] = ST_BAD;
    switch (op) {
        case OP_INFO:
            break;
        case OP_GET:
        case OP_SET:
            if (length < 7 + ENTRY_SIZE || kind >= KIND_COUNT || index >= kind_count[kind]) {
                return;
            }
            if (op == OP_SET) {
                if (!unlocked) {
                    response[3] = ST_LOCKED;
                    return;
                }
                entry_set(kind, index, &data[7]);
                reload();
            }
            response[3] = ST_OK;
            response[4] = kind;
            response[5] = index;
            entry_get(kind, index, &response[6]);
            return;
        case OP_UNLOCK:
            if (!unlocked) {
                unlock_pending    = true;
                unlock_requested  = timer_read32();
                unlock_hold_start = unlock_requested;
            }
            break;
        case OP_LOCK:
            unlocked       = false;
            unlock_pending = false;
            break;
        case OP_CLEAR:
            if (!unlocked) {
                response[3] = ST_LOCKED;
                return;
            }
            {
                static const uint8_t zero[HEADER_SIZE] = {0};
                zero_entries();
                eeprom_update_block(zero, (void *)BLOCK_BASE, HEADER_SIZE);
                check_block();
                reload();
            }
            break;
        default:
            return;
    }
    response[3] = ST_OK;
    response[4] = BLOCK_VERSION;
    response[5] = HHKB_TAP_DANCE_ENTRIES;
    response[6] = HHKB_COMBO_ENTRIES;
    response[7] = HHKB_KEY_OVERRIDE_ENTRIES;
    response[8] = (unlocked ? 1 : 0) | (unlock_pending ? 2 : 0) | (block_valid ? 4 : 0) | (block_blank ? 8 : 0);
    response[9] = unlock_pending ? (uint8_t)(timer_elapsed32(unlock_hold_start) / 1000) : 0;
}
