# R8 · Why now — triggers and timing
**Mission:** find the events from the last 12 months, and the dated events ahead, that give an SDR a reason to reach out this quarter.
**Input:** `<work folder>/research/R1-company.json` (profile, business lines, regulator dates). Do not repeat its work.
**Output file:** `<work folder>/research/R8-why-now.json`

## Find
| `type` | Examples |
|---|---|
| `leadership_change` | New CEO, COO, CIO, head of consumer, head of service or CX, in the last 12 months |
| `service_incident` | Outages, disruptions, public apologies |
| `regulator` | Penalties, capital add-ons, directions, new rules on service, scams, AI, outsourcing |
| `cost_programme` | Announced savings targets, headcount changes, AI-driven role changes |
| `strategy_shift` | New markets, mergers, new digital bank, product launches that add service volume |
| `technology_move` | New vendor deals, cloud migration, contact-centre or CRM changes, RFPs, tenders |
| `hiring_signal` | Open roles for contact-centre technology, conversational AI, CX, service transformation. Quote tools named |
| `event` | Conferences where their leaders speak in the next 90 days. Results dates |
| `vendor_end_of_support` | A vendor's public notice that it stops selling or supporting a product. Only for a product a dated source ties to this account |
| `renewal` | A dated source states a contract term: "five-year agreement", "extended to 2028", a tender award with an end date |

## Timing triggers: `vendor_end_of_support` and `renewal`
| Rule | Detail |
|---|---|
| Quote the term | Put the exact words in `quote`: the product, the date, the stated term. No words, no trigger |
| Never assume a term | Do not add 3 or 5 years to a start date. If no source states a term, there is no `renewal` trigger |
| Show the product link | Say which dated source ties the product to this account. A job advert is not enough |
| Internal only | These triggers shape timing. They never appear in `why_now_headline` or in anything an SDR says |
| Words to avoid | In the headline and in `use` lines, never write "contract end", "renewal", "end of support", "end of life" or "expires", in any form: not "renew", "expiry" or "term ends" either |

## Connector plays
WebSearch (extended for recent news). Lusha `signals_companies_search` if cheap. Job adverts via search.

## Rules
- Date every trigger. Older than 12 months = `stale`, keep only if still shaping decisions.
- For each trigger say why it matters for customer service in one line, max 18 words. That line is `so_what`.
- Rank by urgency: now (0–90 days), soon (3–6 months), background.
- `upcoming_dates`: every dated event still ahead of the run date. Results days, regulator start dates, conferences, announced launches. Say how the SDR uses each one.
- `why_now_headline` names one dated initiative the brand itself announced. No incident. No congratulations.

## Extra block
`triggers`: [{date, type (an id from the table), what, so_what, urgency: "now"|"soon"|"background", internal_only: true|false, evidence[]}] (`so_what` and `evidence` are the dossier's field names. `evidence` lists finding ids)
`upcoming_dates`: [{date, event, use}]
`hiring_signals`: [{role, business_unit, location, posted, tools_named[], finding_id}]
`why_now_headline`: one sentence, max 20 words, an SDR can say aloud.
