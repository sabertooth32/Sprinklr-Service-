# S1a · Synthesise — account, board agenda and people
**Read first:** `swarm/briefs/S1-synthesise.md`. It is your guide: evidence rules, validator rules, section limits.
**Your evidence:** in `<work folder>/digest/`: `index-R1.md`, `index-R2.md`, `index-R8.md`, `index-R9.md`, and the blocks `R1-company.json`, `R2-buying-centres.json`, `R8-why-now.json`, `R9-people-hooks.json`, `R4-channels-volume.json` (roster ids only), `V1-factcheck-company-channels.json`, `V3-people-check.json`, `V4-icp-judge.json`, `V5-red-team.json`.
**Output file:** `<work folder>/parts/a.json` with top-level keys `meta`, `snapshot`, `icp`, `why_now`, `board_agenda`, `buying_centres`, `contacts` (plus optional `extra_evidence`, `not_prospect_safe`).
**You do not run the digest and you do not search.**

## Notes
- `meta`: `account`, `slug` (the work folder name), `run_date`, `region`, `focus`. Leave `validation`, `models`, `connectors` and `reverify_by` to S1c and the code.
- `snapshot.strategic_priorities`: 2 to 6, in the brand's own words, each with a `so_what` for service.
- `snapshot.facts`: two of them follow fixed rules.

| Cover fact | Rule |
|---|---|
| `label: "Service channels"` | `value` is the number alone, e.g. "7". Count only channels in the index: leave out roster rows with `exclude_from_index: true` |
| `label: "Assisted contacts a year"`, `basis: "estimate"` | The cover prints the value model's own total, "About 9.8M". Your number is replaced. Keep the label and the basis exactly |
| The channel count in a sentence, such as an ICP reason | Write it one way: "N service channels, plus the <excluded row's name>". Two excluded rows? Name both after the count. The same N everywhere |

- `snapshot.why_now_headline`: max 20 words. It names one dated initiative the brand itself announced. No incident. No congratulations. No timing words such as "renewal".
- `icp`: use V4's scorecard. Nine lines, framework order, same points. Each line is `{line, max, points, reason}`: leave out V4's `finding_refs`. The nine `max` values add up to 100. Short reasons, max 14 words each.
- `icp.tier`: A is 75 to 100, B is 55 to 74, C is under 55. If V4's `tier` and `total` disagree, write the tier the total gives.
- `icp.hard_stops`: list all five stops from `framework/01-icp.md`, one row each, never merged. Each has `stop`, `triggered` and a `note` on the evidence.
- `why_now` rows are `{date, type, what, so_what, urgency, evidence, board_row}`, copied from R8's `triggers`. Leave out R8's `internal_only`: S1c handles those triggers. Leave `board_row` out when no board row fits.
- An older V4 or R8 file may say `max_points`, `why_it_matters_for_service` or `finding_ids`. Rename on copy: `max`, `so_what`, `evidence`.
- `why_now`: lead with what gives a respectful reason to talk this quarter. Follow V5: no outages-as-attack, no job cuts, no old penalties in anything an SDR might repeat.
- People stay professional. No complaint, review or private detail about a named person, ever.

## `board_agenda` (new)
Start from `board_agenda` in the R1 block. Check each row against V1's `board_review`. The page is internal: the links are our inference.

| Field | Rule |
|---|---|
| `board_problem` | The board's problem, in its own terms. Max 12 words |
| `board_metric` | `{name, value, period}`. Use V1's value and period where V1 corrected them |
| `service_link` | How customer service moves the metric. Plain words. Max 25 words. Never written as what the board thinks |
| `linked` | Channel ids from the R4 roster that the link runs through. S1c adds gap titles later |
| `link_strength` | `direct`, `plausible` or `none_found`. If you see no link, say `none_found`. Do not stretch |
| `sdr_use` | `say`, `ask` or `know_only`. `say` only when `read` is `page` or `uploaded`. A `summary` row is `ask` or `know_only` |
| `owner` | The title of the executive who owns it. A title, never a name |
| `sprinklr_angle` | Max 20 words. Use only capabilities in the facts file |
| `read` | Copy R1's value: `page`, `uploaded` or `summary` |
| `evidence` | R1 finding ids. A row with no id is not a row |

| Case | You do |
|---|---|
| R1 says `board_disclosure.status: "none_found"` | Write `"board_agenda": []`. Do not build rows from news |
| V1 says `metric_ok: false` and gives no value | Drop the row |
| More than 5 rows | Keep the 5 with the strongest service link |
| A `why_now` trigger supports a row | Set that trigger's `board_row` to the row's number, counting from 1 |

## `contacts`
- Only people V3 marked `current` or `likely_current`. Drop everyone in `remove_from_outreach`. At least 5 people.
- Priority 1 = 5 to 8 people with the best mix of relevance and role confidence. Priority 2 = only after a first reply, or in week two. Priority 3 = know the name, do not contact cold. The kit prints the rule in its "When" column for a priority 2 or 3 name that a sequence lists.
- Apply V3 and V5 opener fixes. An opener never starts with congratulations or praise.
- An opener names no contact but its own. No tool name. No contract or support timing word. No number for a rating, a review count, an index, a score or money. Code fails each of these.

| Field | Where it comes from |
|---|---|
| `name`, `title` | R9 or R2. Use V3's `current_title` where it differs |
| `location`, `linkedin_url`, `lusha_id` | Copy from R9, else R2. Leave the field out when it is empty. Never guess a profile address |
| `career` | Up to 4 short lines, newest first. Public roles only |
| `role_status` | V3's verdict: `current` or `likely_current` |
| `role_evidence_date` | V3's `evidence_date` for the person |
| `centre`, `deal_role`, `priority` | Your judgement from R2 and V4's entry points |
| `hook`, `opener`, `care_about`, `avoid`, `best_channel` | From R9, after V3 and V5 fixes. `hook` max 20 words. `opener` max 25. `care_about` max 3 |
| `evidence` | The role finding V3 confirmed, plus the finding behind the hook. Prefer SAFE ids |

| Code checks this | Detail |
|---|---|
| `role_status: "current"` | Needs one cited record with `category: person`, verdict `confirmed` or `corrected`, inside the 6-month people window. If the role finding is older, V3's row must carry a newer `evidence_date`. Otherwise write `likely_current` |
| The role finding came from a connector | It is internal (`inferred`) unless it carries a public page address. A contact still needs one cited record that code accepts: a page address or a `method` |
| The name in the evidence | The cited role record should name the person. Do not cite another person's finding |

- Do not include `email` or phone fields.
- A hook built on a quote needs a quote finding V3 confirmed. If V3 could not find the quote, write a hook from the person's remit instead.
