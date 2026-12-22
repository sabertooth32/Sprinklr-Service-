# 05 · Validation gates — nothing reaches a prospect unchecked

Eight gates. Five by agents, two by code, one by the SDR. The build adds a layout check.

| Gate | Who | Checks | Fails when | On fail |
|---|---|---|---|---|
| **G1 Facts** | Fact-check agents V1 and V2. Then the catch-up checker V6 | Tries to open each key source page. If it will not open, looks for a second source on another site. Checks numbers and dates blind. Records how each fact was checked | Source missing, misread, or out of date | Correct, downgrade, or drop |
| **G2 People** | People-check agent V3 | Is each contact still in that role today? Name, title, market. Gives a verdict on every finding about a person | Moved, left, or cannot confirm | Remove from the outreach list. Code blocks the findings about that person |
| **G3 ICP** | ICP judge agent V4. It runs first, alone | Scores the scorecard from evidence only. Applies hard stops | Tier C or a hard stop | Stop. No content |
| **G4 Red team** | Red-team agent V5 | Reads as the prospect's lawyer and as their Head of Service. Hunts overclaims, insults, guesses shown as facts, timing leaks. Reads every say rule on the incumbent scorecard | Any claim the prospect could prove wrong | Rewrite, mark internal-only, or drop |
| **G5 Dossier** | `engine/validate.py` | The dossier's structure, labels, links and maths. See the table below | Any FAIL | The writer fixes the part and re-runs |
| **G6 Content rules** | `engine/validate.py` | What the prospect and the contacts will read. See the table below | Any FAIL | Fix the dossier and rebuild |
| **G7 Content QA** | QA agents Q1, Q2, Q3. The editor F1 applies their fixes | Completeness against the checklist. A 15-fact trace to evidence. Plain English. A prospect-lens read of the final PDF | Missing section, untraceable fact, long sentence, risky wording | Fix and re-render |
| **G8 Human** | The SDR, 5 minutes | Five checks below, plus every open box the play page points to | Any "no" | Do not send |

## What "confirmed" means now

A verdict says whether a fact held. It does not say how hard we looked. Every fact carries both.

| Verdict | Meaning | Prospect content? |
|---|---|---|
| `confirmed` | A validator found a source that says it, with the right date | Only when it was checked on the page, by two sources, or in a live test |
| `corrected` | Wrong in a detail, fixed | The same rule, with the corrected text |
| `unverified` | A validator looked, twice, and could not confirm it | Internal only |
| `stale` | True once, too old | Internal only |
| `not_checked` | No validator looked at it | Internal only |
| `refuted` | Wrong | Deleted |

| How it was checked | Meaning | Prospect content? |
|---|---|---|
| `page` | A validator opened the source page. The researcher's own page read (`via: page`) does not count | Yes |
| `two_sources` | A second source on a different website agrees | Yes |
| `live_test` | The SDR saw it as an ordinary member of the public | Yes |
| `summary` | Only a search summary was seen again | No. Internal only |
| `not_checked` | Nobody looked | No. Internal only |

So "confirmed" on its own does **not** mean "safe to send". A fact confirmed only by a search summary stays inside. The validation page of the brief counts the evidence the brief uses, by how it was checked.

The digest (`engine/digest.py`) also holds these records back:

| Case | What the digest does |
|---|---|
| A finding about a person the people check removed | It leaves the digest |
| A finding that names that person, but is not about them | It stays, internal only, with a `removed_person` note |
| One validator refuted a finding and a stronger check confirmed it | The record is disputed. Internal until V6 settles it |
| Only the researcher opened the page | Not `page`. When all else holds, the record waits as pending until a validator or V6 opens it. So more records are pending before V6 |
| A red-team severity that is not `block`, `fix` or `note`, or no severity | Counts as `block`. The digest prints it |
| A finding in an agent file with an `LT-` id | Skipped, by name. Live tests come from the SDR only |

## What the code gates check

A FAIL stops the pack. A WARN prints and the pack goes on.

