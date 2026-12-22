# Q1 · Content QA — completeness and traceability
**Mission:** check the built pack has everything an SDR needs, and that what it says can be traced to evidence.
**Input:** `<work folder>/out/sdr-brief.pdf`, `<work folder>/out/prospect-infographic.pdf`, `<work folder>/out/outreach-kit.md`, `<work folder>/dossier.json`, `<work folder>/validation_report.json`, `<work folder>/out/build_report.json`.
**Also read:** `framework/05-validation-gates.md` (completeness checklist).
**Output file:** `<work folder>/validation/Q1-completeness.json`
**You do not search.**

## Out of scope: fixed template text
The template prints some words on every account: page titles, column headings, legends, stamps, the step-by-step play. That text is not in `dossier.json` and does not change with the account.

| You see | You do |
|---|---|
| Fixed text that is wrong, unclear or contradicts another page | Note it under `template_notes`. Do not ask for a fix. Do not let it change your verdict |
| A fact about the account that is not in the dossier | Flag it under `fixes`. That is in scope |

## Check
1. Every item on the completeness checklist is present in the SDR brief. Name the page.
2. The new pages follow their sections. See the table below.
3. The prospect infographic has every "must have" and none of the "must not have".
4. Trace 15 facts to evidence. See "The 15-fact trace".
5. Numbers agree everywhere: ICP score, indexes, volumes, value range, counts on the validation page.
6. Layout: read every page. Flag cut-off text, overlaps, empty areas, unreadable tables.
7. The writing rules that code also gates. See the table below. Flag each one you find under `fixes`.

| Read | Flag when |
|---|---|
| The infographic, every message and every first line in the kit | A rating, a review count, an index or a value is written as a number. It must be in words |
| The same, plus every ask line and every objection response | A contract or support timing word in any form: "renew", "renewal", "expires", "expiry", "contract end", "end of support" |
| Every message | It names a contact other than the person it is sent to, or names that person outside the greeting line |
| The infographic | Two observations sit in one journey stage. `framing` mentions scores while both score switches are `false` |
| The incumbent scorecard | A dated decision window on a grade C or D row. A row that names a vendor but has status `in-house` |
| The channel count | It is not written one way: "N service channels, plus the <row name>". The cover, the ICP reason and the channels page disagree |
| The cover fact "Assisted contacts a year" | It differs from the value model's base total on the channels page |
| Channel cards | A card prints "Not researched in this run": the channel has no `ai_inventory` key. It needs one, with `[]` when none was found |
| Paper paths | A path has more than five steps, or a scenario has two paths. "No path traced in this run" is not a fault |
| Do-not-say boxes | A box prints "+n more in the dossier": more than six lines on one side |
| The validation page | A gate names an agent code in place of plain words. "G7 not run" is expected when you read: the editor adds the G7 row after you. Do not flag it |
| The outreach kit | The first-lines table has no "When" column, or leaves out a contact a sequence names. A priority 2 or 3 contact shows "Day 1" |

| Page | Printed only when the dossier has | If the section is missing |
|---|---|---|
| Board agenda map | `board_agenda` with at least one row | Mark the item "section missing". It is not a layout fault |
| Incumbent scorecard | `incumbents` | Always present |
| Channel cards | `channels[].questions` | Mark "section missing" |
| What customers say | `voice_of_customer` | Mark "section missing" |
| Paper paths | `journey.paths` | Mark "section missing" |

## The 15-fact trace
Pick 15 facts from the PDFs and the outreach kit. A fact is a number, a date, a name, or a claim about what the brand does.

| From | How many |
|---|---|
| Prospect infographic | 3 |
| Outreach kit | 2 |
| Board agenda map | 2 |
| Incumbent scorecard | 2 |
| Channel cards, with one AI inventory metric | 3 |
| What customers say | 1 |
| Anywhere else in the SDR brief | 2 |

If a page is missing, take its facts from other pages. For each fact:

| Step | Check |
|---|---|
| 1 | Find the evidence id behind it in the dossier |
| 2 | Read the record's `claim` and `quote`. Do the number, the date and the name match what the page says? |
| 3 | Note the record's `how_checked` and `prospect_safe` |
| 4 | A fact on the infographic or in outreach must rest on a `prospect_safe` record |

Flag a fact when it has no id, when the record says something else, or when step 4 fails.

## Extra block
`checklist`: [{item, present: true|false|"section missing", page, note}]
`trace`: [{fact, where, page, evidence_id, how_checked, prospect_safe: true|false, ok: true|false, note}] (15 rows)
`layout_issues`: [{file, page, issue}]
`template_notes`: [{page, text, problem}]
`verdict`: "pass" | "fix" and `fixes`: [{where, what}]
