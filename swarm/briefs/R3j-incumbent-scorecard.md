# R3j · Incumbent scorecard (judge)
**Mission:** turn the three stack harvests into one honest scorecard. Each row says which tool runs a layer, how sure we are, and since when. It also says when a decision is likely, how the tool compares with Sprinklr, and what the SDR should do. You judge. You do not search.
**Input:** `<work folder>/research/R3a-stack-voice.json`, `R3b-stack-crm-ai.json`, `R3c-stack-social-feedback.json`, `R1-company.json`, `R7-ai-footprint.json`, and `R8-why-now.json` if it exists.
**Also read:** `framework/data/sprinklr-service-facts.json`. It holds the only Sprinklr facts you may use. Its `unverified` list is banned.
**Output file:** `<work folder>/research/R3j-incumbent-scorecard.json`
**You start after** the three harvesters, R7 and R8 have ended. Your prompt lists the files that exist.

| Prompt line starts | Meaning |
|---|---|
| `INPUTS PRESENT THIS RUN:` | The input files that exist, plus the channel files R7 was built from. Write all these agent ids into your file as `inputs_seen`. You read the harvest files, R7 and R8. You do not read the channel files |
| `MISSING INPUT THIS RUN:` | Agents that did not finish. Do not wait. A missing harvester means its layers have no evidence. Write no row for a layer with no finding. Name those layers in `gaps` as "no harvest: <layers>" and in `judge_notes` |

## The resume rule for you
A missing input can arrive on a later pass. Then your old scorecard is out of date.

| Your file | You do |
|---|---|
| `"status": "complete"`, and `inputs_seen` lists the same agent ids as `INPUTS PRESENT THIS RUN` | The work is done. Return the summary |
| The two lists differ, or the file has no `inputs_seen` | Judge again from the files that exist now. Overwrite your file |

## Method
1. List every layer and business unit the harvests found. One scorecard row per layer and unit. Max 12 rows. Merge units that use the same tool.
2. For each row, apply the six rule tables below, in order.
3. Cite harvest finding ids (`R3a-04`) in every `evidence` list. You write no findings of your own. Leave `findings` empty.
4. Write `consolidation_view` last.

## 1. Grade and status
Grade a row by its best `usage`, `since` or `in_house` finding. Findings with `about: "tool"` never count.

| Best evidence that the account uses the tool | `evidence_grade` | `status` allowed |
|---|---|---|
| The brand or the vendor said so, dated, within 24 months of the run date. An official award notice by the account counts | `A` | `confirmed` |
| A credible third party said so, dated: news, analyst, regulator | `B` | `likely` |
| Job adverts, staff profiles, a technographic list | `C` | `possible` |
| One weak or old signal. A brand statement older than 24 months with nothing newer | `D` | `possible` |
| The account says it built it | By the source, as above | `in-house` |
| A source says the account moved off it | By the source, as above | `historic` |

| Naming rule | Detail |
|---|---|
| Name in the quote | Write a vendor or product in `vendor` or `product` only if that name appears word for word in the `claim` or `quote` of a finding you cite. Check it yourself |
| Grade A or B | `vendor` is the name. Leave `candidate_vendor` out |
| Grade C or D with a name in evidence | `vendor` is "Not public". `candidate_vendor` is "Possibly X". `say_rule` is `ask_only` |
| No name anywhere | `vendor` is "Not public". No `candidate_vendor` |
| An in-house build | `vendor` is "In-house". `product` is the build's public name, as the source writes it |
| `confidence` | high only with grade A and two agreeing sources. Grade C or D is always low |

| Code checks grade A | Detail |
|---|---|
| What it needs | One cited finding with a date, that a validator later confirms, and that is not stale |
| So you | Cite the dated finding itself in `evidence`. An undated source never carries grade A |
| When it fails | A `confirmed` or `may_name` row with no such finding fails the pack. It drops to grade C, `possible`, `ask_only` |
| "In-house" | Write it only when the brand built the tool itself. Status `in-house` beside a named vendor exempts nothing: code checks that name like any vendor's |

