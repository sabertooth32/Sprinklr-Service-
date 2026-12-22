# S1 · Synthesis guide (shared by S1a, S1b and S1c)

**Mission:** turn validated research into `<work folder>/dossier.json`. The engine builds every SDR page and the prospect infographic from it. A junior SDR will act on every word.

Three agents each write one part. Code joins them.

| Agent | Writes | Sections |
|---|---|---|
| S1a Account and people | `<work folder>/parts/a.json` | `meta`, `snapshot`, `icp`, `why_now`, `board_agenda`, `buying_centres`, `contacts` |
| S1b Experience audit | `<work folder>/parts/b.json` | `channels`, `incumbents`, `journey`, `voice_of_customer`, `maturity`, `gap_map`, `mystery_shop` |
| S1c Commercial and content | `<work folder>/parts/c.json` | `entry_points`, `upcoming_dates`, `business_case`, `outreach`, `discovery_questions`, `objections`, `do_not_say`, `prospect_view`, `open_questions`, `glossary`, and inside `meta`: `validation`, `models`, `connectors`, `reverify_by` |

- S1a and S1b run at the same time. Neither can read the other's part.
- S1c runs after both. It reads both parts and builds on them.
- You do not search the web. You write from the digest.

## How evidence works (read this twice)
The digest is already built. The digest agent (D1) ran it before you started. **Do not run the digest yourself.** Two writers share this folder.

| Step | What you do |
|---|---|
| 1 | Read `<work folder>/digest/index-<PREFIX>.md` for your areas. PREFIX is the agent id before the hyphen: `R1`, `R3a`, `C2`. One line per finding, nine columns: id, verdict, how checked, prospect (`SAFE`, `PENDING` or `internal`), type, confidence, date, claim, notes |
| 2 | Read `<work folder>/digest/blocks/<agent id>.json` for the structured blocks. Each is one agent's file without its findings list: channel cards, scorecard, board agenda, people, red-team issues |
| 3 | Need more on one record? `<work folder>/digest/evidence.jsonl` holds every record in full, with `how_checked` |
| 4 | **Reference evidence by id only**: `"evidence": ["R4-25", "C2-07"]`. Do not write an `evidence` section. `engine/merge_parts.py` copies the records. Nobody can change a verdict or a prospect-safe flag by hand |
| 5 | Need an estimate of your own, such as a channel volume? Add it under `extra_evidence` in your part: `{"id": "S-01", "claim": "...", "evidence_type": "inferred", "method": "how you worked it out", "source_date": "<run date>", "confidence": "low", "category": "volume"}`. Code stamps it `not_checked` and caps its confidence at medium. It is internal only. Give it an id of its own: never an `LT-` id, never an id the digest holds. The merge stops on either |
| 6 | To hold a SAFE record back from the prospect, list its id under `not_prospect_safe`. You may restrict. You may never widen |

The prospect column of the index:

| Word | Meaning |
|---|---|
| `SAFE` | May go to a prospect |
| `PENDING` | One real check away from SAFE. See "Pending records" below |
| `internal` | Never goes to a prospect |

A finding you cannot find in any index was refuted, or is about a person the people check removed. Do not cite it. The merge stops on an id the digest does not hold: "UNKNOWN evidence ids".

### Evidence records are frozen
The fact-check ends when the digest is built. From then on every record is read-only: for the writers, the builder, the QA agents and the editor.

| Rule | Detail |
|---|---|
| Never change a record | Not its `claim`, `quote`, source (`source_url`, `source_title`), `source_date`, `how_checked`, `verdict` or `prospect_safe`. Code compares each record with the digest and fails the dossier on a difference |
| To change wording the prospect reads | Change the sentence that cites the record. Never the record |
| To hold a SAFE record back | List its id under `not_prospect_safe` in your part (step 6). The merge applies it |
| A record's `claim` says more than its `quote` | Write from the quote. Add an open question: "Open <source> and read the exact line before you use it." |
| Who may change a record | Only V6, through a verdict row and a new digest run. Never by hand |