A dossier that cannot be read gives one line and exit code 1: `FAIL  cannot read <path>: ...`. Nothing was checked.

### G5 Dossier

| Check | Result |
|---|---|
| The dossier matches the schema. Every evidence id points to a record | FAIL |
| A paper path has at most 5 steps. `do_not_say` has 3 to 12 lines | FAIL |
| Every fact shows where it came from: a full page address, or, for an inferred fact, its method. A connector record with no public page counts as inferred | FAIL |
| Only the SDR's own records (id `LT-n`) say `live_test` or `sdr_live_test` | FAIL |
| A record marked prospect-safe was checked on the page, by two sources or in a live test. It is not inferred, not low confidence, dated to the month, and fresh | FAIL |
| `first_hand` evidence was seen on a page or in a live test | FAIL |
| Evidence records are frozen after the fact-check: no record's claim, quote, source, date, verdict or how-checked label differs from the digest. No record is marked safer than the digest marks it. Only V6 changes one, through a verdict row and a new digest run | FAIL |
| No source date is after the run date. A year-only date is never prospect-safe | FAIL |
| The run date is not after today. `retrieved_on` is a real date, not after today. `check_date` is not after the run date | FAIL |
| Every score has evidence. Every journey stage number is 1 to 7 | FAIL |
| The prospect view holds at most one observation per journey stage | FAIL |
| ICP: nine lines, maximum points add to 100, points add to the total, the tier matches the total (A 75 to 100, B 55 to 74, C under 55), all five hard stops are listed, one row each, none is triggered | FAIL |
| A contact marked `current` cites a confirmed record about that person, inside the 6-month people window. Otherwise the contact is `likely_current` | FAIL |
| Gates G1 to G4 are all present, each `pass` or `pass_with_notes`. No other recorded gate says `fail` | FAIL |
| Incumbent scorecard, names: `confirmed` needs grade A. `may_name` needs grade A or B. A row that names a tool cites evidence. The name appears in a cited claim or quote. Evidence about the tool alone (a review, a vendor notice) never proves use | FAIL |
| Incumbent scorecard, grade A: the row cites one dated, confirmed, fresh source | FAIL when the row is `confirmed` or `may_name`. WARN otherwise |
| Incumbent scorecard, dates: `since.date` and `last_seen` are not after the run date | FAIL |
| Incumbent scorecard, a dated decision window: it has `from` and `to`, in order. The row is grade A or B and names a tool. It cites a source | FAIL |
| The same, its source: the cited record names the tool. For `stated_term` it states the term or an end date of the deal. For `vendor_end_of_support` it states an end of support, with a year | FAIL |
| The same, no guessed term: not "assumed", "typical", "usual", "standard term", "industry norm", "most contracts" or "likely 3 years", in the arithmetic or the source | FAIL |
| Incumbent scorecard, basis `unknown`: no dates | FAIL |
| Incumbent scorecard, in-house: only `vendor: "In-house"` takes a row's names out of the name checks. Status `in-house` with a named vendor | WARN. The name is checked like any vendor's |
| Incumbent scorecard, versus Sprinklr: a verdict needs a source. The source is a capability id from the facts file, an evidence id, or the text `analyst: <name, date>`. Proof points have no ids, so they cannot be a source | FAIL |
| `meta.reverify_by` is after the run date and no later than the rule allows: the earlier of run date plus 30 days and the first upcoming date | FAIL |
| Page-fit limits: positioning 45 words, a channel name 30 characters, a snapshot label 32 and its value 20, a contact hook 24 words and an opener 30 | FAIL |
| The value model computes. Overrides are numbers, rates sit between 0 and 0.5, no lever is negative | FAIL |
| `business_case.agents_fte` against the agent count the contact volume implies | WARN above 3 times. FAIL above 10 times |
| A new section is missing: board agenda, voice of customer, scorecard fields, channel questions | WARN |
| No channel lists any AI in its `ai_inventory` | WARN |
| A channel scores self-service AI above 2 but lists no customer-facing AI | WARN |
| An AI named on a scorecard row for an assistant or bot, or in quotes in a channel name, sits in no `ai_inventory` | WARN |
| A board row says `say` but the source was read only as a summary | WARN. Treat it as `ask` |
| Depth: the three largest channels average under 5 answered questions | WARN, and the cover says "Early read" |

