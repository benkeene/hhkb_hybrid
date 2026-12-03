# Notes for AI agents (read on demand)

`AGENTS.md` at the top of the repository holds the rules that always apply
(hardware safety, what never to commit). The files here hold background that
only some tasks need. **Read only the file that matches the task**; do not load
them all.

| Read this | When |
|---|---|
| [licensing.md](licensing.md) | Before copying or adapting code, data or text from another project (DMK, QMK, Duncaen's port, vendor files), and before adding a new source file |
| [contributing.md](contributing.md) | Before committing, pushing, or proposing a pull request |
| [firmware-rules.md](firmware-rules.md) | Before changing firmware under `keyboards/hhkb_hybrid/`, especially anything that touches the EEPROM, timing-sensitive code, or the build options |

Keep these files short and factual. They are rules and references, not plans or
work logs (see "Documentation" in `AGENTS.md`). When a rule changes, edit the file
that owns it instead of adding a new one. Do not write user names, home paths
or serial numbers here.
