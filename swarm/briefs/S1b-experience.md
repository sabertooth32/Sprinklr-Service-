# S1b · Synthesise — the experience audit
**Read first:** `swarm/briefs/S1-synthesise.md`. It is your guide: evidence rules, validator rules, scoring rules, section limits.
**Your evidence:** in `<work folder>/digest/`: `index-R3a.md`, `index-R3b.md`, `index-R3c.md`, `index-R4.md` to `index-R7.md`, `index-C1.md` to `index-C4.md`, and the blocks for R3a, R3b, R3c, R3j, R4, R5, R6, R7, C1, C2, C3, C4, V1, V2 and V5. Read R1 and R8 blocks only to find AI names (rule 2 in the guide).
**Output file:** `<work folder>/parts/b.json` with top-level keys `channels`, `incumbents`, `journey`, `voice_of_customer`, `maturity`, `gap_map`, `mystery_shop` (plus `extra_evidence`, `not_prospect_safe`).
**You do not run the digest and you do not search.**

Most of your part is a careful copy. The research blocks use the dossier's field names, so you copy them, apply the validators, and drop what did not survive.

| Block | You copy | You leave out (the dossier has no such field) |
|---|---|---|
| Channel cards (C1 to C4) | `questions`, `ai_inventory`, `top_complaints` | `not_visible` |
| R4 `volume_estimates` | `low`, `base`, `high`, `method` into the channel's `volume`. Add `basis`: `disclosed` or `estimate` | `channel_id`, `inputs`, `confidence` |
| R7 `ai_scores` | Each cell as it is: `score`, `basis`, `note`, `evidence` | `channel_id` |
| R6 `paths` | `scenario`, `steps`, `leaves_public_view_at` | nothing |
| R6 `break_points`, `bright_spots` | Into the stage they name. A break point also needs `id`, `capability_ids` and `prospect_safe` from you | `stage` |
| R3j `scorecard` | The fields listed under `incumbents` | `judge_notes`, `inputs_seen` |

A file written before this run's field names may still say `annual_base`, `reason`, `finding_ids`, `why_it_matters_for_service` or `max_points`. Rename on copy: `base`, `note`, `evidence`, `so_what`, `max`.

**Optional fields:** when a value does not apply, leave the key out. Never write `null` or `""`. The schema refuses both, except where this brief says `null` in so many words.

## `channels`
One row per channel in R4's `roster`. Copy `id`, `name`, `type` and `market` exactly. Max 12 rows, at least 4.

| Topic | Rule |
|---|---|
| The two fixed rows | Always keep `help` and `complaints`. Set `exclude_from_index: true` and `volume: null` on both |
| The channel count in any sentence | Write it one way: "N service channels, plus the <excluded row's name>". N counts only channels in the index, so never the rows with `exclude_from_index: true`. The same N as the cover fact "Service channels" |
| A channel agent added a channel | See `roster_additions`. Add the row if you have room |
| `type` | It drives the business case. A self-service assistant is `self_service`, not `chat` |
| `volume` | `{low, base, high, basis, method}`, contacts a year. Use V1's `volume_review` where it disagrees with R4. Record each estimate as an `extra_evidence` record with its method, and cite it. Low confidence means a wide low to high range |
| A sized channel the assisted total leaves out | The total counts voice, chat, messaging, email and social. A `self_service` or `in_person` row is shown but not counted. End its `volume.method` with "Not counted in the assisted total." |
| A monthly figure in a `method` or a `strengths` line | Twelve months of it must agree with the yearly `volume` it sits beside. If it counts more, say what: "all conversations, assistant-only included" |
| A brand or market R4 or a channel agent lists in `gaps` as not researched | Do not score it: every cell `score: null`, `basis: "not_visible"`. Or keep the scores a help page supports, and start `headline_gap` with "Thin: help pages only." Never an index with no caveat |
| `languages`, `entry_point`, `hours`, `login_required` | Copy from the channel card or R4 |
| `headline_gap`, `strengths` | Max 14 words each. Take them from the answers below |