### Stay inside the quote
This binds every sentence a prospect or a contact reads: `prospect_view`, `outreach`, every `opener` and `hook`. It binds quotation marks on every page.

| The record's `quote` | You write | Never |
|---|---|---|
| Says customers "can" do a thing. It gives no date for when | "Your March release says customers can track a claim in the app." | "You plan to let customers...", "You now let customers...". The quote carries neither tense |
| Carries a qualifier: "about", "up to", "pilot", "development of" | The same qualifier | A sentence without it. "Oversees the development of a framework" is not "oversees the framework" |
| Uses one noun: "committee" | The same noun | A near word: "forum", "board" |
| Is a search summary's wording, and the second source confirmed only part of it | The weaker wording that both sources carry. S1c adds an open question: "Open <source> and read the exact line before you quote it." | The stronger wording |

| Quotation marks | Rule |
|---|---|
| Allowed | Only around words copied from the `quote` of a record a validator checked: `how_checked` of `page` or `two_sources` |
| Our summary of what leadership wants, or of a strategy | No quotation marks. An SDR may repeat quoted words to the brand as its own |

| Also `internal`, whatever else the record says | Why |
|---|---|
| A finding that names a removed person but is not about them | The digest keeps it, with a `removed_person` note. Cite it in internal sections only, and never use the name |
| A disputed finding | One validator refuted it and a stronger check confirmed it. The index notes say "disputed". Only V6 can settle it |

### What "SAFE" means now
A record is SAFE only when it was checked in one of three ways. A validator opened the page. Or a validator found a second source on another site. Or the SDR saw it in a live test. A search summary alone is never SAFE.

| `how_checked` | Meaning | Where you may cite it |
|---|---|---|
| `page` | A validator opened the source page. The researcher's own page read does not count, so expect more PENDING records | Anywhere, when the index says SAFE |
| `two_sources` | A validator found a second source on a different site | Anywhere, when the index says SAFE |
| `live_test` | The SDR saw it in a live test. Ids start `LT-`. You never write one | Anywhere, when the index says SAFE |
| `summary` | Only a search summary was seen again | Internal sections |
| `not_checked` | No validator looked at it | Internal sections |

### Pending records: one check away from SAFE
A record is **pending** when its only shortfall is `how_checked` of `summary` or `not_checked`. Everything else must hold: not inferred, medium or high confidence, dated to the month, fresh, no red-team note. The index prints `PENDING` for exactly these records. Trust the word, do not work it out yourself.

| Rule | Detail |
|---|---|
| You may cite a pending record in `prospect_view`, `contacts` and `outreach` | The catch-up checker (V6) runs after S1c. It tries to open each one |
| V6 removes what it cannot confirm | So build the minimum on SAFE ids first: 2 strengths and 3 observations |
| A disputed record is the one other case | Cite it in those three sections only when no SAFE record makes the point. V6 opens the page. It settles the record, or removes the item |
| No check can save the rest | Never cite an inferred, low-confidence, undated, year-only, stale or red-team-blocked record in those three sections |

## Read first
1. `framework/01-icp.md`, `02-evidence-standard.md`, `03-maturity-models.md`, `04-value-model.md`, `05-validation-gates.md`, `08-live-test-rules.md`.
2. `framework/data/sprinklr-service-facts.json`. It holds the only Sprinklr capabilities, proof points and analyst facts you may use. Use capability `id`s exactly. Its `unverified` list is banned.
3. `engine/schema/dossier.schema.json`. It is the contract. `accounts/_sample/dossier.json` is a complete, passing example.

## Apply the validators before you write anything
The digest already applies fact-check verdicts and red-team blocks to each finding. You apply the validators' reviews to the structured blocks.

