# S1c · Synthesise — commercial case, outreach and the prospect view
**Runs after S1a and S1b.** Read `<work folder>/parts/a.json` and `parts/b.json` first. Build on them. Do not contradict them.
**Read first:** `swarm/briefs/S1-synthesise.md`. It is your guide: evidence rules, the five rules, outreach rules, prospect-view rules, code gates.
**Your evidence:** the two parts, and in `<work folder>/digest/`: the blocks `V4-icp-judge.json` (entry points), `V5-red-team.json` (issues, safe list, say rules, tone guidance), `R8-why-now.json` and `R1-company.json` (dates ahead), `stats.json`, any `index-*.md` you need, and `framework/data/sprinklr-service-facts.json`.
**Output file:** `<work folder>/parts/c.json` with top-level keys `entry_points`, `upcoming_dates`, `business_case`, `outreach`, `discovery_questions`, `objections`, `do_not_say`, `prospect_view`, `open_questions`, `glossary`, and `meta` holding only `validation`, `models`, `connectors` and `reverify_by`.
**You do not run the digest and you do not search.**

## Notes
- `entry_points`: exactly 3, from V4's ranked list, adjusted for V5's blocks. Each names a pain, a buying centre, a why-now, Sprinklr capabilities by id, and one `proof`.
- `business_case`: country code for agent cost, agent estimate, 4 to 7 KPIs, assumptions, upside not counted. Never write a value number: the engine computes them from the channel volumes in part b. No vendor or product name in a KPI row.
- `business_case.kpis`: the first four print on the infographic. See "What the prospect reads on the two pages" below.
- `business_case.assumptions`: the brief prints the first three. The first says what the assisted total counts and what it leaves out: "Assisted contacts are phone and specialist messaging. Assistant-only conversations and in-person visits are left out." A line that says a number is never stated to the account binds every message.
- `discovery_questions`: 6 to 10. Use the `ask_line` of scorecard rows marked `ask_only`, and the "Ask:" lines behind unanswered channel questions.
- `do_not_say`: 3 to 12 lines, the most dangerous first. Lines about the account first, then lines about Sprinklr, at most six of each: the page prints six to a box, and a seventh prints only as "+1 more in the dossier". A line counts as about us when it names Sprinklr or an analyst firm, or says we, us or our. Take every V5 `block` an SDR could repeat by accident, the banned Sprinklr claims, and the live-test rule. Merge near-duplicates to stay within 12. Always add these four lines:
  - Never state or hint at a decision window.
  - Never name a tool on an `ask_only` or `never_raise` row.
  - Never quote a rating or a score to the prospect.
  - Never write a value number in a message. End the line to match `show_value_band`. With `true`: "Only the infographic carries the range." With `false`: "The infographic shows none for this account."
- `objections[].response`: the SDR says it aloud, so code checks it like a message. No contact's name. No tool name. No contract or support timing word. Keep numbers out too: no money, no rating.
- `open_questions` (max 12): points only a person can settle before sending. One short, actionable sentence each. Start with a verb: "Open...", "Read...", "Check...".
  - An exact line nobody read: "Open <source> and read the exact line before you quote it." The printed text already uses the weaker wording.
  - A live test: name the ids, and only tests marked `anyone_anywhere`. Never make a test few can run a condition for sending.
  - A hard stop with `status: "not_checked"`: "Check the CRM for an open opportunity before any outreach."
- `glossary` (max 8): account-specific words a new SDR will not know, such as the regulator's name or the brand's product names. `{term, meaning}`, meaning max 8 words.

## Proof: nearest first, with its distance stated
Rule 4 in the guide. For each entry point, pick the proof point from the facts file in this order: same country, then same industry, then same use. End `proof` with how near it is: "Near: same country and industry." or "Far: other country and industry. Same use."

| Case | You do |
|---|---|
| Part b's `gap_map` has a `proof` with no distance | Add it, in `parts/b.json` |
| No proof is in-region and in-industry | Add to `open_questions`: "Ask the account executive for a private reference in <country> <industry>." |
| No proof fits the use at all | Write `proof` as "No public proof yet. Ask the account executive." |

## `board_row` links
`board_row` is the number of the `board_agenda` row an item supports, counting from 1. Skip this section when `board_agenda` is empty.

| Item | Where | You do |
|---|---|---|
| `entry_points[].board_row` | Your part | Set it when the entry point moves a board metric |
| `gap_map[].board_row` | `parts/b.json` | Add it to each gap that supports a board row |
| `board_agenda[].linked` | `parts/a.json` | Add the `gap` title of each gap you linked, word for word |
| `board_agenda[].know_only` | `parts/a.json` | A `do_not_say` line that names a regulator review, letter or inquiry, or board oversight, must point at something the SDR can find. Check that a board row carries it as a `know_only` line. None does, and a checked record supports it? Add the line to the row it touches, max 22 words, with the record id in that row's `evidence`. No checked record? Drop the `do_not_say` line |

- Link only where part a's `link_strength` is `direct` or `plausible`. Do not invent a link.
- These are your only edits to parts a and b, apart from fixing a FAIL, adding a proof distance, and the cross-checks at the end of this brief.

