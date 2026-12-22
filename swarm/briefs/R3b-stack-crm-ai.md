# R3b · Stack harvest — CRM, case, chat, bots, AI platforms and knowledge
**Mission:** harvest dated public evidence of the tools behind cases, chat, assistants and knowledge. You collect. You do not judge. A separate judge (R3j) turns your file into the incumbent scorecard.
**Input:** `<work folder>/research/R1-company.json` (business units, ownership, markets) and `R4-channels-volume.json` (roster).
**Output file:** `<work folder>/research/R3b-stack-crm-ai.json`

## Your layers
| Layer | What it is |
|---|---|
| CRM and case management | Where customer records and service cases live |
| Agent desktop | The screen service staff work in |
| Live chat and messaging platform | The tool behind web chat, in-app chat and messaging apps. Include the business-messaging provider |
| Chatbot and conversational AI platform | The platform behind the virtual assistant. Include in-house builds |
| AI model and cloud partners | Named large-language-model or cloud AI partners used in service |
| Knowledge management | The source of help articles and agent answers |

Record a layer per business unit when units differ: retail, business, wealth, a subsidiary, a market. Take the units from R1's `profile.business_lines` and `markets`.
If the account already uses Sprinklr in one of these layers, record that too.

## Query plan (your search cap is in your prompt)
Spend searches in this order. Stop at your cap. Search words for your layers: CRM, case management, service desk, agent desktop, live chat, messaging platform, chatbot, virtual assistant, conversational AI, generative AI partner, knowledge base.

| # | Evidence class | What to search | Searches |
|---|---|---|---|
| 1 | Dated brand and vendor releases | "<account> selects / deploys / goes live / partners" plus a layer word | 2 |
| 2 | Vendor customer stories | "<account> customer story / case study" plus a layer word | 1 |
| 3 | Job adverts per business unit | "<account> <unit> job" plus a role: CRM developer, conversational AI designer, chatbot product owner, knowledge manager. Note the tools each advert names | 2 |
| 4 | Conference talks and interviews | Account staff describing the stack at an event or on a podcast | 1 |
| 5 | Annual-report mentions | Technology partners, material contracts, outsourcing notes | 1 |
| 6 | Tender and procurement portals | ONLY when R1 says the account is public-sector or state-linked. Award notices give vendor, date, value and term | 1 |
| 7 | Vendor end-of-support notices | ONLY for a product already named by class 1, 2, 5 or 6. Search the vendor's own notice | 1 |
| 8 | Review sites, about the TOOL | For the tool with the strongest usage evidence from class 1, 2, 5 or 6. See the rule below | 1 |
| — | Technographic connectors | Lusha, Sprouts or Vibe Prospecting company technology lists, if reachable. No search cost. No paid reveals | 0 |

That is 10 searches. If class 6 or 7 does not apply, give its search to class 1, 3 or 8.

## What to record
Each fact is one finding. Add these fields to every finding in your file:

| Field | Values |
|---|---|
| `kind` | `usage` \| `since` \| `contract_term` \| `end_of_support` \| `tool_review` \| `in_house` \| `no_longer_used` |
| `layer` | One of your layers, worded as in the table |
| `business_unit` | The unit the source names. `"group"` if it names none |
| `vendor`, `product` | Exactly as the source writes them |
| `about` | `"account"` or `"tool"` |

| `kind` | When to write it | Must hold |
|---|---|---|
| `usage` | A source says the account uses the tool | The vendor or product name appears word for word in `quote` |
| `since` | A source dates the start | Say which start in `since_kind`: `signed`, `went_live` or `first_seen`. Put the date in `since_date` |
| `contract_term` | A source states a term or an end date | Quote the term word for word: "five-year agreement". Add `term_stated` and `term_start` |
| `end_of_support` | The vendor's own notice gives an end-of-sale or end-of-support date | `about: "tool"`. Add `end_date` and `what_ends`. Record the date you read it |
| `tool_review` | A public review site rates the tool | `about: "tool"`. See the rule below |
| `in_house` | The account says it built the tool itself | Name of the build, what it does, date |
| `no_longer_used` | A source says the account moved off a tool | Date and what replaced it, if stated |

## Rules
| Rule | Detail |
|---|---|
| Date everything | A 2019 customer story does not prove use today. Record it. Mark it `stale` |
| Type by source | Brand or vendor release, customer story, annual report, official award notice: `disclosed`. News or analyst: `third_party`. Job advert, staff profile, technographic list: `inferred`, confidence low or medium |
| Give a grade hint | A: the brand or the vendor said so, dated, within 24 months. B: credible third party, dated. C: job adverts, staff profiles, technographic lists. D: one weak or old signal |
| Never assume a term | Record only a term a source states. Do not add 3 or 5 years to a start date |
| Name only what a source names | No vendor from memory. No vendor because "banks usually use it" |
| A review is about the TOOL | A review-site finding says how the tool fares with its users everywhere. It never says who uses it. Never use it as proof that the account uses the tool |
| Review searches | Search public review pages (G2, Gartner Peer Insights, other software review sites). The G2 connector returns no data: do not call it |
| What a review finding holds | Site, rating, number of reviews, the date you read it, and up to three complaints that recur across reviews. Paraphrase. No reviewer names |
| Technographic lists are hints | `via: connector:<name>`, `evidence_type: inferred`, grade C. Add `method`: "Lusha technology list, read <run date>". No `source_url` is needed. They are often out of date |

## Extra block
`units`: [business units and markets you covered]
`stack_signals`: [{layer, business_unit, vendor, product, signal: "release"|"customer_story"|"job_advert"|"talk"|"annual_report"|"tender"|"technographic"|"staff_profile"|"news", grade_hint: "A"|"B"|"C"|"D", date, finding_ids[]}]
`since_evidence`: [{vendor, product, business_unit, date, kind: "signed"|"went_live"|"first_seen", finding_id}]
`contract_terms`: [{vendor, product, term_stated, term_start, end_date_stated, finding_id}]
`end_of_support`: [{vendor, product, what_ends, end_date, read_on, finding_id}]
`tool_reviews`: [{vendor, product, site, rating, review_count, as_of, complaints[] (max 3), finding_id}]
`in_house_builds`: [{name, what, since, finding_ids[]}]
`not_searched`: [evidence classes and layers you did not reach]