| Validator said | You do |
|---|---|
| `refuted` | The digest dropped the finding. Do not use the id. Remove any row or answer that rested only on it |
| `corrected` | Use the corrected claim. The digest already holds it. A `corrected` row with no corrected claim shows as `unverified` |
| `unverified`, `stale`, or a record `not_checked` | Internal sections only |
| V1 `board_review` with `metric_ok: false` | Use V1's value and period, or drop the board row |
| V1 `card_review` | Change the answer's `basis` to `basis_should_be`. Fix the answer, or set it to `null` |
| V1 `volume_review` | Use V1's range where it disagrees with R4 |
| V2 `scorecard_review` | Use `grade_yours`, `status_yours`, `since_yours`, `window_yours`, `vs_fixes` and `say_rule_yours`. If `name_in_quote` is false, the row may not name the tool |
| V2 `ai_score_review` | Take the lower score |
| V2 `theme_review` with `fair: false` | Drop the theme, or reword it as the note says |
| V3 `moved`, `unknown`, or in `remove_from_outreach` | Leave the person out of `contacts`. Findings about a removed person are not in the digest. Do not cite them anywhere. A finding that only names that person is internal: never use the name |
| V6 (runs after you) | It may remove an unsafe evidence id, or a whole item, from `prospect_view`, `contacts` or `outreach` in a part file. It adds one line per removal to `open_questions` in `parts/c.json`. It only removes |
| V4 `irrelevant_findings` | Drop |
| V5 `issues` with severity `block` | Fix or delete. V5 `internal_only` never reaches the prospect |
| V5 `say_rule_review` | Use `say_rule_yours` and `ask_line_fix`. A say rule may only get tighter |

## Five rules that hold in every part
| # | Rule | Detail |
|---|---|---|
| 1 | Never a bare "Not public" when a candidate exists | If any cited evidence names a tool, the row carries `candidate_vendor: "Possibly X"`, grade C or D, and `say_rule: "ask_only"`. Ask, do not tell |
| 2 | Every customer-facing AI gets an inventory entry | Each AI a customer meets, named anywhere in the dossier, sits in one channel's `ai_inventory` |
| 3 | Timing and tool names stay inside | A decision window never appears in `prospect_view` or `outreach`. A vendor or product name never appears in `prospect_view`. Outreach may name a tool only when its incumbent row has `say_rule: "may_name"` |
| 4 | Nearest proof first, with its distance stated | Pick the proof point by country, then industry, then use. Say how near it is at the end of `proof` |
| 5 | One topic, one rule | A barred topic is never asked about or raised in another section. The stricter rule wins everywhere. See below |

### Rule 5 in detail: one topic, one rule
| A topic is barred when | It may not appear as "ask" or "raise" in |
|---|---|
| A `do_not_say` line says never raise it | `why_now[].so_what`, `upcoming_dates[].use`, `entry_points`, `buying_centres[].our_angle`, `discovery_questions`, any opener or message |
| Its board row says `sdr_use: "know_only"` | The same places |
| Its scorecard row says `say_rule: "never_raise"` | The same places |
| A contact's `avoid` list names it | That contact's `opener`, and every message of a sequence that lists them. Not even as a hint |

- Two sections disagree? The stricter one wins. Write "Know only. Do not raise." in the looser one.
- S1a keeps `why_now`, `board_agenda` and `buying_centres` in line with each other. S1c checks all parts last.

### Rule 4 in detail: choosing `proof`
Use proof points from the facts file only. Take the first row of this table that has a match.

| Order | Match | End `proof` with |
|---|---|---|
| 1 | Same country and same industry | "Near: same country and industry." |
| 2 | Same country, another industry | "Near: same country." |
| 3 | Same industry, another country. Prefer APJI | "Fairly near: same industry, other country." |
| 4 | Same use only (the same capability) | "Far: other country and industry. Same use." |

Nothing in rows 1 to 3? S1c adds one line to `open_questions`: "Ask the account executive for a private reference in <country> <industry>."

