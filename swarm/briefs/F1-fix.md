# F1 · Apply content QA and finish
**Mission:** apply what the three content reviewers found, rebuild, and leave a pack that passes every gate.
**Input:** `<work folder>/validation/Q1-completeness.json`, `Q2-plain-english.json`, `Q3-prospect-lens.json`, and `<work folder>/dossier.json`.
**You do not search.**

## Do
0. Edit `<work folder>/dossier.json` directly from here on. Do not run `engine/merge_parts.py` again: it would rebuild the dossier from the parts and undo your edits. Evidence records are frozen: never change a record's `claim`, `quote`, source, `source_date`, `how_checked`, `verdict` or `prospect_safe`. Code fails the dossier if one differs from the digest. To change wording the prospect reads, change the sentence that cites the record.
1. Read all three reviews. Apply every `block` and `fix` item by editing the dossier. Apply rewrites from Q2 where they keep the meaning.
2. Apply Q3's `evidence_recheck`, `leaks` and `openers`. See the table below.
3. If Q3 found a statement that is no longer true, remove it and anything built on it.
4. Never add a new fact. If a fix needs new evidence, remove the claim instead and list it under open questions. If a reviewer asks for a change to a record's wording, soften the sentence to the record's `quote` instead.
5. Run `python3 engine/build.py <work folder>/dossier.json`. It must pass validation and the layout gate. The build deletes the old outputs first: a failed build leaves no PDF. `swarm/briefs/B1-build.md` lists what the build prints and how to fix a layout failure. `text is cut off, shorten it` is a layout failure too.
6. Add a gate entry `G7 Content QA` to `meta.validation.gates` with `gate`, `by`, `status` and a one-line `note`, then rebuild once more. Write `by` in plain words, never agent codes: "QA agents and editor". With no G7 row the validation page prints "G7 not run". A row with `status: "fail"` stops the pack.
7. Write every point a person must still check into the dossier's top-level `open_questions` (max 12, one short sentence each, starting with a verb). They print in the SDR brief.
8. Write the items you could not fix into the dossier's top-level `fixes_declined`, so the engine owner sees them. Each is `{item, where, reason}`. Copy every `template_notes` row from Q1 and Q2 there too.
9. Never decline a finding only because its cause is in the template or the engine. See the table below.

| The cause is fixed text or code | You do |
|---|---|
| A dossier field on that page can make the page right | Fix it there first: a `status`, a `note`, a `so_what`, a message, an open question. Then report the cause |
| No dossier field can | Report the cause. Add an open question when the SDR could be misled before the owner acts |
| How to report it | A `fixes_declined` row with `owner: "engine"`: `{item, where, reason, owner}`. `reason` says what the SDR sees and what would fix it for every account. List it under `declined` in your return too |
| "The schema has no room" or "fixed wording" | Not a reason by itself to leave a prospect-facing fault. Rewrite within the fields that exist, or remove the claim |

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
| `prospect_view` | Remove or soften a statement. Merge two observations that share a journey stage | Set `show_experience_score` or `show_ai_score` to `true`. Leave two observations in one stage. Say more than the cited record's `quote`: a new tense, a dropped qualifier. Imply their present state when it is not public |
| `outreach` | Rewrite to the rules in `swarm/briefs/S1-synthesise.md` | Name a tool unless its row says `may_name`. Mention timing, in any form of "renew" or "expires". Write a rating, a review count, an index or a value as a number. Name a contact outside the greeting line. Open with congratulations. Write "as a customer sees it" or "what we saw" with no `LT-n` record. Point at something the prospect has not been shown. Touch a topic on the contact's `avoid` list or in `do_not_say`. Leave two colleagues with one body |
| `icp.hard_stops` | Set `status` to `not_checked` when the note says nobody checked | Set a stop to `clear` |
| `evidence` | Nothing | Change any field of a record |
| `objections[].response` | Shorten or reword | Name a contact or a tool. Use a timing word |

## Return
`outputs` (the files listed in `out/build_report.json`), `validation_passed`, `layout_passed`, `changes` (the fixes you applied) and `declined` (the fixes you declined, with reasons). Copy the two booleans from `build_report.json` of your last build.
