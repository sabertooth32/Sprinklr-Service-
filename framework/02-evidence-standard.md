# 02 · Evidence standard — the rules every agent follows

**One line:** if we cannot show where it came from, when, and how we checked it, it does not go to a prospect.

## The finding record

Every fact an agent reports is one record:

```json
{
  "id": "C2-07",
  "claim": "One short sentence. One fact.",
  "detail": "Optional. Numbers, context. Max 40 words.",
  "evidence_type": "first_hand | disclosed | third_party | inferred",
  "source_url": "https://...",
  "source_title": "Page or document title",
  "source_date": "YYYY-MM-DD, YYYY-MM, YYYY or undated",
  "quote": "Exact words from the source that support the claim. Max 40 words.",
  "confidence": "high | medium | low",
  "via": "page | search_summary | connector:<name> | sdr_live_test",
  "retrieved_on": "YYYY-MM-DD",
  "category": "Optional. ai | customer_voice"
}
```

| Field | Rule |
|---|---|
| `id` | `<PREFIX>-<number>`. PREFIX is the agent id before the first hyphen: `R4-07`, `R3a-12`, `C2-07`. Live-test evidence is `LT-<n>`. Only the SDR's own records carry it. No agent writes a finding with an `LT-` id: the digest skips it |
| `via` | How the agent saw it. `page` only when the agent opened the page and read the words there |
| `retrieved_on` | The day the agent saw it. Never after today |
| `source_date` | The day the source was published. Never the day we read it |
| `source_url` | A full `http` address of the page behind the claim. Every fact needs one, except an `inferred` fact, which needs `method` instead |
| `method` | For `inferred` facts: how we worked it out, or which connector record we read and when |
| `category` | Optional. `ai` for a fact about an AI. `customer_voice` for a review or complaint. Code sets the category from the agent id otherwise. Never `ai` on a finding about a person: a people or why-now finding (R2, R9, R8) keeps its own window |

### Connector records

A connector is a data tool the workspace has connected, such as a contact database.

| Case | Record |
|---|---|
| The connector returned a public page address (a profile page, a company page) | `via: connector:<name>`, `evidence_type: third_party`, `source_url` = that address. `undated` unless the record shows a date |
| The connector returned no public address | `evidence_type: inferred`, with `method`: "Lusha record, read 2026-11-22". No `source_url`. Internal only |
| A technology list from a connector | Always `inferred`, with `method`. It is a hint, often out of date |

### The agent's output file

| Field | Rule |
|---|---|
| `agent`, `account`, `run_date` | Who wrote it, for which account, on which run |
| `status` | `in_progress` while the agent works. `complete` on its last save. A later pass skips the agent only when the file is complete for the same account and run date |
| `inputs_seen` | R7 and R3j only: the input files that existed when they ran. A changed list means they redo their merge |

## Evidence types

| Type | Meaning | Example | May appear in prospect content? |
|---|---|---|---|
| `first_hand` | We saw it ourselves on a public touchpoint. Allowed only with `via: page` or `via: sdr_live_test` | An opened help page lists 6 contact options | Yes, once checked |
| `disclosed` | The company said it in an official source. A search summary of the brand's own page is `disclosed`, not `first_hand` | Annual report, press release, executive interview | Yes, once checked |
| `third_party` | A credible outsider reported it | Regulator notice, major news outlet, app-store rating | Yes, once checked, with source |
| `inferred` | Our estimate or deduction | Volume estimate, tool guessed from a job advert | Internal only, shown as estimate |

An unknown or missing type is treated as `inferred`.

## How a fact was checked

A validator's verdict says whether the fact held. `how_checked` says how strong the check was. Code works it out. Nobody sets it by hand.

| `how_checked` | What it means | What it allows |
|---|---|---|
| `page` | A validator opened the source page. The page says what we claim | Prospect content. Any confidence the source supports |
| `two_sources` | The page would not open. A validator found a second source on a different website that says the same | Prospect content. The second source is kept in `check_url` |
| `live_test` | The SDR saw it in a live test, as an ordinary member of the public | Prospect content, as "what a customer sees" |
| `summary` | A validator only saw a search summary of the same source again | Internal use only. Confidence is capped at medium |
| `not_checked` | No validator looked at it | Internal use only |

- A second source counts only when its website differs from the first. A copy of the same press release does not count.
- "Confirmed" alone is not enough. A fact can be `confirmed` and still be `summary`. Read both.
- Only a validator's own page read gives `page`. The researcher's `via: page` never does. So more records wait as pending before the catch-up check (V6).

## Verdicts

| Verdict | Meaning |
|---|---|
| `confirmed` | A validator found a source that says it, with the right date |
| `corrected` | Right in substance, wrong in a detail. The corrected claim replaces the original. It must be a full sentence with its subject. With no corrected claim, code treats the row as `unverified` |
| `unverified` | A validator looked, twice, and could not confirm it |
| `stale` | True once. Now older than its freshness window |
| `not_checked` | No validator looked at it. This is not the same as `unverified` |
| `refuted` | A better source says otherwise. The fact is deleted |

A validator never rules on a finding it wrote itself. Code ignores such a row.

