# Account Radar — Sprinklr Service pipeline tool for APJI SDRs

**Type one account name. Get a checked, ready-to-use account pack.**

| You are | Read |
|---|---|
| An SDR, new here | [START-HERE.md](START-HERE.md). It takes 3 minutes |
| Leading the team | [ROLLOUT.md](ROLLOUT.md) |
| Curious how it works | This page |

```
/account-radar Northstar Pacific Bank
```

| You give | You get | Time |
|---|---|---|
| A company name | SDR brief (PDF) · Prospect infographic (PDF, 2 pages) · Outreach kit (copy and paste) | Plan for about 3 hours, in the background. Version 2 is not timed yet |

Northstar Pacific Bank is fictional. It is the only account stored in this repository.

---

## The journey of one run

```mermaid
flowchart LR
  A["1 Scope<br/>company, board,<br/>list of channels"] --> B["2 Research<br/>people, tools,<br/>channels, customers"]
  B --> C{"3 Validate<br/>good fit?"}
  C -- "No" --> X["Stop.<br/>No content"]
  C -- "Yes" --> D["4 Digest<br/>code joins facts<br/>and checks"]
  D --> E["5 Synthesise<br/>write the pack"]
  E --> F["6 Catch-up check<br/>re-check weak facts<br/>the pack uses"]
  F --> G["7 Build and QA<br/>make PDFs,<br/>read them again"]
  G --> H["8 You<br/>check, then send"]
```

| Step | In plain words | Who does it |
|---|---|---|
| Scope | What is this company? What does its board care about? Which support channels exist? | 2 agents |
| Research | Go deep on people, tools, each channel, customer voice, AI and timing. Eleven agents run first. Three more (AI, people hooks, the scorecard judge) run when those have ended | 14 agents |
| Validate | Judge the fit first. Then check facts, check people and look for risky claims | 5 agents |
| Digest | Join every fact to its check result | 1 small agent runs the code |
| Synthesise | Write the brief, the prospect view and the messages | 3 agents |
| Catch-up check | Re-check weak facts that contacts, messages or the infographic rely on | 1 agent |
| Build and QA | Make the PDFs. Three reviewers read them. One editor fixes them | 5 agents |

A weak-fit account stops at Validate. No pages or messages are written for it.

| The run also stops when | What to do |
|---|---|
| Research is too thin: more than 6 of 14 agents missing, or no channel agent, or no tool-research agent | Run it again. Finished agents are not repeated |
| A must-have agent did not finish: company, channel list, people check, fit judge, red team | The same |
| The catch-up check did not finish | The same. Nothing is built from unchecked facts |

A finished run says `ready`, `built with gaps` or `needs attention`, and names any agent that did not report.

## What the pack contains

### SDR brief: internal, never forward it

| Page | What it answers | Who uses it |
|---|---|---|
| Account in one page | Who are they? Do they fit? What are the three ways in? | SDR, manager |
| Your play | What do I do each day for 10 days? | SDR |
| Why now | What changed, and when? | SDR |
| **Board agenda map** (new) | Which board problem can better service help? | SDR, AE |
| Buying centres and contacts | Who decides? What is a true first line for each person? | SDR |
| Channels and volume | Which channels exist? How busy are they? | SDR, AE |
| **Incumbent scorecard** (new) | What do they use today? How sure are we? Where can we play? | SDR, AE, solutions consultant |
| Journey map | Where does the customer's journey break? | SDR |
| Maturity heatmaps | How good do service and AI look from outside? | SDR, AE |
| **Channel cards** (new) | What is it like to use each channel? What does its AI do? | SDR, solutions consultant |
| **What customers say** (new) | What do customers praise and complain about? | SDR |
| **Paper paths** (new) | What steps does a customer follow, on paper? | SDR |
| Gap to capability | Which Sprinklr capability fits each gap? | SDR, AE |
| Business case | What might better service be worth? | AE |
| Outreach sequences | What do I write and say? | SDR |
| Customer's-eye tests | What should I try myself? | SDR |
| Discovery and objections | What do I ask? What will they push back on? | SDR, AE |
| How this brief was checked | How far can I trust it? | SDR, manager |
| Still to check, and evidence log | What is open? Where did each fact come from? | SDR |

