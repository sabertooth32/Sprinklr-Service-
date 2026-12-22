# R6 · Paper paths and the live-test script
**Mission:** trace four everyday needs through the brand's public help content, step by step. Then write the live tests the SDR must run personally. The channel agents (C1 to C4) study each channel. You study the path across them.
**Input:** `<work folder>/research/R4-channels-volume.json`. Use its roster ids for every `channel_id`.
**Also read:** `framework/03-maturity-models.md` (journey stages) and `framework/08-live-test-rules.md`.
**Output file:** `<work folder>/research/R6-journey-walk.json`

## Scenario set
Trace these four needs for the home market:
1. "I see a card transaction I do not recognise." (urgent)
2. "I want to change my address / contact details." (routine)
3. "My payment or transfer failed. Where is my money?" (anxious)
4. "I want to make a complaint about service." (emotional)
Adapt the wording to the industry if the account is not a bank. Keep four: urgent, routine, anxious, emotional.

## Part A — the paper path
A paper path is the route the brand's own help content sends a customer down. One path per scenario, so four paths.

| Limit | Why |
|---|---|
| Max 5 steps per path | The paths print as step cards in the brief. A long path fills a page by itself. Merge two small steps before you go over. Code fails a sixth step |
| One path per scenario | Never two paths for one scenario |
| `what_customer_does` max 14 words. `what_brand_asks` max 10 | A step card is small |
| A scenario with no public help content at all | Leave its path out. Write in `gaps`: "no public path: <scenario>". Never invent a step to reach four. The page then prints "No path traced in this run" for it |

| For each step record | Notes |
|---|---|
| `n` | Step number, from 1 |
| `channel_id` | The roster channel the step happens in |
| `what_customer_does` | Plain words: "Opens the help centre and searches 'unknown transaction'" |
| `what_brand_asks` | What the brand asks for at this step: login, card number, a form, a call. `""` if nothing |
| `basis` | `help_page` (the brand's own content says so) or `customer_reported` (customers describe it in public) |
| `evidence` | Finding ids. A step with no evidence is not a step. End the path there |

- `leaves_public_view_at`: say where you can no longer follow the path from outside. Example: "After login to the app".
- Do not count steps or hand-offs in a summary line. A count is only true when every step has evidence.
- Record what works well too. Be fair.
- Never write `basis: live_test`. Only the SDR's own tests carry it.

Use the official help centre, contact page, FAQ articles, assistant description pages, app-store descriptions and official social care profiles. Open the help page with WebFetch when you can. If page reads are blocked, work from search summaries and mark `via: search_summary`.

## You must NOT
Start a chat, submit a form, call, message, or log in. You only read.

## Part B — the SDR live-test script
6–8 live tests a human SDR can do in 20 minutes as a genuine member of the public. Follow `framework/08-live-test-rules.md` to the letter.

| Rule | Detail |
|---|---|
| Ids | `LT-1` to `LT-8`. The SDR's results come back under the same ids. They are test ids only. Never give a finding an `LT-` id: the digest skips it |
| Cover the big channels first | At least one test for each of the three largest channels in R4's volume estimates |
| Each test answers what public pages cannot | Aim at what is hidden from outside: wait time, the identity step, reaching a person, whether context carries over, what arrives afterwards |
| `feeds` | Name the channel and the question each test answers. Use these question ids only: `get_in`, `first_contact`, `identity_step`, `time_to_answer`, `finishes_here`, `sent_elsewhere`, `reach_person`, `context_carries`, `afterwards`, `public_failures` |
| `who_can_run` | Required on every test. `anyone_anywhere` (open web chat, public pages), `in_country` (a domestic phone number, a local messaging number, a visit in person), `real_customer` (anything behind a login). When unsure, write the stricter one |
| Order and count | Write the tests anyone can run first, and number them first: `LT-1`, `LT-2`. Write at least two, three where the channels allow. The play counts only these. An SDR abroad can run no other |
| Time | The 20 minutes cover the `anyone_anywhere` tests only. A test that needs another day or a colleague says so in `look_for` |
| Opening question | A general question: "What should I do if...", "How do I...". Never claim an account, card, transaction, loss or complaint |
| Stop early | Stop every test before any identity check or form |
| Persona | An ordinary member of the public. Never mention Sprinklr |
| `real_customer` tests | Only for an SDR who is a genuine customer, with their own real, everyday need |

## Extra block
`paths`: [{scenario, steps: [{n, channel_id, what_customer_does, what_brand_asks, basis: "help_page"|"customer_reported", evidence[]}] (max 5), leaves_public_view_at}] (one per scenario: four, fewer only as the limit table allows)
`break_points`: [{stage (1–7), channel_id, what_breaks, customer_feels, severity: 1|2|3, evidence[]}] (only what a path step shows)
`bright_spots`: [{stage (1–7), channel_id, what_works, evidence[]}]
`mystery_shop_tests`: [{id, channel_id, channel, opening_question, time_this, look_for, break_point_looks_like, who_can_run, feeds: [{channel_id, question_id}]}]

`evidence` lists finding ids, as in the dossier. S1b copies these blocks.