### The ten `questions`
Copy each channel's ten questions from its card in `channel_cards` (blocks C1 to C4). Keep all ten, in this order: `get_in`, `first_contact`, `identity_step`, `time_to_answer`, `finishes_here`, `sent_elsewhere`, `reach_person`, `context_carries`, `afterwards`, `public_failures`.

| Case | You do |
|---|---|
| The answer rests only on a refuted finding | `answer: null`, `basis: "unknown"`, `evidence: []`, and a `how_to_see` |
| V1's `card_review` disagrees | Use `basis_should_be`. Fix the answer or set it to `null` |
| `basis` is `observed`, but every cited record is `via: search_summary` | Change it to `disclosed` |
| `answer` is `null` | `basis: "unknown"`. `how_to_see` is required |
| The question is answered and the card has no `how_to_see`, or an empty one | Leave the key out. Never write `""` or `null` |
| A roster channel has no card | Write all ten with `answer: null`, `basis: "unknown"` and a `how_to_see` each |
| An answer is over 40 words | Shorten it. Never drop a question |

`how_to_see` tells the SDR how to find the answer. Write it one of two ways:

| Form | When |
|---|---|
| `"Live test: LT-4. Note any transcript or survey offer."` | One of your `mystery_shop` tests lists this channel and question in its `feeds` |
| `"Ask: when a chat moves to a call, what does the phone agent see?"` | Every other case. It is a discovery question for the first meeting |

A card line that says "Live test:" with no matching test becomes an "Ask:" line. Or point one of your tests at it.

### `ai_inventory`
Rule 2 in the guide: **every customer-facing AI gets an inventory entry.**

Every channel row carries the key, even when the list is empty: `"ai_inventory": []` means "we looked and found none". A missing key prints "Not researched in this run" on the card.

| Step | You do |
|---|---|
| 1 | Take the rows for each channel from R7's `ai_inventory_merged`. If R7 is missing, take `ai_inventory` from the channel cards. A channel with none gets `[]` |
| 2 | Copy these fields only: `name`, `kind`, `built_or_bought`, `platform`, `launched`, `where_it_appears`, `says_it_completes`, `hands_off_when`, `disclosed_metrics`, `customer_reaction`, `unknowns`, `evidence` |
| 3 | Place each AI in R7's `ai_without_channel` in its `suggested_channel_id`. If no channel fits, put it in `help` and say so in `where_it_appears` |
| 4 | Check the names. Every assistant, bot or AI a customer meets that R1, R8 or any channel file names must now sit in one channel |
| 5 | Keep the brand's exact word in each metric. "Handled" is not "resolved". A pilot is not a roll-out |

- `platform` names a tool only when a cited finding names it. A hint from a job advert stays "Possibly <name>".
- Never turn "unknown" into a guess. An unknown goes in `unknowns` with a `how_to_see`.

### `top_complaints`
Max 3 per channel, copied from the card. Each has a `theme` and evidence ids. Paraphrase. No usernames.

### Scores
- Follow the rubric and the scoring rules in the guide. **Only disclosed or observed facts score.**
- Start from R7's `ai_scores`. Copy each cell: `score`, `basis`, `note`, `evidence`. Take V2's lower score where `ai_score_review` disagrees.
- Never write basis `inferred` on a score. A cell that arrives that way becomes `score: null`, `basis: "not_visible"`, with the hint in `note`.
- R7 missing? Every AI cell is `score: null`, `basis: "not_visible"`, with `note`: "AI footprint not researched in this run".
- The answers to the ten questions are your evidence for the experience scores. `framework/03-maturity-models.md` says which question feeds which dimension.
- Never score from an absence. "We could not see it" is `null`, and becomes a question to ask, not a gap.
- Write a `note` on every cell. The channel card prints it.

## `incumbents` — the scorecard
Copy R3j's `scorecard` rows. Then apply V2's `scorecard_review` and V5's `say_rule_review`, row by row. Keep `historic` rows.

