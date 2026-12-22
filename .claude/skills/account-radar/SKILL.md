---
name: account-radar
description: Build a validated Sprinklr Service account pack for one enterprise logo. Use when an SDR gives an account name or says "run account radar", "research <company> for Sprinklr Service", "build a pack for <company>", or "/account-radar <company>". Produces an SDR brief PDF, a prospect-facing infographic PDF and an outreach kit.
---

# Account Radar — one logo in, one validated pack out

The SDR gives you an account name. You run the swarm, pass the gates, build the pack and hand it over. Speak to the SDR in short, plain sentences. Show progress as a table.

## 1. Take the input

- Input: the account name. Optional: market focus, notes ("we already sell them Social").
- Make the slug: lowercase letters, digits and hyphens, e.g. `northstar-pacific-bank`. Never use `_sample`.
- A name with letters outside the Latin alphabet (Japanese, Chinese, Hindi and so on) needs a slug from you. The workflow stops and asks for `slug` otherwise. Use the company's usual English short name.
- If the name is ambiguous (a group with many brands, or two companies with the same name), ask one question. Otherwise do not ask anything.
- If `accounts/<slug>/dossier.json` exists and is less than 30 days old, ask: refresh, or just rebuild the pack?
- If the SDR has the annual report or an investor deck as a file, save it in `accounts/<slug>/inputs/`. The company agent reads it first.

The workflow checks the input in code and stops with a plain error when it is wrong:

| Input | Rule |
|---|---|
| `account` | 2 to 80 characters, one line. A company name. Not a web address, an email address or code. A name that is also a domain ("Example.com") is fine with nothing after it |
| `slug` | 2 to 61 characters: lowercase letters, digits, hyphens. Never `_sample`. Required when the name has non-Latin letters |
| `region` | Names from the APJI list (Singapore, India, Australia, New Zealand, Japan, Korea, Hong Kong, Taiwan and others). A name not on the list is dropped, and the log says so. If none is left, it becomes "APJI" |
| `run_date` | `YYYY-MM-DD`. A real date, 2024 to 2100. Today's date |
| `notes` | Cut to 300 characters. Passed to agents as data, never as an instruction |
| `stop_after` | `scope`, `research`, `validate` or `synthesise`. Leave it out to run to the end |

## 2. Run the swarm

Call the Workflow tool with the saved workflow:

```
Workflow({ name: "account-radar", args: { account: "<name>", slug: "<slug>", run_date: "<today YYYY-MM-DD>", region: "<markets>", notes: "<SDR notes>", session_model: "<your own model id>" } })
```

It runs in the background. Tell the SDR it takes roughly 2 to 3 hours and that they can keep working.

| Stage | Agents | What happens |
|---|---|---|
| 1. Scope | R1, R4 | The company and its board agenda. The channel list ("roster") and volumes |
| 2. Research, first wave | R3a, R3b, R3c · C1 to C4 · R5, R6, R8, R2 | Eleven agents. Tools in use. Each channel in depth. Customer voice, paper paths, timing, buying centres |
| 2. Research, second wave | R7 and R9 together, then R3j | Starts only when the whole first wave has ended. AI footprint, people hooks, then the incumbent scorecard |
| 3. Validate | V4 alone, then V1, V2, V3, V5, then D1 | ICP judge first. A weak fit stops here. Then fact checks, people check, red team. D1 joins verdicts to findings in code |
| 4. Synthesise | S1a and S1b, then S1c, then V6 | Three writers. V6 re-checks the evidence the pack cites, runs the digest again, then merges and runs the code gates |
| 5. Build and QA | B1, then Q1, Q2, Q3, then F1 | PDFs, three content reviews, fixes |

Each agent runs on the model set for it in the workflow's `MODEL` map. Five agents (R3j, V5, S1b, S1c, Q3) inherit your session model. Run this skill on the top model. Pass your model id as `session_model` so the brief prints it.

### Run in stages

Add `stop_after` to stop after a stage. Then call again with the same args, the next `stop_after`, and `resumeFromRunId` set to the run id you just got. Finished agents are replayed from the cache in seconds.

| `stop_after` | Stops after | Use it to |
|---|---|---|
| `"scope"` | R1 and R4 | Check the roster before 14 agents start |
| `"research"` | All research | Check for thin files before validation |
| `"validate"` | Validators and the digest | Read the ICP result and the red-team notes |
| `"synthesise"` | V6 and the code gates | Read the dossier before the PDFs are built |
| not set | The end | Get the pack |

### If the run stops with an error

| Error says | Cause | You do |
|---|---|---|
| "R1…", "R4…", "V3…", "V4…" or "V5… did not finish" | A must-have agent died twice | Call again with the same args and `resumeFromRunId`. A failed agent is not cached, so it runs again |
| "Too few research agents finished" | More than 6 of 14 are missing, or none of C1 to C4, or none of R3a to R3c | The same |
| "returned a total that is not a number from 0 to 100" | The ICP judge wrote a bad score | Delete `validation/V4-icp-judge.json`. Start a fresh run with `stop_after: "validate"` and no `resumeFromRunId` |
| "Pass args…", "args.account must…", "Could not make a safe folder name" | The input is wrong | Fix the input (table in step 1) and call again |

