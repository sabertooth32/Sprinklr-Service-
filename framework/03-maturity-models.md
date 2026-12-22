# 03 · Maturity models — the signal sheet, Experience and AI

Each channel gets three things, in this order:

| # | What | Why |
|---|---|---|
| 1 | The signal sheet: ten questions about what a customer lives through | Depth. It is what the SDR reads and asks about |
| 2 | The AI inventory: every AI in the channel | So no assistant is missed or guessed |
| 3 | Two scores: Experience and AI | A summary. Never the starting point |

All three are **outside-in**: built from public evidence, labelled as a first view, confirmed in discovery.

## A. The signal sheet — ten questions per channel

The channel agents (C1 to C4) answer the same ten questions for every channel, in this order. The ids are fixed.

| # | `id` | Question | What to look for and record | Feeds these scores |
|---|---|---|---|---|
| 1 | `get_in` | How does a customer get into this channel? | Where the entry sits, hours, languages, login needed or not | Access |
| 2 | `first_contact` | What meets them first? | A menu, an assistant, a form or a person. Does it say it is AI? | Access, Smart routing, Trust and control |
| 3 | `identity_step` | Where and how are they asked to prove who they are? | The step, what is asked, and whether it is asked again later | Continuity, Personal |
| 4 | `time_to_answer` | How long to a useful answer? | What the brand states, and what customers report. Date both | Speed |
| 5 | `finishes_here` | Which common requests can be finished in this channel? | The tasks the brand says it completes here | Resolution, Self-service AI |
| 6 | `sent_elsewhere` | Which requests are sent to another channel? | The request, and where the customer is sent | Resolution, Continuity |
| 7 | `reach_person` | How does a customer reach a person from here? | The route, the hours, and any dead end | Access, Trust and control |
| 8 | `context_carries` | Does what they already said carry over? | What the next channel or agent can see | Continuity |
| 9 | `afterwards` | What do they get afterwards? | A confirmation, updates, a survey | Personal, Insight and quality |
| 10 | `public_failures` | What goes wrong here in public view? | Recurring, dated complaints. Outages the brand reported | Notes and top complaints. It never scores alone |

Each answer is one row: `{id, answer, basis, evidence, how_to_see}`.

| `basis` | Meaning | Can it support a score? |
|---|---|---|
| `observed` | We opened the brand's own page and read it there, or the SDR saw it in a live test | Yes |
| `disclosed` | The brand says so in a release, a report or a page we saw only as a search summary | Yes |
| `customer_reported` | Customers describe it in public | Not alone. See section E |
| `inferred` | Our deduction | No |
| `unknown` | Not visible from outside. `answer` is `null` | No |

| Rule | Detail |
|---|---|
| Every unanswered question names the next step | `how_to_see` is required when `answer` is `null`. It is a live test ("Live test: LT-4. ...") or a discovery question ("Ask: ...") |
| No answer from absence | "We found no page" is `null`. It is not "the brand does not offer it" |
| Both sides on time | Question 4 gives the brand's stated time and customers' reported time |
| Be fair | Record what works with the same care as what breaks |
| Two rows are not sized channels | "Help centre and search" and "Complaints and escalation" get the ten questions. They carry `exclude_from_index: true` and stay out of both indexes |

**Depth check.** Code counts the answered questions per channel. If the three largest channels average under 5 answered, the cover says "Early read".

## B. The AI inventory — every AI in the channel

One entry per AI per channel. **Every customer-facing AI named anywhere in the pack must sit in one channel's inventory.**

| Field | What to record |
|---|---|
| `name` | The name the brand uses. If none, describe it: "Unnamed phone-menu assistant" |
| `kind` | `customer_facing` or `staff_side` |
| `built_or_bought` | `built`, `bought`, `mixed` or `unknown`. Only what a dated source states |
| `platform` | The tool a source names. "Possibly <name>" for a hint from a job advert. `unknown` if none |
| `launched` | Year and month, or year |
| `where_it_appears` | Plain words: "App home screen, after login" |
| `says_it_completes` | Tasks the brand says it finishes, in the brand's words |
| `hands_off_when` | When and how it passes the customer to a person |
| `disclosed_metrics` | `{name, value, date, definition}`. `definition` is the brand's own, or "not defined" |
| `customer_reaction` | `{for, against, sample_note}`. Say what was read: "About 40 app reviews, Jun to Nov 2026" |
| `unknowns` | `{question, how_to_see}`. What the SDR must test or ask |
| `evidence` | Evidence ids |

- A pilot is not a roll-out. Say which it is.
- "Handled" is not "resolved". Record the brand's exact word.
- No AI found? The list is empty. Do not guess.

## C. Experience maturity (per channel)

Score five dimensions from 1 to 5. Channel score = average × 20 (0–100).

