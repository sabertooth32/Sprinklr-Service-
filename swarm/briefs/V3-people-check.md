# V3 · People check
**Mission:** make sure no SDR emails someone who has left, moved or never held the role. One wrong name destroys credibility.
**Input:** `<work folder>/research/R2-buying-centres.json` and `R9-people-hooks.json`.
**Output file:** `<work folder>/validation/V3-people-check.json`

## Method
For every person in `top_contacts` and every person R9 profiled, then as many of the rest as your search cap allows:
1. Search independently: "<name> <company>", "<name> LinkedIn", "<name> appointed", "<name> joins", "<name> leaves".
2. Find the most recent dated evidence of their role. Look hard for signs they moved, retired or changed remit.
3. Check each quote attributed to them in R9: right person, right date, right words?
4. Check the opener lines: true, respectful, not creepy, no private data, no congratulations?

Connector play: Lusha `contacts_search` by name + company can confirm current employer and title cheaply (search only, no reveal).

## Person verdicts
`current` (dated proof within 6 months) · `likely_current` (proof 6–18 months old, no sign of change) · `moved` · `unknown`.

## Verdict rows (new: code joins these to the evidence)
Write one row for every finding about a person: R2's role finding, R9's role finding, and each R9 statement finding. Use the shared format from `_common.md`:
`{finding_ref, verdict, how_checked: "page"|"two_sources"|"summary", second_source_url, corrected_claim, evidence_date, evidence_url, note}`

| Finding is about | Your person verdict or check | Row `verdict` |
|---|---|---|
| The person's role | `current` or `likely_current` | `confirmed` |
| The person's role | `current`, but the title differs | `corrected`. Write the full sentence in `corrected_claim`: "<name> is <title as found> at <account>". Never the title alone: the sentence replaces the whole claim |
| The person's role | `moved` | `refuted` |
| The person's role | `unknown` | `unverified` |
| A quote or statement | Right person, date and words | `confirmed` |
| A quote or statement | Wrong in a detail | `corrected`, with the full corrected sentence in `corrected_claim`, speaker included |
| A quote or statement | Cannot be found | `unverified` |
| A quote or statement | Not said by this person | `refuted` |

| Field | Rule |
|---|---|
| `evidence_date` | The date of the newest proof of the role. Required on every role row |
| `evidence_url` | Where that proof is |
| `how_checked` | `page` if you opened the page. `two_sources` if a dated public source on a different site agrees with the finding. `summary` if you saw only a search summary or only a connector record |
| `note` | For `likely_current`, say so: "Likely current. Proof is 9 months old." |

## Two titles for one person
Public sources often give one person two titles. An old profile says one thing. A newer release says another.

| You found | Do this |
|---|---|
| Two titles, and dated proof shows which is current | Write the current one in `current_title`. Set `title_conflict: false` |
| Two titles, and you cannot tell which is current | Write the one with the newest dated proof in `current_title`. Set `title_conflict: true`. List the other in `other_titles` |
| One title in every source | Set `title_conflict: false` |

- Never settle a conflict by guessing. The card then says "Verify title", and the SDR checks before writing.
- A conflict is about the title only. Whether the person is still there is the person verdict.

- A row is needed for every role finding of every person you checked. No row means "not checked".
- For each person in `remove_from_outreach`, write a row for every finding about them. Code then blocks those findings. They leave the digest, so no writer can cite them.
- `corrected` with no `corrected_claim` is read as `unverified`.
- A role finding older than 6 months can stay fresh. Your row must say `page` or `two_sources`. It must give an `evidence_date` within 6 months of the run date.
- `finding_refs` is always a list, even for one id: `["R2-07"]`.

## Extra block
`verdicts`: [rows as above]
`people`: [{name, verdict: "current"|"likely_current"|"moved"|"unknown", current_title, title_conflict: true|false, other_titles[] (only with a conflict), evidence_date, evidence_url, finding_refs[] (every finding id about this person), note, quotes_ok: true|false, opener_ok: true|false, fix}]
`remove_from_outreach`: [names]
`not_checked`: [names and finding ids you did not get to]