## Section guide
### Part a (S1a)
| Section | What goes in | Limits |
|---|---|---|
| `meta` | `account`, `slug` (the work folder name), `run_date`, `region`, `focus` | S1c and code fill the rest of `meta` |
| `snapshot` | `one_liner`, `industry`, `hq`, 4–6 `facts`, 2–6 `strategic_priorities` each with a `so_what` for service, `sprinklr_relationship`, `why_now_headline` | One-liner max 25 words. Fact `label` max 32 characters, `value` max 20, e.g. "6.1M". `why_now_headline` max 20 words. The cover prints "Assisted contacts a year" from the value model. See S1a's brief |
| `icp` | V4's scorecard: nine lines in framework order, `total`, `tier`, `verdict`. `hard_stops` lists all five stops, one row each, each with `status` (`clear`, `triggered` or `not_checked`), `triggered` and a `note`. A check nobody ran is `not_checked`, never `clear` | The nine `max` values add up to 100. `verdict` max 25 words. `reason` max 14 words |
| `why_now` | 3–7 dated triggers, most urgent first. Add `board_row` when a trigger supports a board row | `so_what` max 18 words |
| `board_agenda` | 0–5 rows: the board's problem, its metric, how service moves it, what the SDR does with it | `board_problem` max 12 words. `service_link` max 25. `sprinklr_angle` max 20. Up to 2 `know_only` lines a row, max 22 each, for confirmed regulator and board-oversight records. Internal only |
| `buying_centres` | 3–7 centres present at this account | |
| `contacts` | Validated people only, at least 5. Priority 1 = contact this week (5–8 people). 2 = only after a first reply, or in week two. 3 = know the name, do not contact cold | `hook` max 20 words. `opener` max 25. `care_about` max 3. `career` max 4 lines |

### Part b (S1b)
| Section | What goes in | Limits |
|---|---|---|
| `channels` | One row per roster channel, 4–12. Scores, the ten `questions`, `ai_inventory` (always present, `[]` when none was found), `top_complaints`, `languages`. Write the channel count one way everywhere: "N service channels, plus the <excluded row's name>" | `name` max 30 characters. `headline_gap` and `strengths` max 14 words. `questions` exactly 10, in order. `answer` max 40 words. `top_complaints` max 3 |
| `incumbents` | The scorecard: one row per stack layer and business unit | Max 12 rows. `vs_sprinklr` exactly 7. `pitch_when` max 14 words. `ask_line` max 22. `ask_when`, only for a conditional ask, max 14. `so_what` max 18. `review_signal.complaints` max 3 |
| `journey` | `scenarios`, exactly 7 `stages` with break points and bright spots, and `paths`: one paper path per scenario, so four | `what_breaks` max 16 words. Max 5 steps per path. Code fails a sixth |
| `voice_of_customer` | `themes`, `ratings`, `signals`, `strengths`, `not_searched` | `themes` max 8. `paraphrase` max 25 words, never a verbatim quote. Internal only |
| `maturity` | `experience_headline`, `ai_headline`, 2–4 genuine `strengths`, one `confidence_note` | Each strength is `{text, evidence}`, never a bare sentence. It prints "Say" only when every cited record is SAFE |
| `gap_map` | 4–8 gaps → Sprinklr capability → outcome → `proof`. Priority 1 = lead with this | `proof` follows rule 4 |
| `mystery_shop` | 5–8 live tests the SDR runs as an ordinary member of the public. Each says who can run it | Ids `LT-1` to `LT-8`. `who_can_run` on every test. Follow `framework/08-live-test-rules.md` |

