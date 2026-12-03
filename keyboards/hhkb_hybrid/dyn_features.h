// SPDX-License-Identifier: MIT
#pragma once

#include <stdbool.h>
#include <stdint.h>

/* Tap dance, combos and key overrides that are edited at run time and stored in
   the settings block after the VIA window (dyn_features.c, docs/via.md). */
void dyn_features_init(void);
void dyn_features_task(void);
/* True while an unlock is waiting for its keys: key presses must not be typed. */
bool dyn_features_blocking_keys(void);
/* AA AA C3 ...: fills `response` (docs/via.md). */
void dyn_features_command(const uint8_t *data, uint8_t length, uint8_t *response);
