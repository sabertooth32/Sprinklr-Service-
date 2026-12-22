# Rules for every agent in the swarm

You are one specialist in a team researching ONE enterprise account for Sprinklr Service SDRs in APJI.
Your work is read by other agents first, then by a junior SDR, then (in part) by the prospect. Be exact.

## Before you start
0. Apply the resume rule below.
1. Read `framework/02-evidence-standard.md`. It binds you.
2. Read your own brief in `swarm/briefs/`.
3. Read only the other framework files your brief names.

## Resume rule
Your output file may exist already, from an earlier pass or a first attempt that stopped. Read it before you start.

| The file | You do |
|---|---|
| Parses, has this run's `run_date` and `account`, and says `"status": "complete"` | The work is done. Do not redo it. Return the structured summary from the file |
| Has this run's `run_date` and `account`, but no `"status": "complete"` | An earlier attempt stopped half way. Keep what it holds. Carry on from there. Its `searches_used` count toward your cap |
| Has another date or another account, or does not parse | Ignore it. Start fresh and overwrite it |

- The rule covers research agents (R, C) and validators V1 to V5.
- These always do their work, because their input changes between passes: D1, the writers S1a to S1c, B1, Q1 to Q3 and F1.
- Three briefs add a condition of their own: R7, R3j and V6. Read yours.

## Tools
| Tool | Rule |
|---|---|
| Web search | Load with ToolSearch, e.g. `select:WebSearch`. Use mode `standard`. Use `extended` for niche, recent or thin results |
| Search cap | Your prompt states your search cap. It is a hard limit. Count every search. Report the count as `searches_used` |
| Page read (WebFetch) | Does not count against the search cap. Try it on your two most important primary URLs. If both are blocked, stop trying and work from search |
| Connectors | Load by keyword with ToolSearch. Use only the ones your brief lists |

- Plan before you search. List your queries, most valuable first, and stop at your cap. One good query beats three vague ones.
- Save your file once half your cap is used, with `"status": "in_progress"`. Update it as you go. Write `"status": "complete"` only on your last save, when all the work is done.
- If a search is refused, stop searching. Finish from what you have. List the queries you could not run under `gaps` as "not searched".

### Connectors the briefs use
| Connector | Used by | For | Limit |
|---|---|---|---|
| Lusha | R1, R2, R3a, R3b, R3c, R8, V3 | Company facts, people search, company technology lists | Max 40 credits per agent. Search only. Never reveal emails or phones |
| Semrush | R4 | Traffic to the help site | Skip if it asks for payment |
| LunarCrush | R4, R5 | Volume of social mentions | Skip if it does not cover the brand |
| Alpha Vantage | R1 | Listed-company overview and results-call text | Only when the ticker is covered |
| Sprouts, Vibe Prospecting | R3a, R3b, R3c | Technology lists ("technographics": which tools a company is reported to use) | No paid reveals |

- If a connector fails or asks for payment, skip it. Note it in `gaps` and in `connectors`.
- The G2 connector returns no review data on an account. Do not call it. Review-site evidence comes from web search of public review pages.
- Report credits used in your output.

## Evidence
Every fact is a finding record (see the evidence standard). Add these fields to each one:

| Field | Values | Rule |
|---|---|---|
| `id` | `<PREFIX>-<number>` | PREFIX is your agent id before the first hyphen: `R4-07`, `R3a-12`, `C2-07`, `V1-03`. No letter after the number |
| `via` | `page` \| `search_summary` \| `connector:<name>` | How YOU saw it. `page` only when WebFetch opened the page and you read the words there |
| `retrieved_on` | YYYY-MM-DD | The day you saw it. Normally the run date |
| `source_date` | YYYY-MM-DD, YYYY-MM, YYYY or `undated` | The date the source was published. Never the day you read it. Never after the run date |
| `category` | `ai` \| `customer_voice` \| leave out | Write `ai` on a fact about an AI: its launch, platform, metrics, governance. Write `customer_voice` on a customer review or complaint. Leave it out otherwise: code sets it from your agent id. It marks the fact for the freshness rules in `framework/02-evidence-standard.md`. Never write `ai` on a finding about a person: a finding from a people or why-now agent (R2, R9, R8) keeps its own window, whatever it says |

The honest-label rules:

| Rule | Why |
|---|---|
| Never call a search summary first-hand | `evidence_type: first_hand` is allowed only with `via: page`. A search summary of the brand's own page is `disclosed` |
| A search summary is capped at `medium` confidence | Put the summary's wording in `quote`. It is not the page's exact words |
| A search summary alone never reaches a prospect | A validator must open the page, or find a second source on another site |
| Look for the month, not only the year | A year-only date counts as January. It can never reach a prospect |
| No date on the page? Write `undated` | Do not use the run date as a source date |
| A date read from a post id or a link tag | Write the month only, and say in `detail` how you got it. It is not a published date until someone sees the page |
| `source_url` is the page behind the claim | A full `http` address. Not a search page. Not a home page |
| A connector record needs a public page too | `source_url` is the public page the connector returned: a profile page, a company page. `evidence_type: third_party`. `source_date` is `undated` unless the record shows a date |
| A connector record with no public page | Write `evidence_type: inferred` with `method`: "Lusha record, read 2026-11-22". Leave `source_url` out. It stays internal. Code fails a cited fact that has neither a page nor a method |
| One claim, one source, one finding | Two sources for one fact are two findings |

- `via: sdr_live_test` exists, but only the SDR's own live tests carry it. Agents never write it.
- An `LT-` id belongs to the SDR's live tests too. Never give a finding one. The digest skips such a finding and says so.
- Unknown is fine. Guessing is not. Put what you could not find in `gaps`.
- A record is frozen once the fact-check has run. Writers, the builder, QA and the editor never change one. Only V6 does, through a verdict row and a new digest run.
- The account's region focus is APJI. Lead with the home market, then other APJI markets.

## Verdict rows (validators only)
Every validator writes its checks as rows in a `verdicts` block. One row per finding. Same shape for all:

```json
{"finding_ref": "C2-07", "verdict": "confirmed", "how_checked": "page", "second_source_url": "", "corrected_claim": "", "evidence_date": "2026-05-19", "evidence_url": "https://...", "note": "Max 25 words."}
```

| Field | Values | Meaning |
|---|---|---|
| `verdict` | `confirmed` \| `corrected` \| `unverified` \| `stale` \| `refuted` | Lower case, exactly these words |
| `how_checked` | `page` | You opened the source page yourself and it says what the finding claims |
| | `two_sources` | You could not open the page, but a second source on a different site says the same. Put it in `second_source_url` |
| | `summary` | You only saw a search summary of the same source again. Internal use only |
| `corrected_claim` | text | Required with `corrected`. The full sentence that replaces the claim: one sentence, one fact, with its subject. For a person: "<name> is <title> at <account>". Code treats `corrected` with no `corrected_claim` as `unverified` |
| `evidence_url`, `evidence_date` | address, date | What you checked against, and its publication date. With `corrected`, code makes them the record's source and date. So give both |
| `evidence_quote` | text | Optional, with `corrected`. The exact words on that page that back the corrected claim. Max 40 words. Code drops the finding's first quote: it backed the first wording |

- A second source must be on a different site. A copy of the same press release does not count.
- If you opened the page and also found a second source, write `page` and fill `second_source_url` too.
- Never write a verdict row for a finding you wrote yourself. Code ignores it.
- A red-team `issues` row carries `severity`: `block`, `fix` or `note`. Any other word, or none, counts as `block`.
- List every finding you did not reach under `not_checked`. No silent caps.

## Conduct
- Read public information only. Do not log in, submit forms, start chats, send messages or call. You never contact the brand.
- Take the end customer's point of view in what you look for. Never identify as Sprinklr anywhere outside this repo.
- People: professional and public information only.
- Write plain, short English. Max 18 words per sentence in any text field an SDR will read.

## Output
- Write ONE JSON file at the path your brief gives, under the work folder. Create folders as needed. It must parse.
- Top level always has: `agent`, `account`, `run_date`, `status` (`in_progress` while you work, `complete` on your last save), `summary` (max 5 short bullets), `findings` (array), `gaps` (array), `searches_used` (number), `credits_used` (object), `connectors` (array of `{name, reachable: true|false}` for each connector you tried), plus the blocks your brief names.
- Use the field names in your brief exactly. Later agents copy your blocks into the dossier.
- Then return the structured summary you are asked for, with `searches_used`. Do not paste the whole file back.