Fields per row: `layer`, `business_unit`, `vendor`, `product`, `status`, `confidence`, `evidence_grade`, `candidate_vendor`, `since`, `last_seen`, `decision_window`, `vs_sprinklr`, `review_signal`, `play`, `pitch_when`, `pitch_what`, `say_rule`, `ask_line`, `ask_when`, `so_what`, `evidence`.

| Rule | Detail |
|---|---|
| Never a bare "Not public" when a candidate exists | If a cited finding names a tool but the proof is grade C or D: `vendor: "Not public"`, `candidate_vendor: "Possibly X"`, `status: "possible"`, `say_rule: "ask_only"`. Say the signal in `so_what`: "Two job adverts, mid 2026. Ask, do not tell." |
| The name must be in the evidence | `vendor` or `product` must appear word for word in the `claim` or `quote` of a cited record. If not, the row may not name it. Code fails the pack otherwise |
| `status: "confirmed"` | Needs `evidence_grade: "A"` |
| `evidence_grade: "A"` | Needs one cited record that is dated, `confirmed` or `corrected`, and not stale. Check the index. None? Write grade C, `status: "possible"`, `say_rule: "ask_only"`. Code fails a `confirmed` or `may_name` row otherwise |
| `say_rule: "may_name"` | Needs grade A or B. V2 and V5 may tighten a say rule. You never loosen one |
| In-house builds | `vendor: "In-house"`, `status: "in-house"`, `product` is the build's public name. Use it only when the brand built the tool itself. Status `in-house` beside a named vendor exempts nothing: code checks that name like any vendor's |
| `vs_sprinklr` | Exactly seven rows, in this order: `one_desk`, `ai_self_service`, `agent_assist`, `quality_analytics`, `social_messaging`, `ai_governance`, `speed_to_change`. A row with no `source` has `verdict: "unknown"` |
| `review_signal` | Only on grade A or B rows, from a `tool_review` finding, with 50 or more reviews. It says how the tool fares. It never says who uses it. No such finding? Leave the key out |
| `since`, `last_seen` | `since` is `{date, kind, evidence[]}`. `last_seen` is a date. Copy both from R3j. No dated evidence? Leave both keys out. Never `null`. Neither date may be after the run date |
| A day nobody saw | A date read from a post id or a link tag, with no validator having seen the post, is written to the month only: `2026-03`. Use V2's `since_yours` and `evidence_date` where they differ |
| A date that is not about use | `last_seen` needs a record that shows the tool in use, on this row's layer. A report that the work was cut back or ended is not one. Leave `last_seen` out and follow the table "One layer, one honest row" |
| `candidate_vendor`, `product` | Leave the key out when there is none. Never `null` or `""` |
| `vs_sprinklr[].source` | A capability id from the facts file, an evidence id, or the text `analyst: <name, date>`. Nothing else. Proof points have no ids |
| `pitch_what` | Capability ids from the facts file |
| `ask_when` | Only for an ask line with a condition: "Only if they raise the second market." Max 14 words. Copy R3j's. Add one when V2 or V5 put a condition on the ask. Leave the key out when there is none. Never write the condition into `ask_line` or `pitch_when` |
| `ask_line` | Max 22 words. The SDR says it aloud, so code checks it like a message. It names its own row's tool only when `say_rule` is `may_name`. No other tool. No contact's name. No number. No timing word in any form: "renew", "renewal", "expires", "expiry", "contract end", "term ends", "end of support", "end of life" |

