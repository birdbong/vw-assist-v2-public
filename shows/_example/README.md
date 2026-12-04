# show.json format

One folder per show: `shows/<date-name>/`. Copy this folder to start a show.

- `show.json`: the show's settings and its guard. Format below.
- `jobs/`: one-off jobs for this show only. Looked up before `builders/` and the root `jobs/`.
- `logs/`: one log per run, made by the runner. In git. Also `dry_runs.json`, the record the apply rule reads, which is not in git.
- `dumps/`: dumps of the drawing, one JSON file per dump press. Not in git (about 1 MB each).

## Keys

| Key | What it is | Used by |
|---|---|---|
| `format` | Version of this format. `1` for now | runner |
| `event.name` | Event name as it appears on sheets | builders |
| `event.venue` | Venue name | builders |
| `event.date` | Show date as it is printed on the drawings, for example `12.12.26` | builders |
| `event.issued` | Issued date as it is printed on the drawings, for example `12.01.26` | builders |
| `documents` | THE GUARD. A list of names. A job only runs if the open document's full path contains one of them. An empty list blocks everything | runner |
| `read_only` | Optional. `true` means the runner refuses every `apply` on this show's documents, even after a clean dry. Set on a live show file. Removed at migration | runner |
| `extends` | Optional. The folder name of another show. That show's settings are the base and this file's keys go on top. `documents`, `read_only` and `extends` are never taken from the base. One level only. Used by `shows/_scratch` | runner |
| `circuits.scheme` | How circuits are named. Draft values: `letter-number` (F1, G1), `letters` (A, B, C), `case-by-voltage` (small or capital letter by voltage) | power, SFX, cable builders |
| `circuits.by_voltage` | For `case-by-voltage`: which case each voltage uses | power, cable builders |
| `worksheets.suffix` | Text added to worksheet names, for example `- Show` | worksheet builders |
| `title_block.template_sheet` | The sheet whose title block is copied to new sheets | sheet builders |
| `sheets` | Sheet list: number, title, and what goes on it. Shape decided in Phase 4 | sheet builders |
| `layers` | Layer names the builders need, by role. Shape decided in Phase 4 | builders |
| `viewports` | Viewport crops by sheet. Shape decided in Phase 4 | sheet builders |
| `circuits.prefixes` | For `letter-number`: what each letter is, for example `F` 208 V soca, `G` 120 V soca | power, SFX builders |
| `dump.event_text` | Text the dump hunts for: a list of regular expressions, not case sensitive. Put the OLD event name and OLD dates here to find leftovers from the file this one was copied from | `builders/dump.py` |
| `dump.sfx_layer_words`, `dump.stage_layer_words`, `dump.manual_check_class` | Optional. Override the dump's defaults | `builders/dump.py` |
| `_sources`, `_guesses` | Notes for people: where a value came from, and which values are guesses. Nothing reads them | |
| `positions` | Rack, tower and screen positions. Shape decided in Phase 4 | builders |

## Rules

- Only `documents` is required today. The runner stops if it is missing.
- Put the document name in `documents` exactly as it is in the file name, without `.vwx`. After a Save As to a new name, add the new name here. This is the only place the guard lives.
- The settings a job gets are this file as a dict: `ctx.show["event"]["name"]`.
- Changing `show.json` after a dry run means the dry run no longer counts. Run dry again before apply.
- The keys marked "Phase 4" are placeholders. Their shape gets fixed when the first builder that needs them is ported.
