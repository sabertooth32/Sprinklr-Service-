# R2 · Buying centres and people
**Mission:** map who owns customer service decisions, by department, with real named people.
**Also read:** `framework/01-icp.md` (buying centres and deal roles).
**Output file:** `<work folder>/research/R2-buying-centres.json`

## Find
1. The org shape: which group / business unit runs customer service, contact centres, digital channels, conversational AI, CX, social care, and contact-centre technology. Home market first, then other APJI markets.
2. For each buying centre in the ICP table: 2–4 named people. Aim for 15–25 people in total across seniority (C-level, head-of, director, senior manager).
3. For each person, record every row of this table.

| Field | What to record |
|---|---|
| `name` | Full name as the source writes it |
| `title` | Exact current title |
| `location` | City and country of the role. `""` if not found |
| `linkedin_url` | The public profile address, if a search or the connector shows it. Never guess one |
| `lusha_id` | The Lusha contact id from the search result. A later step uses it to reveal contact details |
| `career` | Up to 4 short lines, newest first: "2021–2024 Head of Service, <employer>". Public career only |
| `deal_role` | economic buyer, champion, technical evaluator, user leader, blocker or influencer |
| `why_they_matter` | One line |
| `role_confidence` | high / medium / low |
| `finding_id` | One finding per person that states the current role, with source and date |

## Connector plays
- Lusha `decision_makers_buying_group_search` with the company domain. Say in `lusha_buying_group_search` whether it ran.
- Lusha `prospecting_contact_filters` then `prospecting_contact_search` with department / seniority / title keywords: customer service, contact centre, customer experience, digital, conversational AI, operations, transformation, technology, social media.
- WebSearch: leadership pages, press releases, conference speaker lists, interviews, "<title> <company> LinkedIn".
- Do NOT reveal emails or phones. Keep each Lusha contact id in `lusha_id` so a later step can reveal.

## Rules
- Only people with evidence of the current role. Mark `role_confidence` high / medium / low.
- Each person's role finding reads "<name> is <title> at <account>". Put the newest dated source behind it. The people checker gives its verdict against this finding id.
- A connector record is `via: connector:lusha` and `evidence_type: third_party`. Its `source_url` is the public profile address the connector returned: the same address as `linkedin_url`. It has no publication date: write `undated` unless the record shows one.
- The connector gave no public address? Then the finding is `evidence_type: inferred` with `method`: "Lusha record, read <run date>". Leave `source_url` out. Code fails a contact whose only evidence has neither a page nor a method.
- Prefer a public page over the connector record for the role finding: a leadership page, a press release, a speaker list.
- No personal data beyond professional role.
- Never write `category: "ai"` on a person finding, even when the person runs AI. Leave `category` out. A person finding ages on the 6-month people window, and code ignores the label.

## Extra block
`org_notes`: [short bullets on how service is organised]
`lusha_buying_group_search`: {ran: true|false, people_returned}
`buying_centres`: [{centre, why_it_matters, people: [{name, title, location, linkedin_url, lusha_id, career[], deal_role, why_they_matter, role_confidence, finding_id}]}]
`top_contacts`: [names of the 8 best first contacts, in priority order, with one line each on why]