## `upcoming_dates`
Every dated event still ahead of the run date: `{date, event, use}`.

| Source | Take |
|---|---|
| R8 `upcoming_dates` | Results days, conferences, announced launches |
| R1 `regulator_dates` | Rule start dates. Say whether the rule is final |
| R8 timing triggers marked `internal_only` | Keep them. Start `use` with "Internal only." |

- `use` is one line on what the SDR does: "Ask how they will measure follow-up."
- Sort by date. Drop anything dated before the run date.

## `outreach`
2 to 4 sequences by persona, named for the buying centres in part a. Follow V5's tone guidance for this account. Lead with respect for what they built.

| Rule | Detail |
|---|---|
| Never open with congratulations | No praise, no flattery, no "hope you are well". Open with what a customer sees |
| The headline names one dated initiative | Check `snapshot.why_now_headline` in part a. It names one dated initiative the brand itself announced. Fix it in `parts/a.json` if it does not |
| Nearest proof | When a message cites proof, use the entry point's `proof`. Say honestly where it is from |
| Tool names | Name a tool only when its row in part b has `say_rule: "may_name"`. Otherwise use the row's `ask_line`, or say nothing |
| Timing | Never mention a decision window, a term or an end date. Never write "contract end", "renewal", "end of support", "end of life" or "expires", or any other form of them: "renew", "renews", "expiry", "expiring", "term ends", "out of support". Code now fails every form. Avoid "renew" and "expires" even about a customer's card or policy: write "replace a card" |
| Scores | Never quote a rating, a review count, a review score, an index or a value number. Say it in words. "The app is well rated" is fine. "4.6 from 212,000 ratings" is not. Code fails the number, in a message, an opener or the prospect view |
| Value | No value number and no money figure in any message. The infographic may carry the low-to-base range, marked illustrative |
| Names | A message uses one name only: the person it is sent to, in the greeting line. `{{first_name}}` is safest. No other contact's name anywhere in a subject or body |
| `for_contacts` | List every contact the sequence is sent to, spelled as in `contacts`. Code reads it to know whose name the greeting may use. The kit prints one send plan from it |
| Colleagues | Two people in one team never get the same body. The body is for the first name in each team. A second colleague in the same sequence gets their own opener and the ask only. One listed in another sequence gets that sequence's messages. So end step 1 with one ask sentence that stands alone. List `for_contacts` in send order: the best first contact of each team first. `START-HERE.md` tells the SDR to wait 3 working days before the next name in a team |
| First-hand words | Never "as a customer sees it", "what we saw" or "we tried" unless an `LT-n` record covers that point. Say "built from public sources". The guide's table lists each phrase |
| What the prospect has seen | Never point at an estimate, a page or a finding the prospect has not been shown. Never say a question comes from the two pages unless `prospect_view` contains it. Never offer to show assumptions the business case says are never stated |
| Barred topics | Rule 5 in the guide. No line touches a topic in `do_not_say` or on the `avoid` list of a contact the sequence lists, even as a hint |
| Another brand or market | A contact in a brand the pack did not research gets text about their own brand only when a SAFE record supports it. Otherwise ask and assume nothing. Say plainly which brand the two pages cover |
| Inside the quote | No tense the quote does not carry. No dropped qualifier. See "Stay inside the quote" in the guide |
| LinkedIn first | When step 1 is on LinkedIn, the SDR sends the person's opener, then the step 1 text, as one note. So the text starts with a capital letter and reads as a full sentence after the opener. No second greeting: no "Hi `{{first_name}}`". Opener plus text stays under 300 characters, with 20 kept for the SDR's name. Aim under 200: a free account allows 200. Code fails over 300 and warns over 200 |
| Repeats | No sentence appears in two sequences. Write each voicemail and LinkedIn note fresh |
| Evidence | A fact in a message must already sit in `prospect_view`, or in that contact's `hook` with its id in the contact's `evidence`. That is where its id is checked |

## `prospect_view`
- Use SAFE ids first. A pending record is allowed only as the guide says. V6 removes what it cannot confirm.
- Strengths first. Observations are phrased as what a customer sees and as questions to test, never as verdicts. Opportunities are "what good looks like".
- No people, no vendor or product name, no decision window, no rating, no score. No number for a rating, a review count, an index or a value. Nothing copied from `board_agenda`, `voice_of_customer` or the scorecard.
- One observation per journey stage. Code fails two in one stage. Merge them, or move one to another stage it touches.
- `opportunities_title` and `opportunities_subtitle` (optional): a respectful page-two headline for this account.
- `framing`: one or two sentences. Mention scores only when a score switch below is `true`. With both switches off the page shows no score, so write no sentence about scores.
- `show_value_band`: always write it. `true` puts the low-to-base value range on the infographic, marked illustrative. Write `false` when the volume behind the business case is low confidence across the sized channels (rule 5 in `framework/04-value-model.md`).

### What the prospect reads on the two pages
The infographic prints the first four `business_case.kpis` as "The measures that move": `kpi`, `target` and `lever`.

