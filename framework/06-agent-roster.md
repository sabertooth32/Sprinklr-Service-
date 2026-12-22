# 06 · The swarm — who does what

One account name in. Thirty-one agents. Eight gates. One pack out.

## The flow

```
 SDR types the account name
        │
        ▼
 1 SCOPE          R1 company + board agenda        R4 channel roster + volume
        │                       (both must finish, or the run stops)
        ▼
 2 RESEARCH       First wave, eleven agents, up to eight at a time:
                  R3a, R3b, R3c tool harvest      C1, C2, C3, C4 channel agents
                  R5 customer voice    R6 paper paths    R8 why now    R2 buying centres
                       (too few finished, or no channel agent, or no harvester? STOP)
                  Second wave, only when the whole first wave has ended:
                  R7 AI footprint + R9 people hooks ─► then R3j scorecard judge
        │
        ▼
 3 VALIDATE       V4 ICP judge, alone ──► Tier C or hard stop? STOP. No content.
                  then V1, V2 fact checks    V3 people check    V5 red team
                  then D1 runs the digest (code joins verdicts to findings)
        │
        ▼
 4 SYNTHESISE     S1a account, board, people  +  S1b channels, scorecard, voice
                  then S1c commercial case, outreach, prospect view
                  then V6 catch-up check ─► digest again ─► merge ─► code gates G5, G6
        │
        ▼
 5 BUILD AND QA   B1 runs the build and the layout check
                  Q1, Q2, Q3 read the pack ─► F1 applies fixes and rebuilds
        │
        ▼
 SDR: five human checks, then send
```

The run can stop after stage 1, 2, 3 or 4, so a person can look before the next stage starts.

### Why research runs in two waves

| Agent | Reads | So it starts after |
|---|---|---|
| R7 AI footprint | The four channel files and R8 | The whole first wave |
| R9 People hooks | R2's people list | The whole first wave |
| R3j Scorecard judge | The three harvest files, R7 and R8. The AI inventory in the four channel files | R7 |

- The workflow tells R7 and R3j which input files exist: `INPUTS PRESENT THIS RUN` and `MISSING INPUT THIS RUN`. Neither waits for a file.
- Each writes the list it saw into its file as `inputs_seen`. On a later pass it redoes its merge when the list has changed.
- The agents are always called in the same order. A resumed run then replays the finished ones from its cache.

### When the run stops by itself

| Stop | When |
|---|---|
| Error: an agent "did not finish" | R1, R4, V3, V4 or V5 died twice |
| Error: "Too few research agents finished" | More than 6 of the 14 are missing, or none of C1 to C4, or none of R3a to R3c |
| `stopped: "ICP gate"` | Tier C or a hard stop. Code works the tier out from the score and uses the lower of that and the judge's tier |
| `stopped: "digest"`, `"synthesis"`, `"catch-up"`, `"code gates"` | The digest failed, a writer or V6 did not finish, or the merged dossier fails the code gates |

A full run ends with `pack_status`: `ready`, `built with gaps` or `needs attention`, and `missing_agents`.

## The roster

"Search cap" is the most web searches the agent may run. A dash means it does not search.

### Research

| Agent | Answers | Main sources | Search cap |
|---|---|---|---|
| R1 Company | Is this our ICP? What does the board track? | Annual report, results, an uploaded file if the SDR has one | 14 |
| R4 Channels and volume | Which channels exist? How many contacts? Writes the channel roster | Contact pages, disclosures, traffic data | 12 |
| R3a Stack: voice | Which tools run telephony, workforce and quality? | Dated releases, job adverts, tenders, tool reviews | 10 |
| R3b Stack: CRM and AI | Which tools run cases, chat, bots and knowledge? | The same | 10 |
| R3c Stack: social and feedback | Which tools run social care, surveys and outsourcing? | The same | 10 |
| R3j Incumbent scorecard | How sure are we of each tool? Since when? When might they decide? What does the SDR do? | The three harvest files, R7, R8, the AI inventory in the channel files and the Sprinklr facts file. It judges. It does not search | — |
| C1 Channel: voice | The ten questions and the AI for phone channels | Help pages, the public phone-menu page, reviews, forums | 14 |
| C2 Channel: assistant and messaging | The same, for assistants, chat and messaging | Assistant help pages, app stores, reviews | 14 |
| C3 Channel: social and complaints | The same, for social care and public complaints | Public reply threads, complaint boards, regulator data | 14 |
| C4 Channel: help, forms, email | The same, for the help centre, forms, email and branches | Help centre, forms, community forums | 14 |
| R5 Voice of customer | What do customers praise and complain about, across channels? | App stores, review sites, regulators, ombudsman data | 16 |
| R6 Paper paths | What route does the brand's own help content send a customer down? Writes the live-test script | Public help content | 8 |
| R7 AI footprint | How is AI governed? Built or bought? Merges the AI the channel agents found | Press, executive talks, the four channel files, R8 | 10 |
| R8 Why now | Why this quarter? Which dates are ahead? | News, regulator notices, hiring signals, vendor notices | 12 |
| R2 Buying centres | Who owns service decisions? | Contact-data connector, leadership pages, press | 8 |
| R9 People hooks | What has each person said? What is a true first line? | Interviews, talks, bylines, public posts | 12 |

### Validate

