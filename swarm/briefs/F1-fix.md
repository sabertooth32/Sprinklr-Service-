# F1 · Apply content QA and finish
**Mission:** apply what the three content reviewers found, rebuild, and leave a pack that passes every gate.
**Input:** `<work folder>/validation/Q1-completeness.json`, `Q2-plain-english.json`, `Q3-prospect-lens.json`, and `<work folder>/dossier.json`.
**You do not search.**

## Do
0. Edit `<work folder>/dossier.json` directly from here on. Do not run `engine/merge_parts.py` again: it would rebuild the dossier from the parts and undo your edits. Never change `verdict`, `how_checked` or `prospect_safe` on an evidence record.
1. Read all three reviews. Apply every `block` and `fix` item by editing the dossier. Apply rewrites from Q2 where they keep the meaning.
2. Apply Q3's `evidence_recheck`, `leaks` and `openers`. See the table below.
3. If Q3 found a statement that is no longer true, remove it and anything built on it.
4. Never add a new fact. If a fix needs new evidence, remove the claim instead and list it under open questions.
5. Run `python3 engine/build.py <work folder>/dossier.json`. It must pass validation and the layout gate. The build deletes the old outputs first: a failed build leaves no PDF. `swarm/briefs/B1-build.md` lists what the build prints and how to fix a layout failure. `text is cut off, shorten it` is a layout failure too.
6. Add a gate entry `G7 Content QA` to `meta.validation.gates` with `gate`, `by`, `status` and a one-line `note`, then rebuild once more. Write `by` in plain words, never agent codes: "QA agents and editor". With no G7 row the validation page prints "G7 not run". A row with `status: "fail"` stops the pack.
7. Write every point a person must still check into the dossier's top-level `open_questions` (max 12, one short sentence each, starting with a verb). They print in the SDR brief.
8. Write the items you could not fix into the dossier's top-level `fixes_declined`, so the engine owner sees them. Each is `{item, where, reason}`. Copy every `template_notes` row from Q1 and Q2 there too.

| Q3 found | You do |
|---|---|
| An `evidence_recheck` row that fails | Remove the id from the statement. If no passing id is left, remove the statement. Keep at least 2 strengths and 3 observations, or report it |
| A `leaks` row | Remove or rewrite the sentence. Never keep a decision window, a vendor name, a score or a person in prospect content |
| An `openers` row with `ok: false` | Use Q3's rewrite if it adds no fact. Otherwise open with what a customer sees |

## The new sections: what you may and may not change
You fix wording. You never make a claim stronger.

| Section | You may | You may never |
|---|---|---|
| `channels[].questions` | Shorten an answer. Set a wrong answer to `null`, with `basis: "unknown"` and a `how_to_see` | Drop a question, reorder them, or answer one yourself |
| `channels[].ai_inventory` | Reword. Remove an entry whose evidence was dropped | Add an AI, a platform name or a metric |
| `incumbents` | Shorten `note`, `so_what`, `pitch_when`, `ask_line`. Tighten `say_rule`: `may_name` → `ask_only` → `never_raise` | Loosen a say rule. Raise a grade or a status. Add or change window dates. Name a tool the evidence does not name |
| `board_agenda` | Lower `sdr_use`: `say` → `ask` → `know_only`. Drop a row | Raise `sdr_use`. Change a metric value |
| `voice_of_customer` | Reword a `paraphrase`. Drop a theme | Add a verbatim quote. Change a rating |
| `journey.paths` | End a path earlier. Shorten a step | Add a step, or write `basis: "live_test"` |
| `do_not_say` | Merge two lines that say the same. Keep at least 3 | Drop a line about a person, a score, timing or a named tool |
| `prospect_view` | Remove or soften a statement. Merge two observations that share a journey stage | Set `show_experience_score` or `show_ai_score` to `true`. Leave two observations in one stage |
| `outreach` | Rewrite to the rules in `swarm/briefs/S1-synthesise.md` | Name a tool unless its row says `may_name`. Mention timing, in any form of "renew" or "expires". Write a rating, a review count, an index or a value as a number. Name a contact outside the greeting line. Open with congratulations |
| `objections[].response` | Shorten or reword | Name a contact or a tool. Use a timing word |

## Return
`outputs` (the files listed in `out/build_report.json`), `validation_passed`, `layout_passed`, `changes` (the fixes you applied) and `declined` (the fixes you declined, with reasons). Copy the two booleans from `build_report.json` of your last build.