A new page appears only when research found something to put on it.

### The other two files

| File | For | Rule |
|---|---|---|
| Prospect infographic | The prospect | No people, no vendor names, no guesses. A score appears only when the proof is strong enough |
| Outreach kit | The SDR, to copy and paste | Drafts only. Nothing is ever sent for you. An opener table says who to contact and when |

Open `sdr-brief.html` in a browser for the same brief with navigation and copy buttons.

---

## How to read the incumbent scorecard

An **incumbent** is a tool they use today. One row is one layer of their service setup, such as voice or chat.

```
 LAYER   │ TOOL AND GRADE │ SINCE / LAST SEEN │ VERSUS SPRINKLR │ DECISION WINDOW │ PLAY
 Voice   │ Vendor X · B   │ 2022 / 2026       │ 7 small marks   │ Unknown. Ask.   │ Sit beside
           how sure?         is it still true?   where do we win?  when might it     what do we do?
                                                                   be reviewed?
```

*Vendor X is a made-up example.*

**1. The grade: how sure are we?**

| Grade | The proof | You may |
|---|---|---|
| **A** | The brand or the vendor said so. Dated, within 24 months | Treat as confirmed |
| **B** | A credible third party said so. Dated | Treat as likely |
| **C** | Job adverts, staff profiles or a technology database | Ask. Do not tell |
| **D** | One weak or old signal | Ask. Do not tell |

"Possibly X" means a guess with some evidence. Never say it as a fact.

**2. Versus Sprinklr: seven marks**

| We compare | In plain words |
|---|---|
| One desk | Are voice, digital and social in one agent screen? |
| AI self-service | Can AI finish a customer's request? |
| Agent assist | Does AI help the agent during a conversation? |
| Quality and analytics | Is every conversation checked for quality and insight? |
| Social and messaging | Are social and messaging channels covered well? |
| AI governance | Can they test and control the AI? |
| Speed to change | Can the team change things without code? |

Each mark says **ahead**, **level**, **behind** or **unknown**. The legend on the page explains each sign. No source means "unknown".

**3. The estimated decision window: when might they review it?**

| You see | It means |
|---|---|
| A range, such as 2027-Q3 to 2028-Q1 | A public source gives a contract term, or the vendor gives an end-of-support date. The tool is grade A or B |
| "End date unknown. Ask." | No public date exists. We do not guess |

It is an estimate. It is not a contract end date. **Never mention it to a prospect.**

**4. The play: what do we do about this tool?**

| Play | Meaning |
|---|---|
| Displace | Aim to replace it |
| Sit beside | Work next to it. Cover what it does not |
| Nurture | Not yet. Stay in touch |
| Leave alone | Do not raise it |

**5. The say rule: what may you say?**

| Rule | What you do |
|---|---|
| May name | You may name the tool. Needs grade A or B |
| Ask only | Use the ask line on the card. Do not name a guess |
| Never raise | Keep it to yourself |

## How to read the board agenda map

It links what the board worries about to what customer service can change.

```
 BOARD PROBLEM  ──►  NUMBER THE BOARD TRACKS  ──►  HOW SERVICE MOVES IT  ──►  WHAT YOU DO WITH IT
```

| Mark | What you do |
|---|---|
| **Say** | You may use it. We read the source document itself |
| **Ask** | Turn it into a question |
| **Know only** | Keep it in your head. Do not say it |

The links are our own thinking. The company did not say them. A private or state-owned company may have no board page.

## How to read a channel card

A channel card shows one support channel through a customer's eyes. Each card answers ten questions.

| # | Question |
|---|---|
| 1 | How does a customer get in? |
| 2 | What meets them first? |
| 3 | Where and how do they prove who they are? |
| 4 | How long until a useful answer? |
| 5 | Which common requests can be finished here? |
| 6 | Which requests are sent elsewhere? |
| 7 | How do they reach a person? |
| 8 | Does what they already said carry over? |
| 9 | What do they get afterwards? |
| 10 | What goes wrong here in public view? |