| Dimension | Question | 1 | 3 | 5 |
|---|---|---|---|---|
| **Access** | Can I find and reach this channel when I need it? | Hidden, limited hours, login wall | Easy to find, business hours | Obvious, 24/7, in my language |
| **Speed** | How fast is the first useful reply? | Hours or days, long holds | Minutes, stated SLA | Near instant, wait time shown |
| **Resolution** | Is it solved here, first time? | Told to go elsewhere | Common requests solved | End-to-end, including transactions |
| **Continuity** | Does context follow me across channels? | Repeat everything | Some history kept | Seamless hand-off, no repeat |
| **Personal** | Does it know me and sound human? | Generic scripts | Uses my name and product | Proactive, tailored, empathetic |

### Levels

| Level | Index | Name | What it feels like |
|---|---|---|---|
| 1 | 0–39 | Fragmented | Channels exist but do not help |
| 2 | 40–54 | Functional | Works for simple needs, breaks on complex ones |
| 3 | 55–69 | Connected | Good in-channel, weak across channels |
| 4 | 70–84 | Orchestrated | Context carries, most issues solved first time |
| 5 | 85–100 | Predictive | Anticipates needs, resolves before contact |

**Overall Experience Index** = average of channel scores, weighted by estimated volume share. Only sized channels count. See section E.

## D. AI maturity (per channel)

Score five dimensions from 0 to 5. Channel score = average × 20 (0–100).

| Dimension | Question | 0–1 | 2–3 | 4–5 |
|---|---|---|---|---|
| **Self-service AI** | Can AI resolve the request? | None, or menu / FAQ bot | Understands intent, answers from knowledge | Completes tasks end-to-end, agentic |
| **Agent assist** | Does AI help the human agent? | None | Suggested replies, summaries | Real-time guidance, auto wrap-up |
| **Smart routing** | Does AI send me to the right place? | Static menu / IVR tree | Intent-based routing | Predictive, skill and sentiment based |
| **Insight and quality** | Does AI learn from every contact? | Manual sampling | Speech / text analytics on some channels | 100% scored, drivers fed back |
| **Trust and control** | Is AI safe, disclosed, easy to escape? | No disclosure, dead ends | Clear hand-off to a human | Guardrails, audit, tested before release |

### Levels

| Level | Index | Name |
|---|---|---|
| 0 | 0–14 | No AI |
| 1 | 15–34 | Rule-based |
| 2 | 35–54 | Assisted |
| 3 | 55–69 | Generative |
| 4 | 70–84 | Agentic |
| 5 | 85–100 | Autonomous and governed |

## E. What may score, and how each score is marked

**Only disclosed or observed facts score.** A score is a summary of what the brand says or what we saw. It is never a summary of our guesses.

| What we have for a cell | Score? | Basis | Shown as |
|---|---|---|---|
| We saw it on an opened page, or the SDR saw it in a live test | Yes | `observed` | Solid |
| The brand stated it | Yes | `disclosed` | Solid |
| Only customer reports | No | `not_visible` | Blank. The reports go in the note and the top complaints |
| Only our deduction | No | `not_visible` | Blank. The hint goes in the note |
| Nothing | No | `not_visible` | Blank, "confirm in discovery" |

Older packs may still carry a cell marked `inferred`. It prints hatched, as an estimate. New packs do not write one.

Rules:

1. Every score needs at least one evidence id.
2. No disclosed or observed fact → `null`, not a guess. Agent assist and routing are often `null` from outside.
3. Customer reports never create a score. Where a score exists and two or more dated reports contradict it, take the lower score and say why in the note.
4. Never round up. When torn between two scores, take the lower one and say why.
5. Never carry a score from one channel to another.
6. Every cell has a note. The channel card prints it.

How the indexes are built:

| Rule | Detail |
|---|---|
| A channel index needs 3 of 5 dimensions scored | With fewer, the channel shows "partial" and no index |
| Only sized channels count | A channel with no volume, or with `exclude_from_index: true`, stays out of the overall index |
| The page says what the number covers | The overall index lists the channels behind it |
| The prospect sees a number only when it is earned | The score switch is on, coverage is at least 60%, and every scored cell rests on prospect-safe evidence. Otherwise the page prints no scale and no number for that index |

## F. Journey stages (for the break-point map and the paper paths)

| Stage | Customer goal | Typical break points |
|---|---|---|
| 1 Find help | Know where to go | Buried contact options, too many doors |
| 2 Self-serve | Solve it alone | FAQ dead end, bot loop, login wall |
| 3 Reach a human | Get to a person | No escape from bot, long wait, limited hours |
| 4 Explain | Tell my story once | Re-authenticate, repeat details |
| 5 Resolve | Get it fixed | Transfer, "call us instead", no ownership |
| 6 Follow up | Know it is done | No confirmation, no proactive update |
| 7 Speak up | Complain or praise in public | Slow or scripted social reply |

Each break point records: stage, channel, what breaks, evidence id, severity (1–3), and the Sprinklr capability that fixes it.

A **paper path** traces one everyday need through the brand's own help content, step by step. It records each step's channel, what the customer does, what the brand asks, and where the path leaves public view. A step with no evidence is not a step.