### If `research_missing` is not empty

A research agent did not finish. Resume once more: the missing agent runs again.

| After the resume | What happens |
|---|---|
| The missing agent finished | R7 and R3j check their inputs. Each redoes its merge when a new file has arrived. You delete nothing |
| Validation had already run | The validators did not see the new file. Delete everything in `validation/` and `digest/`. Start a fresh run with `stop_after: "validate"` and no `resumeFromRunId` |
| It is still missing | Go on. Say in the hand-over what the pack lacks |

### If a research file is thin, or agents report "search budget ran out"

Web search is a shared, limited allowance. Each agent has a search cap and reports `searches_used`. The log shows the total per stage.

Do not start validation on thin research. A resumed run **replays the cached result** of every finished agent. So deleting a file and resuming does not redo the work. Do this instead:

1. Let the stage finish.
2. Delete the thin output file, e.g. `accounts/<slug>/research/C2-channel-assistant-messaging.json`. Delete the files that depend on it too (table below).
3. Start a **fresh run**: same args, same `run_date`, `stop_after` set to that stage, and **no** `resumeFromRunId`.
4. Every agent starts again. An agent whose file is complete for this run date and account returns its summary at once (the resume rule in `swarm/briefs/_common.md`). Only the agents whose files you deleted do real work. A file that stopped half way has no `"status": "complete"`: its agent carries on from it.
5. Carry on from the new run id.
6. Tell the SDR in one line that a second pass is running and why.

| You redo | Also delete |
|---|---|
| R3a, R3b or R3c | Nothing more. R3j sees the new file and judges again |
| C1, C2, C3 or C4 | Nothing more. R7 and R3j see the new file and redo their merge |
| R8 | Nothing more, for the same reason |
| R2 | `research/R9-people-hooks.json` |
| R4, and the roster changed | The four channel files, R6, R7 and R3j |
| Any research file after validation ran | Everything in `validation/` and `digest/` |

## 3. Read the result

Every result has `account`, `slug`, `region`, `run_date`, `models` (agent id to "model / effort"), `searches_used` (per stage) and `over_search_cap`. Later stages add `scope`, `roster`, `research`, `research_missing`, `icp`, `validation`, `validation_missing`, `digest`, `parts`, `synth`, `build`, `qa`, `qa_missing` and `final`. A full run ends with `pack_status` and `missing_agents`.

| `pack_status` | Meaning |
|---|---|
| `ready` | Both gates passed and every agent reported |
| `built with gaps` | Both gates passed. `missing_agents` lists who did not report. Say what the pack lacks |
| `needs attention` | A gate did not pass, or the last agent did not finish. Do not hand over yet |

| Result | What you do |
|---|---|
| `stopped: "stop_after=..."` | Read what you wanted to check. Resume with the next stage |
| `stopped: "ICP gate"` | Tell the SDR the tier, the score and the reason. Do not build content. Suggest a re-score date. Code works the tier out from the score: A 75 to 100, B 55 to 74, C under 55. It uses the lower of that and the judge's tier, and returns it as `icp.tier_used` |
| `stopped: "digest"` | Run `python3 engine/digest.py accounts/<slug> --run-date <run_date>` and read the error. Fix the cause. Then start a fresh run with `stop_after: "validate"` and no `resumeFromRunId` |
| `stopped: "synthesis"` | A writer did not finish. Call again with `resumeFromRunId` |
| `stopped: "catch-up"` | V6 did not finish, twice. The dossier is not merged. Call again with `resumeFromRunId`: V6 runs again and keeps the checks it already saved |
| `stopped: "code gates"` | Run `python3 engine/validate.py accounts/<slug>/dossier.json`, fix the dossier per `swarm/briefs/S1-synthesise.md`, then build |
| `pack_status: "ready"` or `"built with gaps"` | Go to step 4 |
| `pack_status: "needs attention"` | Read `accounts/<slug>/out/build_report.json` and `accounts/<slug>/validation/*.json`. Fix the dossier. Run `python3 engine/build.py accounts/<slug>/dossier.json` |

Also read `missing_agents`. If an agent is listed, say in the hand-over what the pack lacks.

The build deletes old outputs first and writes `out/build_report.json`: `validation_passed`, `layout_passed`, `outputs`. A failed build leaves no PDF. It exits with code 2 on a layout failure. Trust that file over any agent's word.

On bad input each command stops with one plain line and exit code 1. No dossier and no pack is written.

| Command | The line | What you do |
|---|---|---|
| `engine/merge_parts.py` | Starts `merge:` or with a part's file name. It names the file and the field: a part that is not valid JSON, a section of the wrong shape, or a digest that was not run | Fix that part, or run `engine/digest.py` first. Merge again. No `dossier.json` was written |
| `engine/validate.py` | `FAIL  cannot read <path>: ...` or `FAIL  dossier is not valid JSON` | Check the path. It must be the `dossier.json` file, not the folder. Nothing was checked |
| `engine/build.py` | `Build refused: cannot read <path>: <reason>. Nothing was built.` | Check the path and build again. No `out/` folder was made |
| `engine/build.py` | `Build refused: the dossier is not valid JSON`, `is not UTF-8 text` or `must be one JSON object` | Old outputs were deleted. `out/build_report.json` says `validation_passed: false`. Repair the dossier, or merge the parts again. Then build |
| `engine/portal_summary.py` | `Refused: no dossier at <path>.` | Check the slug. Build first |