### Part c (S1c)
| Section | What goes in | Limits |
|---|---|---|
| `entry_points` | Exactly 3. Pain + buying centre + why now + capability ids + one `proof`. Add `board_row` when it supports a board row | `title` max 8 words |
| `upcoming_dates` | Dated events still ahead: `date`, `event`, `use` | `use` is one line on what the SDR does |
| `business_case` | `agent_cost_country`, `agents_fte`, 4–7 `kpis` (today → target), optional `kpis_caption`, `assumptions`, `upside_not_counted`, `narrative` | Never put a value number in text. The engine computes them |
| `outreach` | `positioning`, and 2–4 `sequences` by persona. 4–5 steps each over about 10 working days. `for_contacts` names who each sequence is sent to | `positioning` max 45 words. Email max 90 words, 4 short paragraphs. LinkedIn max 45. Call opener max 70 |
| `discovery_questions` | 6–10 open questions that test our hypotheses | |
| `objections` | 4–6 likely objections, each with a two-sentence response | Include "we build AI in-house" if true. The SDR says the response aloud: no contact's name, no tool name, no timing word, no number |
| `do_not_say` | Claims that would embarrass us. 3 to 12 lines | Lines about the account first, then lines about Sprinklr. At most six of each: a box prints six. See S1c's brief |
| `prospect_view` | The outside-in infographic content | See the rules below |
| `open_questions` | Points only a person can settle before sending | Max 12. One short sentence each, starting with a verb |
| `glossary` | Account-specific words a new SDR will not know: `term`, `meaning` | Max 8. `meaning` max 8 words |
| `meta.validation` | `gates` G1 to G4 with `by`, `status` and a one-line `note`. `limits`: what this run could not do | `by` in plain words, e.g. "Fact-check agents". Never an agent code. `limits` 2–4 plain sentences. Code fills the counts |
| `meta.models`, `meta.connectors`, `meta.reverify_by` | The models used, the connectors reached, the re-check date | See S1c's brief |

## Scoring rules
- Score every sized channel on the 5 experience and 5 AI dimensions, using the rubric in `framework/03-maturity-models.md`. Half points allowed.
- **Only disclosed or observed facts score.** A cell with no such fact is `score: null`, `basis: "not_visible"`.
- A customer report or an inference never creates a score. It goes in the cell's `note`, in `top_complaints`, or in a question to ask.
- `basis: "observed"` needs evidence with `via: page` or a live test. A fact seen only in a search summary is `disclosed`.
- When torn, take the lower score. Never score without an evidence id.
- Be fair. If the account is strong somewhere, score it high and say so. A credible pack names strengths.

## Outreach writing rules
- Lead with what a customer sees, not with Sprinklr.
- One idea per message. One clear, small ask.
- **Never open with congratulations or praise.** No "I hope this finds you well". No hype words: revolutionary, game-changing, leverage, synergy, cutting-edge, seamless.
- Mention the outside-in view as the reason to talk: "we built a short outside-in view of your service journey from public sources". Never write "we tested", "we audited" or "we mystery-shopped".
- Never write a value number in a message: not in an email, a LinkedIn note or a call opener. Offer to walk through the model. The infographic may carry the low-to-base range, marked illustrative. It is the only place a prospect sees it.
- Never write a number for a rating, a review count, an index or a score: not in outreach, not in an opener, not in the prospect view. Say it in words: "customers rate the app well". Code fails the number.
- No contract or support timing word, in any form, in anything the prospect reads or hears. That covers messages, openers, the prospect view, every `ask_line` and every `objections[].response`. Code fails the pack on them.

| Never write | Forms code catches |
|---|---|
| Contract timing | "contract end", "contract ends", "end of contract", "term ends", "agreement runs out", "licence lapses" |
| Renewal | "renew", "renews", "renewal", "renewing", "renewed" |
| Support timing | "end of support", "out of support", "support ends", "end of life" |
| Expiry | "expiry", "expires", "expired", "expiring", "expiration" |
| Any other hint | "up for review", "when your deal is up". Code may miss these. They are banned too |

- Avoid "renew" and "expires" even about a customer's card or policy. Code lets that through. A reader may not. Write "replace a card" or "the policy date".
- A message uses one name only: the person it is sent to, in the greeting line. `{{first_name}}` is safest. No other contact's name anywhere, in any message, opener, `ask_line` or objection response.
- Name a tool only when its incumbent row has `say_rule: "may_name"`. On every other row, use the row's `ask_line`.
- Two people in one team never get the same body. The body is written for the first name in each team. A second colleague in the same sequence gets their own opener and the ask, nothing more. One listed in another sequence gets that sequence's messages. Start them at least 3 working days apart. List `for_contacts` in send order, with each name spelled as in `contacts`. Code reads it to know whose name a greeting may use. The kit prints one send plan from it: who starts on day 1 and who waits. `START-HERE.md` tells the SDR to start each later name in a team 3 working days after the one before.
- Do not repeat one sentence across sequences.
- Use `{{first_name}}` and `{{sdr_name}}` as merge fields.

