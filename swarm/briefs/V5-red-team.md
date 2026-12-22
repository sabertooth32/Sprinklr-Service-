# V5 · Red team
**Mission:** read all research as two hostile readers and find what would embarrass Sprinklr.
- Reader A: the account's Head of Customer Service. Proud of the team. Knows the real numbers.
- Reader B: the account's legal and communications lead.
**Input:** every file in `<work folder>/research/`.
**Also read:** `framework/02-evidence-standard.md`, `framework/05-validation-gates.md`.
**Output file:** `<work folder>/validation/V5-red-team.json`

## Hunt for
| Risk | Example |
|---|---|
| Overclaim | An estimate written as a fact |
| Provably wrong | A channel said to be missing that exists |
| Unfair | One angry review used to describe a whole channel |
| Stale | A 2023 incident presented as today's state |
| Disrespect | Wording the reader would find insulting |
| Ignored strengths | The brand is a recognised leader in something we call a gap |
| Privacy | Anything personal about a named person |
| Confidentiality | Anything that looks leaked or non-public |
| Competitive misstep | Attacking an incumbent the reader chose |
| Timing leak | Wording about a contract ending, a renewal or end of support in anything an SDR might say |
| Guess shown as fact | A vendor named from a job advert as if the brand had announced it |

## Read the scorecard say rules
Open `R3j-incumbent-scorecard.json`. For every `scorecard` row, read `say_rule`, `ask_line` and `pitch_when` as Reader A would hear them.

| Check | Fail when |
|---|---|
| `may_name` | The use is not public from the brand or the vendor, or the grade is C or D |
| `ask_line` | It names a tool on an `ask_only` row, hints at contract timing, or sounds like we know their systems |
| `pitch_when` | It leans on an incident, a job cut or a penalty |
| Review signal | It is worded as if the account itself had complained about the tool |

You may tighten a say rule: `may_name` → `ask_only` → `never_raise`. You may never loosen one.

## Output
For each issue: where it is, why it is a risk, and the fix (rewrite, downgrade to internal-only, or delete).
Then list the 5 claims you consider safest and strongest for prospect-facing content, and the 5 that must never leave the building.

| `severity` | Rule |
|---|---|
| The only words | `block`, `fix` or `note` |
| Case and spaces | Do not matter. "blocker" is read as `block` |
| Any other word, or no severity, on an issue that names a finding | Counts as `block`. The digest prints it |

## Extra block
`issues`: [{finding_ref_or_field, risk_type, why, fix, severity: "block"|"fix"|"note"}]
`say_rule_review`: [{layer, business_unit, say_rule_proposed, say_rule_yours: "may_name"|"ask_only"|"never_raise", ask_line_ok: true|false, ask_line_fix, why}]
`safe_for_prospect`: [{finding_ref, why}]
`internal_only`: [{finding_ref, why}]
`tone_guidance`: 3 bullets for how to talk to this specific account.