### One layer, one honest row
| Case | You do |
|---|---|
| One row covers two layers: "telephony, live chat and messaging" | Split it, or label it for the layer the evidence proves. Never grade voice on messaging evidence |
| A named platform is confirmed for messaging. No checked record says it carries phone calls | Two rows. The messaging row keeps its grade. The telephony row is grade C or D, `vendor: "Not public"`, `candidate_vendor: "Possibly X"`, `say_rule: "ask_only"`. No room for two rows? One row, named for messaging only, with `so_what`: "Never tie phones to a product. Ask what runs voice." |
| V2 or V5 called a row an overclaim | Fix the `layer` label and the `say_rule` too, not only the `ask_line` |
| The row's only dated record reports the work reduced or ended | Say so first in `so_what`: "Reported as cut back in March 2026. Current use unknown." Leave `last_seen` out. Write `arithmetic` as: "Seen 2026-03 in a report of cuts. Current use unknown." On a `never_raise` row, end it "Never raise.", not "Ask." |
| A `level`, `sprinklr_ahead` or `incumbent_ahead` mark rests on a finding about the account, in `source` or in `note` | That record must be one a validator checked: verdict `confirmed` or `corrected` in the index. Another checked record says the same? Cite that one. None? `verdict: "unknown"`, and keep the hint in `note` |
| A `note` says nothing was found: "No resolution rate was found" | Check first. Read `ai_inventory[].disclosed_metrics` in the channel cards (C1 to C4) and R7's `ai_inventory_merged`. A published rate or a listed AI there must be used: write it in the `note` and add its id to the row's `evidence` |

### Know-only lines
Some research may not date a window but still helps the SDR. Keep it on the row as a know-only line. It is never said aloud.

| Research holds | The row keeps |
|---|---|
| A vendor end-of-support date for a possible legacy tool, on a grade C or D row | `basis: "unknown"`, no dates. End `arithmetic` with: "Know only: the vendor ends support for the possible tool in 2029. Never say it." Add the finding id to the row's `evidence` |
| A job advert or a brand statement that shows a migration still under way | End `arithmetic` with: "Know only: a move off this layer was still under way in April 2026." Add the finding id |
| R3j wrote such a line | Keep it. Shorten it if you must. Never drop it |

### The estimated decision window
It is an estimated decision window. It is never a "contract end date". It is internal only.

| Case | `decision_window` |
|---|---|
| A cited source states a contract term or an end date | `basis: "stated_term"`, with `from`, `to`, `confidence`, `arithmetic` and the evidence ids |
| A vendor end-of-support date applies, and the row is grade A or B | `basis: "vendor_end_of_support"`, the same fields |
| Anything else | `basis: "unknown"`, `from: null`, `to: null`, `confidence: "low"`, `evidence: []`, and `arithmetic`: "In use since at least <year>. End date unknown. Ask." |

| A dated window needs | Detail |
|---|---|
| Grade A or B on the row, and a named tool | A tool we are not sure of has no window. Use `unknown` |
| A cited record that names the row's tool | Word for word, in its `claim` or `quote` |
| For `stated_term`: the record states the term or an end date of the deal | "a five-year contract", "agreement for three years", "runs until March 2028" |
| For `vendor_end_of_support`: the record states the end of support, with a year | "end of support", "support ends", "retire", "sunset" or "discontinue" |
| No guessed term, in `arithmetic` or in the record | Never "assumed", "typical", "usual", "standard term", "industry norm", "most contracts", "likely 3 years" |

Any of these missing? Write `basis: "unknown"`. Code fails the pack otherwise.

- Quarters look like `"2027-Q3"`. Never assume a 3-year or 5-year term. No window from a start date alone.
- Where V2's `window_yours` differs from R3j's, use V2's and keep the lower confidence.
- R3j missing? Write one row per layer from the harvest `stack_signals`. Grade it from `grade_hint`. Window `unknown`. All seven `vs_sprinklr` verdicts `unknown`. `play: "nurture"`. `say_rule: "ask_only"`.

## `voice_of_customer`
Copy R5's `voice_of_customer` block: `themes`, `ratings`, `signals`, `strengths`, `not_searched`. It is internal. Nothing here is quoted to the prospect.