| Case | What code does |
|---|---|
| V6 re-checks a fact that was already corrected, and answers `confirmed` | The corrected wording held. The record stays `corrected` |
| The same, and V6 answers `corrected` with no corrected claim | The corrected wording stays. Code reads V6's row as `unverified`. The record stays internal |
| Either way | The first wording never comes back |
| One validator refuted a fact and a stronger check confirmed it | The record is disputed. It is internal until V6 settles it: `confirmed` on the page, or `refuted` |

## Records are frozen after the fact-check

Once the digest is built, a record is read-only. Code compares each record in the dossier with the digest and fails the pack on a difference.

| Rule | Detail |
|---|---|
| Who may not change a record | The writers (S1a, S1b, S1c), the builder (B1), the QA agents (Q1 to Q3) and the editor (F1) |
| What is frozen | `claim`, `quote`, the source (`source_url`, `source_title`), `source_date`, `how_checked`, `verdict`, `prospect_safe` |
| To change wording the prospect reads | Change the sentence that cites the record. Never the record |
| To hold a record back | A writer lists its id under `not_prospect_safe` in a part file. The merge applies it. It can only restrict |
| Who may change a record | Only the catch-up checker (V6), through a verdict row and a new digest run |
| New records after the digest | Only the SDR's own live tests (`LT-n`) and a writer's estimates (`extra_evidence`) |

## What we print stays inside the quote

| Rule | Detail |
|---|---|
| No tense the quote does not carry | A quote that says customers "can" do a thing is not a plan and not a launch. Write "your release says customers can..." |
| No dropped qualifier | "About", "up to", "pilot", "development of" stay in the sentence |
| The same noun | A "committee" is not a "forum" |
| The exact line was never seen | Print the weaker wording. The open-questions list tells the SDR to open the page first |
| Quotation marks | Only around words copied from the `quote` of a record checked on the page or by two sources. Our summary of leadership's priorities prints without them |
| No first-hand words without a live test | "As a customer sees it" and "what we saw" need a live-test record. Otherwise say "built from public sources" |

## When a fact is prospect-safe

Code sets `prospect_safe`. A fact is prospect-safe only when **all** of these hold. Code fails the pack if a record claims more.

| # | Test |
|---|---|
| 1 | The verdict is `confirmed` or `corrected` |
| 2 | `how_checked` is `page`, `two_sources` or `live_test` |
| 3 | It is not `inferred` |
| 4 | Confidence is not low |
| 5 | The source date gives at least the year and the month |
| 6 | It is inside its freshness window |
| 7 | The red team did not block it or mark it internal-only. A severity that is not `block`, `fix` or `note` counts as `block` |
| 8 | It does not name a person the people check removed |
| 9 | It is not disputed |
| 10 | The ICP judge did not mark it irrelevant |
| 11 | It is about the account, not about a tool. A tool review or a vendor end-of-support notice never shows who uses the tool |
| 12 | It has a full page address, and its date is not after the run date |

| A finding and a removed person | What the digest does |
|---|---|
| The finding is about the person: V3 lists it under them, it is filed under them, or a people finding gives the full name | It leaves the digest |
| Any other finding that names the person | It stays, internal only, with a `removed_person` note |

## Confidence

| Level | Rule |
|---|---|
| High | Primary source, dated, and a second independent source agrees |
| Medium | One good source, dated. The most a search summary can reach |
| Low | Single weak source, old, or inferred |

## Dates

| Case | Rule |
|---|---|
| Year and month, or a full date | Normal |
| Year only | Counts as January of that year. It can never be prospect-safe |
| No date on the page | Write `undated`. Never use the run date as a source date |
| A date after the run date | An error. Code fails the pack |
| A date read from a post id or a link tag | Month only, until someone sees the page |

## Freshness windows

| Fact type | Maximum age |
|---|---|
| Person in role, title | 6 months, or re-verified this run |
| Trigger events, incidents | 12 months |
| Channels, opening hours, customer voice | 12 months |
| Technology, incumbent tools, AI | 24 months. Flagged when older than 12 |
| Strategy, financials, volumes | 24 months. Use the latest annual report or results |

Older than the window: keep it, mark `stale: true`, keep it out of prospect content.

A finding's own `category` (`ai` or `customer_voice`) sets its window. It never does on a people or why-now finding (R2, R9, R8): that keeps its own, shorter window.

## Hard rules

1. **Never invent.** No made-up names, numbers, quotes or URLs. "Unknown" is a valid answer.
2. **One claim, one source.** Do not merge two sources into one "fact".
3. **Estimates show their maths.** Volume = inputs × assumptions, each input sourced.
4. **Quote, do not paraphrase,** in the `quote` field. If you saw only a search summary, the quote is the summary's wording. Say so with `via: search_summary`.
5. **People data stays professional.** Role, public statements, public career history only. No family, health, home, politics, religion or private social accounts.
6. **Customer's-eye view, honestly.** Agents read public pages only and never contact the brand. Live tests are done by the SDR as an ordinary member of the public, never as Sprinklr. See `framework/08-live-test-rules.md`: first name only, general questions, no false claims, no identity steps.
7. **Respect the prospect.** Write what we observed, not insults. Every gap is phrased as an opportunity.
8. **Spend limits.** Search is fine, up to the agent's search cap. Reveal contact details only when the brief says so, and report credits used.
9. **Say what you could not find.** Every agent returns a `gaps` list.
10. **Never call a search summary first-hand.** Label how you saw each fact. An honest "summary" is worth more than a false "confirmed".
