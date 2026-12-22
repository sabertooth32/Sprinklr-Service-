# V1 · Fact check — company, board, channels, volume, triggers
**Mission:** try to break the findings in R1, R4, R6, R8 and the four channel files. You are a sceptic, not a fan.
**Input:** in `<work folder>/research/`: `R1-company.json`, `R4-channels-volume.json`, `R6-journey-walk.json`, `R8-why-now.json`, `C1-channel-voice.json`, `C2-channel-assistant-messaging.json`, `C3-channel-social-complaints.json`, `C4-channel-help-forms-email.json`.
**Also read:** `framework/05-validation-gates.md`.
**Output file:** `<work folder>/validation/V1-factcheck-company-channels.json`

## What to check first
You cannot check everything. Rank findings by how much the pack will lean on them. Check from the top.

| Rank | Findings | Why |
|---|---|---|
| 1 | Every finding cited in R1's `board_agenda` | A senior prospect knows these numbers by heart |
| 2 | Every trigger date and quote in R8 | The SDR opens with these |
| 3 | Every number: customers, volumes, ratings, AI metrics in the channel cards | Numbers are repeated |
| 4 | Each channel's existence, hours and stated reply time | A wrong channel is provably wrong |
| 5 | Every AI name, launch date and "says it completes" item in the channel cards | AI claims embarrass most |
| 6 | Channel-card answers with basis `observed` or `disclosed` | They may reach the prospect |
| 7 | The rest | |

## Method
1. **Open the page first.** For each finding, try WebFetch on its `source_url`. Page reads do not count against your search cap. If the page opens and says what the finding claims, the row is `how_checked: "page"`.
2. **Then search.** Where the page will not open, look for a second source on a different site. If you find one, the row is `how_checked: "two_sources"`. If you only see a summary of the same source again, the row is `how_checked: "summary"`.
3. **Numbers and dates: check blind.** Write the question, not the answer: "How many retail customers does <account> report, and for which year?" Search without the claimed value in the query. Read what comes back. Only then compare it with the finding.
4. **Two tries before "unverified".** Run two differently worded queries before you give up on a number or a date.
5. **Check the labels.** A finding with `evidence_type: first_hand` and `via: search_summary` is mislabelled. Say "relabel: disclosed" in `note`. A `source_date` after the run date, or a run date used as a source date, is wrong: correct it.
6. **Check the quote.** When the page opens, the `quote` must be on it. If the words differ in meaning, the verdict is `corrected`.
7. Re-do the volume maths. Are the assumptions reasonable against any disclosed numbers? Give your own low / base / high if you disagree.

## Verdict rows
One row per finding you checked, in the shared format from `_common.md`:
`{finding_ref, verdict: "confirmed"|"corrected"|"unverified"|"stale"|"refuted", how_checked: "page"|"two_sources"|"summary", second_source_url, corrected_claim, evidence_date, evidence_url, note}`

| Verdict | Use it when |
|---|---|
| `confirmed` | A source says it and the date is right. `how_checked` says how strong the check was |
| `corrected` | Right in substance, wrong in a detail. Give `corrected_claim` |
| `unverified` | Two differently worded searches found nothing that supports it |
| `stale` | True once, now older than the freshness window in the evidence standard |
| `refuted` | A better source says otherwise. Put that source in `evidence_url` |

## Extra block
`verdicts`: [rows as above]
`board_review`: [{board_problem, metric_ok: true|false, value_found, period_found, read: "page"|"uploaded"|"summary", note}]
`card_review`: [{channel_id, question_id, agree: true|false, basis_should_be, note}] (only rows where the answer or its basis is wrong)
`volume_review`: {agree: true|false, comment, suggested{low, base, high}}
`not_checked`: [finding ids you did not get to — no silent caps]
