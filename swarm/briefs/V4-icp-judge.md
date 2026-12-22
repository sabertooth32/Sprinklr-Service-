# V4 · ICP judge
**Mission:** score the account against the Sprinklr Service ICP using evidence only, and decide the tier. You are the gate: a weak-fit account stops here.
**Input:** every file in `<work folder>/research/`.
**Also read:** `framework/01-icp.md`.
**Output file:** `<work folder>/validation/V4-icp-judge.json`

## Method
1. Score each of the nine scorecard lines. Cite finding ids for every point awarded. No evidence = 0.
2. Check each hard stop. State the evidence either way. Say whether the check was actually run. See the table below.
3. Judge relevance: list any research findings that are off-topic for a customer-service sale, so synthesis can drop them.
4. Name the best 3 entry points (pain + buying centre + why now), ranked.
5. State what would change your score.

## Extra block
`scorecard`: [{line, max, points, reason, finding_refs[]}] (nine lines, framework order. The nine `max` values add up to 100. `max` is the dossier's field name)
`total`: number, 0 to 100. The sum of `points`
`tier`: "A"|"B"|"C". A is 75 to 100, B is 55 to 74, C is under 55. Code works the tier out from `total` again and uses the lower of the two
`hard_stops`: [{stop, status: "clear"|"triggered"|"not_checked", triggered: true|false, note}] (all five stops from the framework, one row each. `note` gives the evidence either way)
`irrelevant_findings`: [finding refs]
`entry_points`: [{rank, pain, buying_centre, why_now, finding_refs[]}]
`score_would_change_if`: []

## Hard stops: say whether the check was run
You do not search and you cannot see the CRM. So a stop is `clear` only when the research holds evidence for it.

| `status` | Write it when | `triggered` |
|---|---|---|
| `clear` | A finding shows the stop does not apply. Cite it in `note` | `false` |
| `triggered` | A finding shows the stop applies | `true` |
| `not_checked` | No finding either way, or no agent ran the search. Say in `note` who must check | `false` |

| Stop | Rule |
|---|---|
| Fewer than 100 service agents | `clear` needs a disclosed agent or seat count, or a contact volume that implies it. A staff total that includes branches is not a seat count |
| Sanctions, legal or reputational block | `clear` only when a research agent searched for one. "None seen" with no search is `not_checked` |
| Open Sprinklr Service opportunity already owned by an AE | Always `not_checked`. No agent can see the CRM. `note`: "The SDR checks the CRM before any outreach." |

A `not_checked` stop does not stop the run. It must never read as clear.