Never claim what we did not do. Never point at what the prospect has not seen.

| Never write, in a message, an opener, a call script or the prospect view | Unless | Write instead |
|---|---|---|
| "as a customer sees it", "a customer's-eye view", "what we saw", "we saw", "we tried" | The dossier holds a live-test record (`LT-n`) for that very point | "built from public sources", "what we read" |
| "our estimate", "the finding on page two", or any figure, page or finding | The prospect has been shown it: it is on the infographic, or in an earlier message of the same sequence | Say what it is in one line, or leave it out |
| "this question comes from the two pages" | A strength, an observation or an opportunity in `prospect_view` says it | "The two pages do not cover this. That is why I ask." |
| "I can show you the assumptions" | No `business_case.assumptions` line says they are never stated to the account | Offer to walk through the method |
| A line that touches a topic on the contact's `avoid` list or in `do_not_say`, even as a hint | Never | A neutral line about what any customer needs |
| A statement about the contact's own brand or market, when it is not the one researched | A SAFE record about that brand supports it | Ask. Assume nothing. Do not call the other brand's pages theirs |
| The first colleague's body, sent again to the second | Never | The second colleague's own opener, and the ask |

## Prospect view rules (this is what the customer sees)
- Framing: respectful, outside-in, "a first view to test with you".
- 2–3 strengths first. Real ones, with evidence.
- 3–5 observations. Each is tied to a journey stage, 1 to 7, and to SAFE or pending evidence only. One observation per stage: code fails two in one stage. Merge them, or move one to another stage it touches.
- 3 opportunities phrased as "what good looks like".
- No people. No vendor or product names. No decision window. No rating, review count, index or value written as a number.
- `show_experience_score` and `show_ai_score` are `false` unless S1c's brief lets you switch one on. `framing` mentions scores only when one of them is `true`.
- Nothing from `board_agenda`, `voice_of_customer` or the incumbent scorecard is copied here. They are internal.
- No words like fail, broken, poor, bad, worst. Say "conversations", not "interactions".
- Sentences max 20 words.

| Also on the infographic | Rule |
|---|---|
| The measures table | The first four `business_case.kpis` print on page two as "The measures that move": `kpi`, `target` and `lever`. They are prospect text. See S1c's brief |
| Their present state | Never state it when it is not public. Say that we do not know where they are today, in `business_case.kpis_caption`. Never as a KPI row |
| Beside their platform | Never claim a capability works beside their platform while a `do_not_say` line bars that claim. Call it a point to test together |
| Who built it | Say "your service platform". Never say who built it, unless a SAFE record says so |

## Then pass the code gates (S1c does this, after a.json and b.json exist)
| # | Step |
|---|---|
| 1 | `python3 engine/merge_parts.py <work folder>` builds `dossier.json`. Fix any unknown evidence id in the part that used it. On a part that is not valid JSON, or a section of the wrong shape, the merge stops with one plain line and writes no dossier. The line names the file and the field. Fix that part and merge again |
| 2 | `python3 engine/validate.py <work folder>/dossier.json`. Fix every FAIL in the part file that owns the section. Merge again. Re-run |
| 3 | One kind of FAIL you leave alone: a pending or disputed record cited in `prospect_view`, `contacts` or `outreach`. V6 checks those next |
| 4 | Read the warnings and fix the cheap ones. Never weaken a fact to pass: remove the claim instead |

V6 then re-checks the pending records, runs the digest, merges and validates again. It only removes. It does not repair other failures, so leave none.

## Return
Your part's path, the sections you wrote, what you left out and why, and open questions for the SDR.