| Also on the card | Why it helps |
|---|---|
| The AI in this channel | What it is, who built it, what it finishes and when it hands over |
| Top complaints | The pain, in short |
| "How to see it" | Each blank answer names a live test or a question for you |
| Maturity notes | The reason behind each score |

**Early read** on the cover means the biggest channels are still thinly answered. Run live tests before you lean on the scores.

---

## What "checked" now means

Every fact carries a label. The label says how it was checked.

| Label | What happened | How far to trust it | Can the prospect see it? |
|---|---|---|---|
| **Page** | A checker opened the page and read it | High | Yes, if it passes the other rules |
| **Two sources** | A checker found it on a second, separate website | Good | Yes, if it passes the other rules |
| **Live test** | The SDR saw it as an ordinary customer | Good, for that one day | Yes, if it passes the other rules |
| **Summary only** | A checker saw only a search summary of the same source | Medium at best | Never |
| **Not checked** | No checker looked at it | Low. Check it yourself | Never |

The other rules: not a guess, not low confidence, recent, dated to the month, and not blocked by the red team. The **red team** is an agent that hunts for risky claims.

## Eight gates before anything is sent

| Gate | By | Stops |
|---|---|---|
| G1 Facts | 2 fact-check agents, plus the catch-up check | Wrong, old or weakly checked claims |
| G2 People | People-check agent | Contacts who moved or left |
| G3 ICP | Fit judge. Runs first | Weak-fit accounts |
| G4 Red team | Red-team agent | Overclaims, unfair or risky wording |
| G5 Dossier | `validate.py` | Missing sources, bad maths, wrong dates, unproven decision windows |
| G6 Content rules | `validate.py` | Guesses, people, vendor names or contract talk in the wrong place |
| G7 Content QA | 3 reviewers, 1 editor and the layout check | Gaps, unclear words, clipped pages |
| G8 Human | The SDR, 5 minutes | Anything that changed since the run |

If no G7 result is recorded, the validation page prints "G7 not run".

**ICP** means ideal customer profile: how well the company fits us. The **dossier** is the data file behind the pack.

## Two maturity indexes

| Index | Scores each channel on | Levels |
|---|---|---|
| **Experience** | Access · Speed · Resolution · Continuity · Personal | Fragmented → Functional → Connected → Orchestrated → Predictive |
| **AI** | Self-service AI · Agent assist · Smart routing · Insight and quality · Trust and control | No AI → Rule-based → Assisted → Generative → Agentic → Autonomous |

Anything we cannot see from outside stays blank. It becomes a question to ask. A channel with too few scores is marked "partial".

## Business case

| Item | How it works |
|---|---|
| Five levers, in order | AI resolution · fewer repeat contacts · voice to messaging · faster handling · automated quality |
| Three scenarios | Low, base and high. If a manager asks for one, use **low** |
| Inputs | Each one is labelled disclosed, benchmark or estimate |
| Currency | US$ benchmarks, not the account's own costs |
| In outreach | Never write the number in a message. Only the infographic shows the range, marked illustrative |

Rates live in `engine/value_defaults.json`.

---

## Which AI model does which job

A stronger model costs more. We pay for it only where a mistake would hurt.

| Model level | Agents | Plain reason |
|---|---|---|
| **Top** (the model your session uses) | Scorecard judge · red team · experience writer · content writer · prospect-lens reader | Hard judgement, or words a customer may read |
| **Strong** | Company and board · voice of customer · four channel agents · AI review · tech fact check · people check · account writer · final editor | A wrong number or name is costly |
| **Mid** | Buying centres · three tool-research agents · channel list · customer paths · why now · people hooks · company fact check · fit judge · catch-up check · builder · two reviewers | Clear tasks that a later step checks |
| **Small** | Digest | It runs one command |

The full map is in `.claude/workflows/account-radar.js`. Each brief prints the models it used.

> **Honest note:** we expect this mix to cost less. That is an estimate until real runs are measured.

## Honest limits