Code reads AI names in those two places only. It cannot tell that an AI named in a sentence is missing from every inventory. That check is rule 2 in `swarm/briefs/S1-synthesise.md`, and the QA agent Q1 reads for it.

### G6 Content rules

| Check | Result |
|---|---|
| Every statement in the prospect view cites evidence, and all of it is prospect-safe | FAIL |
| No whole name, no word of a contact's name of 3 letters or more, and no surname of 2 letters or more, in the prospect view, the outreach or the KPI rows | FAIL |
| The one exception: a message may use the name of the person it is sent to, in the greeting line only. `sequences[].for_contacts` says who that is | Pass |
| An opener may name its own contact. It names no other contact | FAIL |
| A name word that is also an everyday word, a place or part of the account's name | WARN. Check it is not the person |
| No incumbent vendor, product or candidate name in the prospect view or the KPI rows. Outreach and openers may name a tool only when its scorecard row says `may_name` | FAIL |
| No contract or support timing word, in any form, in the prospect view, the KPI rows, a message or an opener: contract end, end of contract, term ends, renew, renewal, end of support, out of support, end of life, expiry, expires | FAIL |
| The same words about a customer's own card, policy or plan ("card renewal takes two calls"), or about opening hours | Pass. Reword it anyway |
| No rating, review count, index score or value number in the prospect view, the KPI rows, a message or an opener. No money figure in a message or an opener. A percentage is not a rating | FAIL |
| The same name, timing and score checks also run on the source line the infographic prints for each cited record | FAIL |
| What the SDR says aloud, `incumbents[].ask_line` and `objections[].response`: no contact's name, no timing word, no vendor name. An ask line may name its own row's tool when that row says `may_name` | FAIL |
| Numbers in an ask line or an objection response | Not checked by code. The writers keep them out |
| No "we tested", "we audited" or "we mystery-shopped" in an opener or a message | FAIL |
| No words that say we saw the service ourselves, in the prospect view, a message or an opener, unless the dossier holds a live-test record: "as a customer sees it", "what we saw", "we tried" | FAIL |
| Prospect and outreach sentences: over 30 words | FAIL. Over 20 words is a WARN |
| Outreach length: email 120 words, LinkedIn 60, call 90, event 90. An email has a subject | FAIL |
| Live tests: no mention of Sprinklr, no claimed personal case | FAIL |

### The layout check (at build time)

| Check | On a failure the build prints |
|---|---|
| No page is too full | `content overflows by <n>px` |
| No card or box is too small for its text | `a box is too small for its text` |
| No clamped line is clipped | `text is cut off, shorten it` |
| Nothing runs off the right edge | `element runs off the right edge` |
| No part of a page runs under the part below it | `this part holds <n>px more than fits and runs under "..."` |

