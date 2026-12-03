# Licensing and referencing other projects

## Licences in play

| Source | Licence | Notes |
|---|---|---|
| This repository | Mixed, per file | The top-level `LICENSE` (MIT) covers files with an `SPDX-License-Identifier: MIT` header. `keyboards/hhkb_hybrid/matrix.c` is `GPL-2.0-or-later` (derived from Duncaen's HHKB Classic port). Every source file carries an SPDX header |
| QMK (`qmk_firmware` submodule) | GPL-2.0-or-later | The built firmware links QMK, so the binary as a whole is GPL |
| DMK (`aroum/dmk`) | MIT, "Copyright (c) 2026 aroum" | Repo-level `LICENSE`; few files carry their own SPDX tag |
| Code vendored inside DMK (`platforms/`, `lib/`: STM32 HAL/CMSIS, FreeRTOS, pico-sdk, u8g2) | Each its own | DMK's MIT does not apply to these; check the file itself |
| PFU binaries (stock firmware, bootloader, nRF image, any `.hfb`, memory dumps) | Proprietary | Covered by no open licence. Never commit or distribute; keep in `local/` |

## Rules

1. **Prefer reimplementing over copying.** Use other projects as a reference
   for behaviour and hardware facts, and write the code fresh for QMK.
2. **Facts need no licence, but get a credit.** Addresses, command bytes, pin
   assignments, timings and algorithms in general can be used freely. Where a
   finding came from another project, say so in the relevant doc or comment
   (project name and file is enough).
3. **If code is copied or closely adapted from DMK** (or any MIT project):
   - keep it in a file of its own where practical;
   - put the original copyright line and `SPDX-License-Identifier: MIT` in the
     header, with a comment naming the source file and commit;
   - make sure the MIT licence text with that copyright notice is in the
     repository (add a notice file if the top-level `LICENSE` does not cover it).
4. **Direction matters.** MIT code may be brought into this repository. Code
   from here that is GPL (`matrix.c`) or built on QMK internals must not be
   offered to an MIT project such as DMK.
5. **A new source file gets an SPDX header.** MIT by default; GPL-2.0-or-later
   if it derives from GPL code.
6. **Tell the reviewer.** When a commit or pull request contains code adapted
   from another project, state the source and licence in the commit message
   and the pull request text. The upstream maintainer decides whether to
   accept it.
7. **When unsure whether something counts as copying, stop and ask the user.**
