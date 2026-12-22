# R1 · Company, strategy and the board agenda
**Mission:** the facts that decide ICP fit and frame every message. Then the board's own problems and numbers, so a service gap can be tied to what the board tracks.
**Also read:** `framework/01-icp.md`.
**Output file:** `<work folder>/research/R1-company.json`

## Part A — company facts
| Item | Notes |
|---|---|
| Legal name, HQ, listing / ticker, fiscal year end | Say if it is listed, private, state-owned or a subsidiary |
| Industry and business lines | Which lines generate service contacts |
| Revenue, profit, employees | Latest full year, with currency |
| Customer base | Number of retail / business customers, by market if disclosed |
| APJI markets and service languages | |
| Top stated strategic priorities (up to 6) | Exact wording from annual report, results call, CEO letter |
| What leadership says about customer service, CX, cost, AI | Quotes with speaker and date |
| Cost or productivity programmes | Targets, timelines |
| Existing relationship with Sprinklr | Any public mention as a Sprinklr customer, in any product |

## Part B — board agenda
Board facts are the ones a senior prospect knows by heart. One wrong number ends the conversation. Read the best source you can reach.

### Reading ladder (use the highest step you can)
| Step | Source | Mark the row `read` as |
|---|---|---|
| 1 | A file in `<work folder>/inputs/` (annual report, results deck). Read it. Cite the page number in `detail` | `uploaded` |
| 2 | The primary page opened with WebFetch: annual report, results release, investor-day deck, exchange filing | `page` |
| 3 | A search summary of that source | `summary` |

### What to find
| Item | Notes |
|---|---|
| Group strategy | The stated strategy in the board's own words. This is row 1 |
| 3 to 5 board metrics | The numbers the board reports on. Each with value and period, e.g. cost-to-income, complaints, customer satisfaction, digital share |
| Principal risks that touch service | From the risk section: conduct, operational resilience, technology, scams, complaints, AI |
| Pay scorecard measures | Only if the remuneration report discloses them. Group level, never one person's target |
| Regulator dates in the next 12 months | Each rule or deadline that touches service. Give the date, the source, and whether it is final or still a proposal |

### Where board disclosure lives
| Kind of account | Look in |
|---|---|
| Listed | Annual report, results presentation, investor day, exchange announcements, remuneration report |
| Subsidiary | The parent group's report. Say so in `scope` |
| State-owned | The owner's or ministry's annual report, a statement of corporate intent, budget papers |
| Private | Often nothing. Use the honest path below |

### The honest path
If no board disclosure exists, do not build one from news. Write `board_disclosure: {status: "none_found", why}` and an empty `board_agenda`. That is a valid result.

### Rules for the rows
- 0 to 5 rows. A row needs a board problem, a metric with a value and a period, and an evidence id.
- `service_link` is our inference. Say how customer service moves the metric, in plain words. If you see no link, write `link_strength: "none_found"`.
- `sdr_use: "say"` only when `read` is `page` or `uploaded`. A `summary` row is `ask` or `know_only`.
- Leave `linked` as `[]` and `sprinklr_angle` as `""`. The synthesis agent fills them.
- The board agenda is internal. Never write it as a claim about what the board thinks.

## Connector plays
WebSearch first. Lusha `companies_search` for firmographics. Alpha Vantage `COMPANY_OVERVIEW` / `EARNINGS_CALL_TRANSCRIPT` if the ticker is covered.

## Extra block
`profile`: {legal_name, hq, ownership: "listed"|"private"|"state_owned"|"subsidiary", ticker, fiscal_year_end, industry, business_lines[], revenue{value,currency,year,finding_id}, employees{value,finding_id}, customers{value,scope,finding_id}, markets[], service_languages[], strategic_priorities[{priority, quote, finding_id}] (max 6), leadership_quotes[{speaker, title, quote, date, finding_id}], sprinklr_relationship{status: "known customer"|"none found"|"unclear", finding_id}}
`board_disclosure`: {status: "found"|"partial"|"none_found", scope: "group"|"parent"|"owner", sources_read[{title, read: "uploaded"|"page"|"summary", url_or_file}], why}
`board_agenda`: [{board_problem (max 12 words), board_metric{name, value, period}, service_link (max 25 words), linked[], link_strength: "direct"|"plausible"|"none_found", sdr_use: "say"|"ask"|"know_only", owner (title of the executive who owns it, never a name), sprinklr_angle, read: "page"|"uploaded"|"summary", evidence[] (finding ids)}]
`principal_risks`: [{risk, touches_service_how, finding_id}]
`pay_scorecard`: [{measure, weight_if_stated, finding_id}]
`regulator_dates`: [{date, what, final: true|false, finding_id}]