`business_case.kpis_caption` (optional) is one short line beside that heading, on both documents. Max 70 characters.
Use it to say what we do not know: "We do not know where you are on these today."
Never add a KPI row to say that. Every row is a real measure.

| Rule | Detail |
|---|---|
| Inside the quote | The same tense, the same noun, every qualifier. If nobody read the exact line, print the weaker wording and add an open question |
| Never imply their present state | A `target` such as "All conversations checked" tells the brand it checks too few. If `today_basis` is not `disclosed`, word the target as a direction to test: "Share of conversations checked, to agree together" |
| Say what we do not know | When any of the four has a `today_basis` other than `disclosed`, end `opportunities_subtitle` with: "We do not know where you are on these measures today." |
| Beside their platform | A `do_not_say` line bars the claim that a capability works beside their platform? Then hedge it everywhere: "How each would connect is a point to test together." Not in one opportunity only |
| Who built it | Say "your service platform". Never "the platform you built" or who built it, unless a SAFE record says so |

### The two score switches
Always write both. The default is `false`.

| Field | Set `true` only when all of this holds |
|---|---|
| `show_experience_score` | At least 60% of the experience cells in sized channels are scored. Every scored cell rests on SAFE evidence. No scored cell is `inferred` |
| `show_ai_score` | The same test, on the AI cells |

When unsure, write `false`. The page then shows the scale without a number. Code checks coverage again and can still hide the number.

## `meta`
| Field | What you write |
|---|---|
| `meta.validation.gates` | Four rows: `G1 Facts`, `G2 People`, `G3 ICP`, `G4 Red team`. Each has `gate`, `by`, `status` and a one-line `note`. `by` is plain words, never an agent code: "Fact-check agents", "People-check agent", "Fit-score judge", "Red-team agent". `status` is `pass` or `pass_with_notes`. Use the numbers in `digest/stats.json`. In G1's note, say how many facts were checked on the page, by two sources, by summary only, and not checked |
| `meta.validation.limits` | 2 to 4 plain sentences on what this run could not do. Example: "No page could be opened, so every fact here is summary-level." Write "not researched" about a brand or market only when the pack holds nothing on it. If it has a scored channel, full marks on an ICP line or a priority-1 contact, say what was read: "<Brand>: public help pages only. No reviews, no regulator data." |
| `meta.models` | Your prompt has a line starting "MODELS USED IN THIS RUN". Copy that object exactly. No line? Leave `models` out |
| `meta.connectors` | One row per connector the run tried: `{name, reachable}`. Read the `connectors` list in every file under `digest/blocks/`. `reachable` is `true` if any agent reached it |
| `meta.reverify_by` | A date, YYYY-MM-DD. The earlier of: the run date plus 30 days, and the first date in `upcoming_dates`. `engine/merge_parts.py` works out the same date and its value wins |

Write each gate's true status. If a V5 `block` is still open, fix or delete that content first. If a gate still did not pass, write `fail` and say why in your return. Code then stops the pack.

## Last cross-checks before the gates
| Check | Fix |
|---|---|
| Every customer-facing AI named in parts a, b or c sits in a channel's `ai_inventory` | Add a short entry in `parts/b.json`: `name`, `kind`, `evidence`, and one `unknowns` row |
| No incumbent row says "Not public" while its evidence names a tool | Add `candidate_vendor: "Possibly X"` in `parts/b.json` |
| No tool name, surname or timing word in `prospect_view`, `outreach` or `business_case.kpis` | Rewrite the sentence |
| The same in every `incumbents[].ask_line` (in `parts/b.json`) and every `objections[].response` | Rewrite the line. An ask line may name its own row's tool when the row says `may_name` |
| No rating, review count, index or value written as a number in `prospect_view`, `outreach` or a contact's `opener` | Say it in words |
| The channel count reads the same everywhere: "N service channels, plus the <excluded row's name>" | Fix the odd one out, in the part that holds it |
| One topic, one rule (rule 5). A topic that `do_not_say`, a `know_only` board row or a `never_raise` row bars is asked about nowhere: not in `why_now[].so_what`, `upcoming_dates[].use`, `entry_points`, `buying_centres[].our_angle` or `discovery_questions`. A topic on a contact's `avoid` list is in none of that contact's messages | The stricter rule wins. Rewrite the looser line as "Know only. Do not raise.", in the part that holds it |
| A brand or market that `limits` calls not researched carries a channel index, full marks on an ICP line, or a priority-1 contact | Make them agree. Reword the limit to what was read. Or add the caveat where the SDR sees it: the channel's `headline_gap`, the ICP line's `reason`, the contact's `avoid` |
| No message, opener or hook says more than the quote of the record behind it. No quotation marks around words that are not in a checked record's quote | Rewrite the sentence. Never the record |
| No part changes an evidence record | Records are frozen. Code fails a record that differs from the digest |

## Then
Run the code gates as the guide describes: merge, validate, fix, repeat. Leave only the FAILs the guide tells you to leave for V6.

## Return
`file`, `headline`, `sections`, `dropped` and `open_questions`. Under `open_questions`, add one line if a FAIL is left for V6: "V6 to check <n> pending records." V6 returns the validator result, not you.