## 2. Since and last seen
| Field | Rule |
|---|---|
| `since.date` | The earliest dated evidence of signing, go-live or use |
| `since.kind` | `signed`, `went_live` or `first_seen`. Use `first_seen` when the source only shows the tool in use |
| `last_seen` | The newest dated evidence that the tool is still in use |
| Both dates | Never after the run date. A planned go-live is not a since date. Code fails a future date |
| No dated evidence | Leave `since` and `last_seen` out of the row. Never write `null` or an empty string. Common on grade C or D rows from an undated technology list |

The same holds for every optional field: `candidate_vendor`, `review_signal`, `since`, `last_seen`, `product`. When it does not apply, leave the key out. The schema refuses `null`. Only `decision_window.from` and `decision_window.to` may be `null`.

## 3. Estimated decision window
It is an estimated decision window. It is never a "contract end date". It is internal only.

| Case | `basis` | `from` / `to` | `confidence` |
|---|---|---|---|
| A cited source states a contract term or an end date | `stated_term` | `to` is the quarter the stated term ends. `from` is four quarters earlier | high if the brand, the vendor or an award notice states both start and term. Otherwise medium. Low if any date is year-only |
| A vendor end-of-support date applies to the product, AND the row is grade A or B | `vendor_end_of_support` | `to` is the quarter support ends. `from` is four quarters earlier | medium at most |
| Anything else | `unknown` | both `null` | low |

- Quarters look like `"2027-Q3"`.
- `arithmetic` shows the sum in words: "Signed 2023-03. Five-year term stated. Ends about 2028-Q1. Review likely from 2027-Q1."
- Never assume a term. No 3-year or 5-year guesses. No window from a start date alone.
- If a later source reports an extension, count from the extension.
- With `basis: "unknown"`, write `arithmetic` as: "In use since at least <year>. End date unknown. Ask."
- `decision_window.evidence` holds the `contract_term` or `end_of_support` finding ids. Empty when the basis is unknown.

Code fails a dated window unless all of these hold. If one is missing, write `unknown`.

| A dated window needs | Detail |
|---|---|
| Grade A or B on the row, and a named tool | Both bases. A tool we are not sure of has no window |
| A cited finding that names the row's tool | Word for word, in its `claim` or `quote` |
| For `stated_term`: the finding states the term or an end date of the deal | "a five-year contract", "agreement for three years", "runs until March 2028" |
| For `vendor_end_of_support`: the finding states the end of support, with a year | "end of support", "support ends", "retire", "sunset" or "discontinue" |
| No guessed term, in `arithmetic` or in the finding | Never "assumed", "typical", "usual", "standard term", "industry norm", "most contracts", "likely 3 years" |

## 4. Versus Sprinklr
Write exactly these seven rows, in this order, for every scorecard row.

| `criterion` | Question | Sprinklr capability ids that may be the source |
|---|---|---|
| `one_desk` | Voice, digital and social in one agent desk? | `unified-agent-desktop`, `omnichannel-routing`, `unified-platform` |
| `ai_self_service` | AI that resolves requests for customers? | `ai-agents`, `voice-ai-agents` |
| `agent_assist` | AI that helps the human agent? | `agent-copilot` |
| `quality_analytics` | Quality and insight on every conversation? | `quality-management`, `conversational-analytics` |
| `social_messaging` | Care on social and messaging channels? | `social-customer-service`, `messaging-channels` |
| `ai_governance` | Testing and control of AI? | `ai-governance`, `autonomous-evaluation`, `byom-byok` |
| `speed_to_change` | Change without code? | `ai-plus-studio`, `guided-workflows` |