| Agent | Gate | Stance | Search cap |
|---|---|---|---|
| V4 ICP judge | G3 | Scores from evidence only. Runs first. Can stop the run | — |
| V1 Fact check: company and channels | G1 | Tries to break each claim. Opens the page first. Checks numbers blind | 22 |
| V2 Fact check: tools and AI | G1 | The same. Also re-works every scorecard date, window and name | 22 |
| V3 People check | G2 | Is each person still in role? Are quotes and openers true? | 22 |
| V5 Red team | G4 | Reads as the prospect's service head and their lawyer | 8 |
| V6 Catch-up check | G1 | Re-checks only the evidence the written pack cites. Then re-runs the code gates | 14 |

### Digest, synthesise, build, QA

| Agent | Does | Search cap |
|---|---|---|
| D1 Digest | Runs `engine/digest.py` once. Returns the counts | — |
| S1a Account and people | Writes snapshot, ICP, why now, board agenda, contacts | — |
| S1b Experience | Writes channels with the ten questions and AI inventory, the incumbent scorecard, voice of customer, journey and paper paths | — |
| S1c Commercial and content | Writes entry points, business case, outreach, the prospect view | — |
| B1 Build | Runs `engine/build.py`. Shortens dossier text only when the layout check fails | — |
| Q1 Completeness | Checklist, and a 15-fact trace to evidence | — |
| Q2 Plain English | Can a junior SDR act on it today? | — |
| Q3 Prospect lens | Reads as the prospect. Re-checks the evidence behind the prospect view. Rejects flattery openers | 3 |
| F1 Editor | Applies the QA fixes and rebuilds | — |

## Model and effort per agent

The workflow sets a model and an effort level for every agent. "Inherit" means the agent uses the model of the session that runs the workflow. Run that session on the top model.

The table gives each agent's tier: strong, mid or small. The real model names are in the `MODEL` map in `.claude/workflows/account-radar.js`.

| Agent | Model | Effort | Why |
|---|---|---|---|
| R1 Company and board | strong | high | Board numbers must be right |
| R2 Buying centres | mid | medium | The connector does the lifting. V3 re-checks every name |
| R3a, R3b, R3c Harvest | mid | medium | Search and extract, with capped query lists |
| R3j Scorecard judge | inherit | high | Dating, the window and the comparison need judgement |
| R4 Channels and volume | mid | medium | A roster and arithmetic |
| R5 Voice of customer | strong | medium | Customer pain is the point of the pack |
| C1 to C4 Channel agents | strong | medium | Channel depth is the first objective |
| R6 Paper paths | mid | medium | It reads help content |
| R7 AI governance and merge | strong | high | AI claims are an owner priority and embarrass most when wrong |
| R8 Why now | mid | medium | Dated news extraction |
| R9 People hooks | mid | medium | Search plus short copy. Covered by V3 |
| V1 Fact check | mid | medium | Read and compare |
| V2 Fact check: tools and AI | strong | high | It decides the scorecard |
| V3 People check | strong | high | One wrong name is the costliest error |
| V4 ICP judge | mid | medium | Rubric scoring, no search |
| V5 Red team | inherit | high | Never cheaper. It protects the brand |
| D1 Digest | small | low | It runs one command |
| S1a Account and people | strong | high | Careful transfer, plus the board links |
| S1b Experience | inherit | high | It drives the scores, the cards and the scorecard |
| S1c Commercial and content | inherit | high | It writes what the customer reads |
| V6 Catch-up | mid | medium | A narrow list of records to open |
| B1 Build | mid | low | Code does the work |
| Q1 Completeness | mid | medium | A checklist and a trace |
| Q2 Plain English | mid | low | A reading check |
| Q3 Prospect lens | inherit | high | The last adversarial read |
| F1 Editor | strong | medium | Careful edits, no new facts |

### How we chose

| Kind of work | Model | Reason |
|---|---|---|
| Search and extract. Mechanical steps | Cheaper tiers: mid, or small for one command | The work is narrow. A later agent checks it |
| People checks, the red team, scoring, and what the customer reads | The strong tier, or the session's own model | One error here costs a conversation, or the brand's name |

- The model map lives in `.claude/workflows/account-radar.js`. The brief prints the models used on its validation page.
- These choices are a starting point. They are not yet measured. Change one tier at a time, and compare the validators' verdicts on the same findings.
- Effort is set for every agent. Research goes deep within its search cap. Validators check only what their brief lists. Writers, the builder and QA do not search unless their brief says so.

## Design rules

1. **Agents write files, not chat.** Each agent saves one JSON file. The next agent reads it.
2. **Briefs are plain text.** Change a brief in `swarm/briefs/` and the next run follows it. No code change.
3. **Validators did not do the research.** A separate agent, a separate search. A validator's verdict on its own finding is ignored.
4. **Code decides what code can decide.** Maths, freshness, how a fact was checked, layout and content rules are scripts, not opinions.
5. **Re-runs are cheap.** An agent skips the work when its file is complete for this run date and account. A file that stopped half way is picked up, not trusted. R7, R3j and V6 also check that their inputs have not changed.
6. **Agents read. Humans talk.** Agents never contact the prospect. Live tests are the SDR's job.
7. **Honest labels.** A search summary is never called first-hand. "Not checked" is never called "unverified".
8. **Five agents cannot be skipped.** If R1, R4, V3, V4 or V5 does not finish, the run stops. It also stops when the research is too thin to build on.
