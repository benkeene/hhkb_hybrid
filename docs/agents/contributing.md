# Commits, pushes and pull requests

## Remotes and branches

- `origin` is the user's fork; `upstream` is the original repository.
- `macos-flash` is an open upstream pull request (flashing from macOS). Keep it
  limited to that scope; put nothing else on it.
- `firmware-dev` is the working branch for firmware features. It is based on
  `macos-flash` so the macOS flashing tools are available.

## Rules

1. **Commit and push only when the user asks.** Stage files by name; never
   `git add -A` at the top level. Never stage `local/`, `.hfb`, `.bin` or dumps.
2. **Never open a pull request on your own initiative.** Pull requests post
   publicly under the user's name. Show the title and text first and open it
   only after the user approves that text.
3. **Call out checkpoints.** When a piece of work reaches a natural stopping
   point, say so and suggest reassessing whether to commit and whether a pull
   request makes sense. Typical checkpoints:
   - a feature builds, passes `tools/check_eeprom_refs.py`, and has been
     verified on hardware;
   - a tool or doc change is complete and self-contained;
   - before starting something that changes the EEPROM layout or a safety check;
   - when the branch has grown large enough that it should be split for review.
4. **One topic per commit.** Message style: `Area: what changed` (`Tools:`,
   `Docs:`, `Build:`, `VIA:`, `Firmware:`), with a body that says why and what
   was and was not verified on hardware.
5. **Docs come with the change.** English (`README.md`, `docs/`) is
   authoritative; `docs/ja/` is the Japanese translation (`docs/ja/README.md`
   for the README) and is kept in step. Update both in the same change.
6. **State third-party origins** as described in [licensing.md](licensing.md).
7. Do not change the `qmk_firmware` submodule commit or the build image digest
   without an instruction from the user.