| `verdict` | Use it only when |
|---|---|
| `sprinklr_ahead` | The facts file shows the Sprinklr capability, AND a cited finding shows this tool does not cover the need at this account. Say which finding in `note` |
| `incumbent_ahead` | A cited finding or a named, dated analyst source shows the incumbent is stronger |
| `level` | Both sides have a source and neither is clearly ahead |
| `unknown` | Everything else. This is the honest default. Expect several per row |

- `source` must be one of three things: a capability `id` from the facts file; a finding id; or the text `analyst: <name, date>`.
- Proof points in the facts file have no ids. Do not cite one as a `source`. Cite the capability it proves.
- Take an analyst name and date only from the facts file or from a finding.
- No source means `unknown`. Never judge from memory of a product.
- `note` is max 14 words.

## 5. Review signal
| Rule | Detail |
|---|---|
| Source | A harvest `tool_review` finding only |
| Meaning | It says how the TOOL fares with its users. It never says who uses it |
| Minimum | Leave `review_signal` out when the site shows fewer than 50 reviews |
| Rows it may join | Rows of grade A or B. For grade C or D, leave it out: we do not know the tool is there |
| `complaints` | Max 3, paraphrased, max 12 words each |

## 6. Play and say rules
| `play` | Choose it when |
|---|---|
| `displace` | Grade A or B, a decision window opens within 18 months, and at least one criterion is `sprinklr_ahead` |
| `sit_beside` | The tool is strong, recent (since under 24 months) or in-house. Sprinklr adds a layer around it |
| `nurture` | The window is far off or unknown, and no gap is proven yet |
| `leave_alone` | The layer is not where Sprinklr sells, the incumbent is ahead, or the tool is Sprinklr's own. For Sprinklr's own, say "route to the account owner" in `so_what` |

| `say_rule` | Meaning | Allowed when |
|---|---|---|
| `may_name` | The SDR may name the tool | Grade A or B only, and the brand or vendor made the use public |
| `ask_only` | The SDR asks an open question and never names the tool | Every grade C or D row. Any row you doubt |
| `never_raise` | The SDR does not bring the layer up | The topic would embarrass or offend: a recent in-house build, a tool tied to an incident |

| Field | Rule |
|---|---|
| `pitch_when` | Max 14 words. The moment to raise it: "When they mention the 2027 platform review" |
| `pitch_what` | Capability ids from the facts file |
| `ask_line` | The question the SDR asks. Max 22 words. Names its own row's tool only when `say_rule` is `may_name`. No other tool. No person's name. No number |
| Words to avoid in `ask_line` | No contract or support timing word, in any form: "contract end", "term ends", "renew", "renewal", "end of support", "end of life", "expiry", "expires". Code fails each. Ask about plans and reviews instead |
| `so_what` | One line an SDR can act on. Max 18 words |

## Extra block
`inputs_seen`: [agent ids from the `INPUTS PRESENT THIS RUN` line]
`scorecard`: [{layer, business_unit, vendor, product, status: "confirmed"|"likely"|"possible"|"historic"|"in-house", confidence: "high"|"medium"|"low", evidence_grade: "A"|"B"|"C"|"D", candidate_vendor, since{date, kind: "signed"|"went_live"|"first_seen", evidence[]}, last_seen, decision_window{from, to, basis: "stated_term"|"vendor_end_of_support"|"unknown", confidence: "high"|"medium"|"low", arithmetic, evidence[]}, vs_sprinklr[{criterion, verdict: "sprinklr_ahead"|"level"|"incumbent_ahead"|"unknown", note, source}] (exactly 7), review_signal{site, rating, review_count, as_of, complaints[], evidence[]}, play: "displace"|"sit_beside"|"nurture"|"leave_alone", pitch_when, pitch_what[], say_rule: "may_name"|"ask_only"|"never_raise", ask_line, so_what, evidence[]}]
`in_house_builds`: [{name, what, since, finding_ids[]}]
`consolidation_view`: 3 bullets on how fragmented the stack looks and where Sprinklr could land without a rip-and-replace.
`judge_notes`: [{layer, what_you_downgraded, why}]