| Field | Rule |
|---|---|
| `themes` | Max 8, most common first. Drop or reword what V2's `theme_review` calls unfair. Keep hand-off stories between channels as their own theme |
| `paraphrase` | Your own words. Max 25 words. Never a verbatim quote |
| `channel_id`, `stage` | A channel `id` from your `channels`. A journey stage, 1 to 7 |
| `frequency`, `severity`, `source_count`, `date_range` | Copy. One angry review is not a theme |
| `ratings` | `platform`, `market`, `rating`, `review_count`, `as_of`. Firm-level only |
| `signals` | `date`, `what`, `source_kind`. About this firm, not the sector |
| `strengths` | What customers and independent rankings praise. Be fair |
| `not_searched` | Copy R5's list. Add any source R5 names in `gaps` |

## `maturity`
`experience_headline`, `ai_headline`, 2 to 4 `strengths`, one `confidence_note`.

| Field | Rule |
|---|---|
| `strengths` | Write each one as `{text, evidence}`: `{"text": "In-app chat replies in under two minutes.", "evidence": ["R4d-03"]}`. Never a bare sentence |
| `strengths[].text` | One plain sentence. Max 14 words. A real strength, from the answers and the scores |
| `strengths[].evidence` | The record ids the sentence rests on. Prefer SAFE ids |
| What the page prints | "Say" only when every cited record is SAFE in the index. Any other strength prints "Know only". A strength with no evidence is always "Know only" |
| `confidence_note` | One line on how much of the index rests on disclosed facts |

- At least two strengths must rest on SAFE ids. The SDR opens with them.
- Stay inside the quote of each record you cite.

## `journey`
- `scenarios`: the four needs R6 traced.
- `stages`: exactly 7. A break point must rest on evidence that something happens, not on an empty search. Mark `prospect_safe: true` only when every evidence id is SAFE in the index. Include real bright spots.
- `paths`: copy R6's paper paths. One per scenario, so four. They print as small step cards. A scenario with no path prints "No path traced in this run".

| Limit | Rule |
|---|---|
| Steps | Max 5 per path. Code fails a sixth. Merge two small steps before you cut one |
| `what_customer_does` | Max 14 words |
| `what_brand_asks` | Max 10 words |
| A path with no step left | Leave the path out. Say so in `open_questions`: "No paper path for <scenario>: no public help content" |

| Path field | Rule |
|---|---|
| `steps` | `n`, `channel_id`, `what_customer_does`, `what_brand_asks`, `basis`, `evidence`. A step with no evidence is not a step |
| `basis` | `help_page` or `customer_reported`. Never write `live_test`: only the SDR's own test can carry it |
| A step's evidence was refuted | End the path at the step before. Update `leaves_public_view_at` |
| `leaves_public_view_at` | Where the path can no longer be followed from outside: "After login to the app" |

Do not count steps or hand-offs in any summary line.

## `gap_map`
4 to 8 rows. Each `proof` follows rule 4 in the guide: nearest proof first, with its distance stated. If the account builds its own AI, map gaps to the layers around it: orchestration across channels, quality and testing of AI, social and messaging care, analytics. Do not map a gap to replacing what they built.

## `mystery_shop`
5 to 8 live tests from R6's `mystery_shop_tests`, written to `framework/08-live-test-rules.md`.

| Field | Rule |
|---|---|
| `id` | `LT-1` to `LT-8`. Keep R6's ids. The SDR's results come back under them |
| `channel_id`, `channel` | The channel `id`, and a plain label for the SDR |
| `who_can_run` | `anyone_anywhere`, `in_country` or `real_customer`. Required on every test. Copy R6's value. R6 left it out? Work it out from `framework/08-live-test-rules.md`. When unsure, write the stricter one |
| `feeds` | `[{channel_id, question_id}]`. The questions this test answers. Use the ten question ids only |
| `opening_question` | A general question. No claimed account, card, transaction or complaint. Never the word Sprinklr |
| `time_this`, `look_for`, `break_point_looks_like` | Copy from R6. Each test stops before any identity step or form |

- Cover the three largest channels first.
- Keep R6's order: the tests anyone can run come first. The play counts only `anyone_anywhere` tests, so keep at least two.
- Each test should answer a question whose `answer` is `null`, or confirm one break point.
- An older R6 file may carry `score_dimensions` on a test. Leave it out. The dossier has no such field.
