# V2 · Fact check — incumbent scorecard, AI and customer voice
**Mission:** try to break the stack harvests, the incumbent scorecard, the customer-voice findings and the AI findings. Vendor claims and AI claims are where sales packs most often embarrass the sender.
**Input:** in `<work folder>/research/`: `R3a-stack-voice.json`, `R3b-stack-crm-ai.json`, `R3c-stack-social-feedback.json`, `R3j-incumbent-scorecard.json`, `R5-voice-of-customer.json`, `R7-ai-footprint.json`.
**Also read:** `framework/05-validation-gates.md`, `framework/03-maturity-models.md`, and `framework/data/sprinklr-service-facts.json` (to check capability ids).
**Output file:** `<work folder>/validation/V2-factcheck-tech-ai.json`

## Method for every finding
1. **Open the page first.** Try WebFetch on the finding's `source_url`. Page reads do not count against your search cap. If it opens and says what the finding claims, the row is `how_checked: "page"`.
2. **Then search.** A second source on a different site gives `how_checked: "two_sources"`. The same summary seen again gives `how_checked: "summary"`.
3. **Numbers and dates: check blind.** Write the question, not the answer. Search without the claimed value in the query. Compare afterwards.
4. **Two tries before "unverified".** Run two differently worded queries first.

## Scorecard duties (do these first)
For every row of R3j's `scorecard`:

| # | Check | How | Write |
|---|---|---|---|
| 1 | Name in the quote | Read each cited finding. Does the vendor or product name appear word for word in its `claim` or `quote`? | `name_in_quote: true\|false` |
| 2 | Date in the claim | Does a date in the claim match the finding's `source_date`? | Correct the finding if not |
| 3 | Grade | Re-grade from the evidence. A: brand or vendor said so, dated, within 24 months. B: credible third party, dated. C: job adverts, profiles, technographic lists. D: one weak or old signal. Grade A also needs one cited finding you could confirm, with a date, and not stale. None? Grade C | `grade_yours` |
| 4 | Status | `confirmed` needs grade A. Downgrade where proof is thin | `status_yours` |
| 5 | Since date | Work out the since date yourself from the dated findings. Neither the since date nor `last_seen` may be after the run date | `since_yours` |
| 6 | Decision window | Work out the window yourself. A dated window needs grade A or B, a named tool, and a cited finding that names the tool and states the term, the end date of the deal, or the end-of-support date with a year. No assumed terms: not "typical", "usual", "standard term", "industry norm" or "most contracts". Anything missing is `unknown`. Keep the lower confidence of yours and R3j's | `window_yours` |
| 7 | Dissent search | For each row with status `confirmed`: one search for signs the account has moved off the tool or chosen another | `dissent_search` |
| 8 | Versus Sprinklr | Each `source` must exist: a capability id in the facts file, a finding id, or the text `analyst: <name, date>`. Proof points have no ids and cannot be a source. No source means `unknown` | `vs_fixes` |
| 9 | Review signal | It must cite a `tool_review` finding. It must not be used as proof the account uses the tool | `note` |
| 10 | Say rule | `may_name` needs grade A or B. Grade C or D is `ask_only` with "Possibly X" | `say_rule_yours` |
| 11 | Ask line | No timing word in any form ("renew", "expires", "contract end", "end of support"). No other tool. No person's name. No number | `note` |
| 12 | In-house | `vendor` is "In-house" only when the brand built the tool itself. A named vendor is checked like any other, whatever the status | `note` |

## Other duties
1. Every AI asset and number in R7's `ai_inventory_merged`: confirm name, launch date, scope and metrics. Watch for pilots described as full roll-outs, and "handled" written as "resolved".
2. Every rating in R5: confirm the rating, the count and the date read. Every theme: is it fair, or cherry-picked? Is `paraphrase` free of verbatim quotes? Is a regulator number about this firm, not the sector?
3. Review the proposed AI scores in R7. For each channel say `agree` or give your score with a reason. Take the lower score when unsure.

## Verdict rows
One row per finding you checked, in the shared format from `_common.md`:
`{finding_ref, verdict: "confirmed"|"corrected"|"unverified"|"stale"|"refuted", how_checked: "page"|"two_sources"|"summary", second_source_url, corrected_claim, evidence_date, evidence_url, note}`

- Findings sit in the three harvest files, R5 and R7. R3j writes none: review its rows in `scorecard_review`.
- A `usage` finding whose quote does not name the tool is `corrected` or `refuted`, never `confirmed`.
- A technology finding older than 24 months is `stale`.

## Extra block
`verdicts`: [rows as above]
`scorecard_review`: [{layer, business_unit, vendor, name_in_quote: true|false, grade_proposed, grade_yours, status_yours, since_yours{date, kind}, window_yours{from, to, basis, confidence, arithmetic}, dissent_search{query, found_change: true|false, note}, vs_fixes[{criterion, verdict_yours, why}], say_rule_yours, note}]
`ai_score_review`: [{channel_id, dimension, proposed, yours, reason}]
`theme_review`: [{theme, fair: true|false, note}]
`not_checked`: [finding ids you did not get to — no silent caps]