| Limit | What it means for you |
|---|---|
| **Search summaries** | Agents often cannot open web pages here. They then read search summaries, and the label says so |
| **No G2 data on this account** | The connected G2 login gave no Sprinklr product or buyer-intent data. Public review pages are found by search only |
| **Contract dates** | We show an estimate only when a term or end-of-support date is public. Otherwise it says "unknown" |
| **Live tests need the SDR** | Agents never contact a brand. Some tests need a local phone or a real customer |
| **Outside-in only** | Scores and volumes are estimates from public evidence. They are not the company's own data |
| **Packs age** | The cover shows a "Re-verify by" date. After it, refresh the pack |
| **Review ratings** | They show how a tool fares with its users. They never prove who uses it |

## What the pilots taught us

| Finding | What changed in the tool |
|---|---|
| Agents ran out of the shared web-search allowance | Each agent now has a search limit |
| No page of the pilot account could be opened | Facts now say how they were checked. Summaries never reach the prospect |
| "Confirmed" often meant only that a second summary agreed | The new labels separate the two |
| Few maturity scores were visible from outside | Channel agents now ask ten fixed questions. Blanks become live tests |
| The tool page had no dates or comparison | The incumbent scorecard replaced it |
| Nothing linked service gaps to the board | The board agenda map was added |

---

## Connectors

| Connector | Used for |
|---|---|
| Web search | Research and separate re-checks |
| Lusha | Buying group, titles and current employer. Email reveal only when the SDR asks |
| Semrush · LunarCrush | Rough signs of channel volume |
| Alpha Vantage | Listed-company numbers. Coverage is thin for many APJI companies |
| Gmail | Optional. Saves drafts. Never sends |

A missing connector never blocks a run. The brief lists which ones were reached.

**No web access?** Put the annual report PDF in `accounts/<slug>/inputs/` before the run. Agents read it first. That folder is git-ignored.

## Run it

| To do this | Use |
|---|---|
| Full run | `/account-radar <company>` in Claude Code or Cowork, opened on this repo |
| Rebuild a pack | `python3 engine/build.py accounts/<slug>/dossier.json`. It deletes the old files first. A failed build leaves no PDF. `out/build_report.json` says what passed |
| Check a dossier | `python3 engine/validate.py accounts/<slug>/dossier.json` |
| Run every test | `python3 tests/test_gates.py`. Gate, digest and page tests, 323 in all. About one minute |
| Run one set | `python3 tests/test_digest.py` (digest and merge) or `python3 tests/test_pages.py` (pages and layout) |
| Try the sample | `NO_BRAND_ASSETS=1 python3 engine/build.py accounts/_sample/dossier.json` |

Needs: Python 3 with `jinja2` and `jsonschema`, Node with Playwright and Chromium. Without Node and Chromium, the layout tests are skipped.

## Change it without code

| To change | Edit |
|---|---|
| What an agent looks for | `swarm/briefs/<agent>.md` |
| Who we sell to, how we score fit | `framework/01-icp.md` |
| What counts as proof | `framework/02-evidence-standard.md` |
| Maturity rubrics and the ten questions | `framework/03-maturity-models.md` |
| Business-case rates and unit costs | `engine/value_defaults.json` |
| Sprinklr capabilities and proof points | `framework/data/sprinklr-service-facts.json` |
| Colours, font, logo | `engine/theme/sprinklr.json`. Logo and font files go in `engine/theme/brand/` |

## Privacy and brand

| Topic | Rule |
|---|---|
| Real accounts | Never in git. Real account folders are git-ignored |
| This repository | It is public until the owner changes it. Use only the fictional sample in examples |
| Logo and fonts | Git-ignored. Without them, packs use a text wordmark and the Inter font |
| Outreach | Follow local marketing and privacy rules in each country |

## The SDR portal: no Claude Code needed

SDRs type an account name on a private web page. A background runner builds the pack.

| Piece | Where | What it does |
|---|---|---|
| Portal page | `web/portal/portal.html`, published as a private Claude artifact | Request form, live status, pack files, next steps, live-test notes |
| Queue | The page's own database, collection `requests` | One row per request |
| Runner | `.claude/skills/portal-runner/SKILL.md`, started by an hourly scheduled task | Takes the oldest request, runs the steps, uploads the files |
| Access | The page's Share menu | Invite people by email. Only invited people can open it |
| Prototype | `web/prototype/index.html` | A clickable mock with sample data |