| What the build does | Detail |
|---|---|
| Deletes the last build first | A failed build can never leave an old PDF behind |
| Refuses a dossier that fails the code gates | "Build refused". Nothing is built. Exit code 1 |
| Refuses a path it cannot read: missing, a folder | `Build refused: cannot read <path>: <reason>. Nothing was built.` Exit code 1. No `out/` folder is made |
| Holds back every PDF when one document fails | It prints `LAYOUT FAIL <document>`, then `layout failed` or `held back` per document, each with "(no PDF written)". Exit code 2 |
| Writes `out/build_report.json` every time | `dossier_sha256` (the dossier's fingerprint), `validation_passed`, `layout_passed` (`null` until the layout check has run), `built_at`, `outputs`. Delivery refuses a report that does not match the dossier |

The fix for a layout failure is always in the dossier text: shorten it. Never the template.

Run `python3 tests/test_gates.py` after any engine change. Each gate test breaks the sample dossier in one way. Validation must fail every time. The command also runs `tests/test_digest.py` and `tests/test_pages.py`. So it needs Node and Playwright, and takes about a minute.

## G8 — the SDR's five checks before sending

| # | Check | Time |
|---|---|---|
| 1 | Open the contact's LinkedIn. Same role today? | 1 min |
| 2 | Do one live test anyone can run, as an ordinary customer (never as Sprinklr). Does the break point still happen? | 2 min |
| 3 | Open the source of each fact you use. Still true? Any news in the last 7 days? | 2 min |
| 4 | Check CRM. Open opportunity or existing owner? | 30 s |
| 5 | Read the message aloud. Would you send it to a friend who works there? | 30 s |

Check 3 matters most for facts the validation page lists as "summary only" or "not checked". Nobody opened those pages. You are the first.

Check 4 is yours alone. No agent can see the CRM, so that hard stop prints "not checked" until you look.

## What the QA agents read for (G7)

No code can check these. Q1 and Q3 read for them. The editor F1 fixes the sentence, never the record.

| Check | Detail |
|---|---|
| Inside the quote | No tense the quote does not carry. No dropped qualifier. Quotation marks only around a checked record's own words |
| One topic, one rule | A topic barred in one place is not asked about in another. The stricter rule wins |
| No first-hand words without a live test | "As a customer sees it" and "what we saw" need a live-test record |
| Nothing the prospect has not seen | No estimate, page or finding is mentioned unless it was shown |
| Colleagues | A second colleague in the same sequence gets their own opener and the ask only. One in another sequence gets that sequence's messages. Each waits 3 working days |
| Honest scope | The channel total says what it leaves out. A brand the limits call not researched carries no index, full ICP mark or priority-1 contact without a caveat |
| Live tests | Each test says who can run it. The play counts only tests anyone can run |
| Hard stops | Each row says whether the check was run: `clear`, `triggered` or `not_checked`. A check nobody ran, such as the CRM check, is never shown as clear |
| Template faults | The editor never declines a finding only because the cause is in the template. It fixes what the dossier can carry and reports the cause to the engine owner |

## Completeness checklist (G7)

**SDR brief must have:** account snapshot and ICP score · why now · buying centres · contacts with hooks · channels and volume · journey map with break points · experience and AI maturity · gap-to-capability map · business case · step-by-step play · outreach copy · live-test script · discovery questions · objections · evidence log with a "how checked" column · validation page.

**SDR brief must also have, when the dossier holds the section:**

| Page | Needs | Must show |
|---|---|---|
| Board agenda map | `board_agenda` | Problem, metric, service link, link strength, say / ask / know only. The stamp "Internal. Links are our inference." |
| Incumbent scorecard | `incumbents` | Layer and unit, tool and grade, since and last seen, seven marks against Sprinklr, the estimated decision window or "Unknown. Ask.", the play. The stamp "Internal. Never show to a prospect." |
| Channel cards | `channels[].questions` | The ten questions with basis, the AI inventory, top complaints, the score notes |
| What customers say | `voice_of_customer` | Ratings with counts and dates, themes, signals, strengths, what was not searched |
| Paper paths | `journey.paths` | The steps per scenario, at most five, and where the path leaves public view. "No path traced in this run" for a scenario with none |

**The validation page must show:** evidence counts by how checked (page, two sources, summary only, not checked, live test) · every gate, with who ran it in plain words · G7, or "G7 not run" when no G7 row is recorded · the model used per agent · the connectors reached · "Re-verify by" with a date.

**The outreach kit must have:** the positioning · first lines by contact, with a "When" column and a row for every contact a sequence names · the send rules · each sequence with its messages.

**Prospect infographic must have:** outside-in framing (it mentions scores only when a score switch is on) · journey with break points · a maturity scale, with its number, only for an index whose score switch is on and whose coverage allows. With no score shown, no scale prints and the stage cards take the room · three opportunities · the value range (low to base, marked illustrative) when `show_value_band` is on · sources · one clear call to action.

**Prospect infographic must not have:** contact names · vendor or product names · any decision window or contract timing · ratings or review scores · internal scores · anything inferred · anything checked only by summary.