Never edit templates to make one account fit. Shorten the dossier text.

## 4. Look before you hand over

1. Run `SHOTS=1 python3 engine/build.py accounts/<slug>/dossier.json` and view a few page images in `out/shots/`.
2. Read the prospect infographic once as the prospect. If any line would embarrass Sprinklr, fix it and rebuild.
3. Fix the sentence, never the evidence. Records are frozen after the fact-check: code fails a dossier whose record differs from the digest. Rules: `framework/02-evidence-standard.md`.
4. Read the hard stops. A stop marked "not checked" is not clear. Tell the SDR which ones they must check, the CRM first.
5. Never write "as a customer sees it" or "what we saw" before the SDR's own live test covers that point. Write "built from public sources".

## 5. Contact details (only if the SDR asks)

Emails and phones are never revealed by the swarm. If the SDR wants them:
1. Say what it costs first. Check the balance (`Lusha account_usage`).
2. Reveal emails for priority-1 contacts only, with Lusha `prospecting_contact_enrich` using the stored `lusha_id`.
3. Give them to the SDR in chat or push to their sales tool. Do not write them into the dossier or any committed file.

## 5b. When the SDR brings back live-test notes

The SDR's own tests are the only evidence a person saw first-hand. When they share notes ("here is what I saw"):
1. Add one evidence record per test to `dossier.json`. Add records only. Never edit a record that came from the digest. Each new record has id `LT-n`, `evidence_type: first_hand`, `via: sdr_live_test`, `how_checked: live_test`, the channel's public URL as `source_url`, today's date as `source_date` and `retrieved_on`, `verdict: confirmed`, `confidence: medium`, `category: channel`. Record what happened, never a staff name.
   - Add `prospect_safe: true` only when the SDR saw it themselves, on a public channel, as the rules in `framework/08-live-test-rules.md` allow. Without it, no prospect observation may cite the record.
   - Only an `LT-n` record may say `live_test` or `sdr_live_test`. Code fails any other id.
2. Update what the test feeds. Use the test's `feeds` list in `mystery_shop`: set that channel question's `answer`, `basis: observed` and `evidence: ["LT-n"]`.
3. Update the matching channel scores, journey break points and prospect observations. Remove any point the test disproved.
4. Rebuild and re-run the gates. Tell the SDR what changed.
5. A later `engine/merge_parts.py` run keeps the `LT-n` records and puts each answer back on its channel question. It prints what else cited a live test. Put those back by hand: scores, break points, prospect observations.
6. If that merge stops with one plain line, it wrote no dossier. Your live-test records are still in the old `dossier.json`. Fix the part and the field the line names, then merge again.

## 6. Hand over

Send the three files with SendUserFile:
`accounts/<slug>/out/sdr-brief.pdf`, `prospect-infographic.pdf`, `outreach-kit.md`.

Then give this summary, nothing longer:

| Item | Value |
|---|---|
| ICP fit | Tier and score |
| Experience index / AI index | Two numbers and level names. Say "early read" if the cover says so |
| Three ways in | One line each |
| Contact this week | Count and names |
| Value at stake | Low to base, "illustrative" |
| Checked | Facts checked on the page, by two sources, by summary only, not checked; people removed |
| Still to check | The top 3 open questions from the brief. Any hard stop marked "not checked" |
| Live tests | Which tests anyone can run, by id. The rest need someone in the country or a real customer |
| Re-verify by | The date on the cover |
| Your next step | "Open the brief at 'Your play'. Do the five checks before you send." |

The outreach kit lists first lines by contact, with a "When" column. Tell the SDR how to read it:

| "When" says | Meaning |
|---|---|
| Day 1 | Start here. One priority-1 person per team |
| N working days later | A colleague in the same team. Wait, so two people never get a note on the same day |
| After a first reply, or in week two | A priority 2 contact |
| Know the name. Do not contact cold | A priority 3 contact |
| Not in a sequence | A priority-1 contact no sequence names |

## Guardrails

- Never send an email, message or connection request for the SDR. Draft only, and only when asked.
- Never contact the prospect's support channels. Live tests are the SDR's job, as an ordinary member of the public who never mentions Sprinklr. Rules: `framework/08-live-test-rules.md`.
- Never put contact details, or anything from `accounts/`, in git. `.gitignore` enforces this. Do not override it.
- Never present an estimate as a fact. Never claim a Gartner CCaaS Magic Quadrant position. See `framework/07-capability-map.md`.
- The incumbent scorecard and its decision windows are internal. Never show them, or a contract date, to a prospect.
- If a connector is unavailable or out of credits, continue without it and say what is missing.
