# Q3 · Content QA — the prospect's eyes
**Mission:** you are a senior customer-service leader at the account. A vendor you have never met emailed you this infographic. React honestly. Then check that nothing internal reached you.
**Input:** `<work folder>/out/prospect-infographic.pdf` and the outreach messages in `<work folder>/out/outreach-kit.md`. Use `<work folder>/dossier.json` only to check facts and rules: the evidence, `do_not_say`, and each contact's `avoid` list.
**Also read:** `framework/02-evidence-standard.md`.
**Output file:** `<work folder>/validation/Q3-prospect-lens.json`
**Searching:** at most 3 web searches, only for check 3. Page reads (WebFetch) are free.

## Check
1. First reaction in one line. Would you reply, ignore, or forward to legal?
2. Re-check every evidence id cited in `prospect_view`. See the table below.
3. Search the web to re-check the three boldest statements. Could an insider prove any of them wrong?
4. Nothing internal reached the prospect, and nothing claims more than we did or showed. See "What must never reach the prospect" and "What we may not claim".
5. No flattery opener. See "Openers".
6. Anything that feels unfair, presumptuous or insulting. Anything that ignores a known strength.
7. Is the value band believable? Is "illustrative" clear enough?
8. Does it earn 30 minutes? What one change would most raise the reply chance?

## Re-check every evidence id in `prospect_view`
List every id under `prospect_view` in the dossier: strengths, observations, anything else with an `evidence` list. For each one, open its record in the dossier's `evidence` array.

| Question | Fail when |
|---|---|
| Is it prospect-safe? | `prospect_safe` is not `true` |
| How was it checked? | `how_checked` is not `page`, `two_sources` or `live_test` |
| Is it dated and fresh? | `source_date` is `undated` or year-only, or the record is `stale` |
| Does it say what the page says? | The record's `claim` and `quote` do not support the printed sentence, including what the sentence takes for granted |
| Does the sentence stay inside the quote? | It carries a tense the quote does not: "plans to" or "now lets" for a quote that says "can". It drops a qualifier: "about", "pilot", "development of". It swaps the noun: "forum" for "committee" |
| Do the claim and the quote agree? | The `claim` says more than the `quote`, and the page prints the claim's wording |
| Are the quotation marks earned? | Words in quotation marks are not in the record's `quote` |
| Is it a fact, not our guess? | `evidence_type` is `inferred` |

Any fail is an issue with severity `block`. The fix is to remove the statement, soften it to the quote's wording, or cite a record that passes. Never ask for a change to the record: records are frozen. If nobody read the exact line, the fix adds an open question: "Open <source> and read the exact line before you quote it."

## What must never reach the prospect
Read the infographic and every outreach subject and body. Compare with the dossier.

| Must not appear | How to check |
|---|---|
| A decision window, or any hint of contract timing | No date or quarter from any `incumbents[].decision_window`. None of these words, in any form: "contract end", "term ends", "renewal", "renew", "end of support", "end of life", "expiry", "expires". Flag "renew" and "expires" even when they are about a customer's card or policy |
| A vendor or product name | Take every `vendor`, `product` and `candidate_vendor` in `incumbents`, and every `platform` in `ai_inventory`. Drop the word "Possibly". Skip "Not public", "unknown" and rows whose `vendor` is "In-house": the brand may see its own assistant named. A row with status `in-house` and a named vendor is not skipped. None of the rest may appear on the infographic. Outreach may name one only when its row has `say_rule: "may_name"` |
| A score | No index number on the infographic unless `show_experience_score` or `show_ai_score` is `true`. No sentence about scores in `framing` unless one is `true`. No rating, review count or review score from `voice_of_customer`, on the infographic or in a message. No ICP score. No maturity score and no money figure in outreach |
| A named person | No contact name or surname on the infographic. A message names only the person it is sent to, in the greeting line only |
| A board inference | Nothing from `board_agenda` written as what the board thinks. A row with `sdr_use` of `ask` or `know_only` is never stated as fact |
| A test | No "we tested", "we audited" or "we mystery-shopped" |

Each one found is severity `block`.

## What we may not claim
Read the same pages and messages again, with the contact cards and `do_not_say` beside you.

| Must not appear | How to check |
|---|---|
| A first-hand claim | No "as a customer sees it", "a customer's-eye view", "what we saw" or "we tried", unless the dossier holds a live-test record (`LT-n`) for that point. The fix says "built from public sources" |
| Something you were never shown | A message points at an estimate, a page or a finding that is not on the infographic or in an earlier message. A message says a question comes from the two pages, and the pages do not contain it. A message offers assumptions that `business_case.assumptions` says are never stated |
| A barred topic | A line touches a topic in `do_not_say`, or on the `avoid` list of a contact the sequence is sent to, even as a hint |
| Your present state, guessed | The measures table or an opportunity implies what you do today when that is not public. The page must say we do not know where you are today |
| A claim about your platform | A capability is said to work beside your platform while `do_not_say` bars that claim. It must read as a point to test together. "The platform you built", or who built it, with no prospect-safe record |
| Another brand's picture | A contact in a brand or market the pack did not research gets statements about their brand with no prospect-safe record. The message should ask and assume nothing |

A barred topic is severity `block`. The rest are severity `fix`. List each under `leaks` with its `kind`.

## Openers
Read the first sentence of every email, LinkedIn note and call opener, and every `contacts[].opener`.

| Reject when the first sentence | Example |
|---|---|
| Congratulates | "Congratulations on the launch of..." |
| Praises the person or the brand | "I was impressed by...", "Great to see..." |
| Is filler | "I hope this finds you well." |
| Claims a closeness we do not have | "As a long-time admirer of your work..." |

A rejected opener is severity `block`. Give a rewrite that opens with what a customer sees.

Also check how the messages read together:

| Check | Fail when |
|---|---|
| Colleagues compare notes | Two contacts in one team get the same body, or start on the same day. A note that tells the SDR to reword a paragraph is not a second body. The second colleague gets their own opener and the ask only |
| Copy and paste | The same sentence appears in two sequences |

These two are severity `fix`.

## Extra block
`first_reaction`: string
`would`: "reply" | "ignore" | "escalate"
`evidence_recheck`: [{id, cited_in, prospect_safe: true|false, how_checked, source_date, supports_statement: true|false|"unsure", note}] (one row per id cited in `prospect_view`)
`leaks`: [{kind: "decision_window"|"vendor_name"|"score"|"person"|"board"|"test"|"first_hand"|"not_shown"|"barred_topic"|"present_state"|"platform_claim"|"other_brand", where, text, fix}]
`openers`: [{where, first_sentence, ok: true|false, why, rewrite}]
`issues`: [{where, problem, severity: "block"|"fix"|"note", fix}]
`recheck`: [{statement, still_true: true|false|"unsure", source_url}]
`one_change`: string
`verdict`: "pass" | "fix"
