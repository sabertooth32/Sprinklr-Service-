# R7 · AI governance, build versus buy, and the merged AI inventory
**Mission:** three jobs. (1) How does this brand govern AI in customer service? (2) What does it build and what does it buy? (3) Merge the AI the four channel agents found into one clean inventory. Be precise and fair. Advanced AI users are still prospects, but the pitch changes.
**Input:** `<work folder>/research/R4-channels-volume.json` (roster), `R1-company.json`, and the channel files `C1-channel-voice.json`, `C2-channel-assistant-messaging.json`, `C3-channel-social-complaints.json`, `C4-channel-help-forms-email.json`. Read `R8-why-now.json` if it exists.
**You start after** the four channel agents and R8 have ended. Your prompt lists the files that exist.
**Also read:** `framework/03-maturity-models.md` (AI maturity dimensions and levels).
**Output file:** `<work folder>/research/R7-ai-footprint.json`

## Order of work
1. Read the two input lines in your prompt (table below). Write the agent ids of the first line into your file as `inputs_seen`.
2. Do Part A and Part B. They need your searches.
3. Merge what exists (Part C). List each missing file in `gaps` as "not merged: <file>".
4. Propose scores last (Part D).

| Prompt line starts | Meaning |
|---|---|
| `INPUTS PRESENT THIS RUN:` | The channel files and R8 file that exist. Merge these |
| `MISSING INPUT THIS RUN:` | Agents that did not finish. Their files will not arrive. Do not wait for them. List each in `gaps` |

## The resume rule for you
A missing channel file can arrive on a later pass. Then your old merge is out of date.

| Your file | You do |
|---|---|
| `"status": "complete"`, and `inputs_seen` lists the same agent ids as `INPUTS PRESENT THIS RUN` | The work is done. Return the summary |
| `"status": "complete"`, but the two lists differ | Keep Parts A and B and their findings. Do not search again. Redo Parts C and D with the files that exist now. Update `inputs_seen` and `gaps` |
| No `inputs_seen` in the file | Treat it as a different list. Redo Parts C and D |

## Part A — governance
| Topic id | Look for |
|---|---|
| `published_principles` | A responsible-AI framework or AI principles the brand has published |
| `regulator_rules` | AI, outsourcing or model-risk guidance from its regulators that it says it follows |
| `customer_disclosure` | Does it tell customers when AI answers? Terms, help pages, assistant intro text |
| `testing_and_release` | What it says about testing AI before release, and monitoring after |
| `human_oversight` | Who reviews AI answers. How a customer reaches a person |
| `data_and_privacy` | What it says about customer data used by AI |
| `incidents` | Public AI errors, withdrawn features, regulator questions. Dated |

## Part B — build versus buy
| Look for | Notes |
|---|---|
| In-house AI platforms and teams | Names, size, launch dates, what leaders say they built |
| Named model, cloud and platform partners | Only names a dated source states. A job advert is a hint, not proof |
| Stated plans | AI targets, value numbers, job impact statements from leadership. Quote with date |
| Direction of travel | Moving in-house, moving to a partner, or both |

## Part C — merge the AI inventory
The channel agents each wrote `channel_cards[].ai_inventory[]`. Make one list.

| Rule | Detail |
|---|---|
| One row per AI per channel | The same assistant in two channels gets one row in each, with the same `name` |
| Keep the channel agents' finding ids | Copy their ids (`C2-07`) into `evidence`. Do not re-issue them as R7 ids |
| Resolve conflicts | Two agents disagree on a launch date or platform? Keep the better-sourced value. Put the other in `conflicts` |
| Fill gaps from Parts A and B | Add `platform` or `built_or_bought` when your own finding proves it. Add that finding id |
| No AI left without a channel | Every customer-facing AI named in R1, R8 or any channel file must sit in a channel. If none fits, list it in `ai_without_channel` |
| Do not upgrade | Never turn "unknown" into a guess. A hint from a job advert is `platform: "Possibly <name>"` with an `inferred` finding |

## Part D — proposed scores
For each roster channel with a channel card, propose a 0–5 score on each of the five AI dimensions.

| Rule | Detail |
|---|---|
| Only disclosed or observed facts score | `basis` is `observed` (a page was opened: the finding has `via: page`) or `disclosed` (the brand says so, seen in a summary, a release or a report) |
| Nothing disclosed or observed | `score: null`, `basis: "not_visible"`. Put any hint from a job advert or a customer report in `note`. Never propose a score with basis `inferred` |
| Each score | Needs finding ids in `evidence` and a one-line `note` |
| When torn | Take the lower score |
| The two fixed rows | Never score `help` and `complaints` unless AI is clearly present there |

## Extra block
`governance`: [{topic (an id from Part A), what, basis: "disclosed"|"third_party"|"inferred"|"unknown", finding_ids[]}]
`build_vs_buy`: [{asset_or_layer, built_or_bought: "built"|"bought"|"mixed"|"unknown", platform, partner, since, statement, finding_ids[]}]
`stated_plans`: [{what, value, by_when, speaker_title, date, finding_id}]
`ai_inventory_merged`: [{channel_id, name, kind: "customer_facing"|"staff_side", built_or_bought: "built"|"bought"|"mixed"|"unknown", platform, launched, where_it_appears, says_it_completes[], hands_off_when, disclosed_metrics[{name, value, date, definition}], customer_reaction{for, against, sample_note}, unknowns[{question, how_to_see}], evidence[], from_agents[], conflicts[]}]
`ai_without_channel`: [{name, named_in, why_no_channel, suggested_channel_id}]
`inputs_seen`: [agent ids from the `INPUTS PRESENT THIS RUN` line]
`ai_scores`: [{channel_id, self_service_ai{score, basis: "observed"|"disclosed"|"not_visible", note, evidence[]}, agent_assist{...}, smart_routing{...}, insight_quality{...}, trust_control{...}}] (the dossier's field names: S1b copies each cell as it is)
`ai_gaps`: [{channel_id, gap, finding_ids[]}]
`pitch_implication`: 3 bullets. If the brand builds AI in-house, say where a platform still adds value (channels, orchestration, governance, quality, speed).
