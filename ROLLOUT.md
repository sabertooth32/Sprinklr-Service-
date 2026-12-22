# Rollout guide — for the sales leader

How to take Account Radar from pilot to a tool your SDRs use every week.

## Where you are

```
 ✅ Built        ✅ Piloted          ✅ Version 2        ⬜ Set up           ⬜ Team pilot        ⬜ Rolled out
 Tool + docs     The pilot account   Deeper, honest      Your actions        2–3 SDRs, 2 weeks    All APJI SDRs
                 + a second pilot    labels              below
```

## What changed in version 2

| Topic | Before | Now |
|---|---|---|
| Channel depth | One score per box. Notes were lost in the PDF | A card per channel, with ten questions and the AI it uses |
| Tools they use today | A list with no dates | A scorecard: grade, since when, versus Sprinklr, decision window, play |
| Board link | None | A map from board problems to customer service |
| Customer pain | Collected, but had no page | A "What customers say" page |
| Customer steps | Lost after research | Paper paths, step by step |
| "Checked" | "Confirmed" could mean two search summaries agreed | Five honest labels, from "page" to "not checked" |
| Prospect page | A score could rest on thin proof | A number appears only when the proof is strong |
| Vendor names and contract talk in messages | Not checked by code | Code blocks them. A tool is named only if the scorecard allows it |
| Weak-fit stop | After all the checkers ran | Before the other checkers run |
| AI models | The same model for every agent | A model per job. Savings are estimates until measured |
| Old packs | No expiry | A "Re-verify by" date on the cover |
| Tests of the gates | None | `python3 tests/test_gates.py` |

## What you still need to do

Only you can do these. Start at the top.

| # | Action | Why | Where |
|---|---|---|---|
| 1 | **Make this repository private** | It is public today. Copies made earlier cannot be recalled | GitHub → Settings |
| 2 | **Open network access** for the hosts listed below | Agents can then read pages, not just search summaries | Cloud environment menu → Edit → Network access |
| 3 | **Connect Sprinklr's own G2 seller account** | It should give buyer intent and review data. The current login gives neither | Ask Sprinklr marketing, then claude.ai connector settings |
| 4 | **Supply internal battlecards** | They give a source for the versus-Sprinklr marks. No source means "unknown" | Ask product marketing. Do not put them in a public repository |
| 5 | **Supply the brand font** | PDFs use the Inter font until you add Proxima Nova | Brand team → `engine/theme/brand/fonts/` (git-ignored) |
| 6 | **Name an in-market colleague for phone tests** | Some numbers work only inside the country | One person per market |
| 7 | **Check the scheduled task** | It needs the connectors attached and must run on the top model | The task's settings in Claude |

### The kinds of hosts to allow

Set these up once per market. Use exact host names.

| Kind of host | What agents read there |
|---|---|
| The brand's help pages | How each channel works |
| The brand's newsroom and investor pages | Board numbers, strategy, launches |
| The stock exchange's announcements page | Results and annual reports |
| Regulators and ombudsmen | Complaint numbers and new rules |
| App-store pages | Ratings and support complaints |

**Cannot open access yet?** Put the annual report PDF in `accounts/<slug>/inputs/`. Agents read it first.

### Also worth doing

| Action | Why | Who |
|---|---|---|
| Check the CRM before each run | Is there an open deal, an owner or an existing Sprinklr product? | SDR |
| Review the Sprinklr facts each quarter | Names and proof points came from public pages | Product marketing → `framework/data/sprinklr-service-facts.json` |
| Review the business-case rates | They are planning assumptions with US and UK benchmarks | Value team → `engine/value_defaults.json` |
| Ask for a short outreach note per market | Consent and calling rules differ by country | Sprinklr legal |
| Pilot another industry | A telco or retailer will test the tool differently from a bank | You |

## How an SDR uses it

| Step | The SDR does | Time |
|---|---|---|
| 1 | Checks the CRM, then opens Claude Code on the web and picks this repository | 2 min |
| 2 | Types `/account-radar <company>` | 1 min |
| 3 | Keeps working. Claude says when the pack is ready | About 3 hours, in the background |
| 4 | Reads Your play, the scorecard and the channel cards first | 15 min |
| 5 | Runs the customer's-eye tests as "Alex" | 20 min |
| 6 | Tells Claude what they saw: "here are my live-test notes for <company>" | 5 min |
| 7 | Does the five pre-send checks, then sends message 1 with the infographic | 10 min |
| 8 | Follows the 10-day play. Hands a booked meeting to the AE with the brief | Ongoing |

`START-HERE.md` is the SDR's 3-minute guide. Give them that page first.

### What an SDR can ask in plain words

| Need | Type this |
|---|---|
| Understand a page | `explain the scorecard for Northstar Pacific Bank in simple words` |
| Change a message | `rewrite email 1 for a Head of Digital, shorter` |
| Add what they saw | `here are my live-test notes for Northstar Pacific Bank: ...` |
| Refresh an old pack | `refresh the pack for Northstar Pacific Bank` |
| Get contact details | `reveal emails for my priority-1 contacts at Northstar Pacific Bank` |
| Save drafts | `save sequence 1 as Gmail drafts` (drafts only, never sent) |

## What each SDR needs

| Need | Who sets it up | Note |
|---|---|---|
| A Claude seat with Claude Code on the web | Your Claude admin | Confirm seats and usage limits |
| Access to this GitHub repository | You | Add each SDR as a collaborator |
| Their own connectors: Lusha first, then Gmail | Each SDR, in claude.ai settings | Credits come from the SDR's own Lusha licence |
| A cloud environment with web access | You, once | See action 2 above |
| The live-test rules | You, in a 30-minute kick-off | `framework/08-live-test-rules.md` |

SDRs without Claude Code can use the portal page. Invite them from its Share menu.

### Teach these three rules in the kick-off

| Rule | Why |
|---|---|
| Never state a guessed vendor as fact. Ask | A wrong guess ends trust in one line |
| Never mention a contract or renewal date to a prospect | Our dates are estimates, and it feels intrusive |
| Board lines marked "know only" are not to be said | The proof is not strong enough to say aloud |

## Measure the pilot

Run it with 2–3 SDRs, 5 accounts each, for 2 weeks.

```
 MESSAGES SENT  ──►  REPLIES  ──►  MEETINGS BOOKED
                       ▲
                       └── which opener earned the reply?
```

| Measure | How to count it | Good sign |
|---|---|---|
| **Reply rate** | Replies ÷ people contacted. Leave out auto-replies | Higher than the SDR's usual cold outreach |
| **Meetings** | Meetings booked per 10 accounts | Higher than usual |
| **Which opener** | Note the opener used for each reply | One or two openers stand out |
| Prep time | The SDR's own time per account | About 1 hour |
| Facts corrected | Facts the SDR found to be wrong | Falling run by run |
| Complaints from any brand | Every one counts | Zero |

Ask each SDR to keep one row per person contacted:

| Account | Role | Opener used | Sent on | Replied? | Meeting? |
|---|---|---|---|---|---|
| Northstar Pacific Bank | Head of Digital | Hand-over from chat to a person | 1 June | Yes | No |

*Example row only. Keep the real sheet outside this repository.* Ten accounts show a hint, not proof. Keep counting before you change the messages.

## Rules that protect Sprinklr

| Rule | Where it is enforced |
|---|---|
| Agents never contact a brand | Agent briefs |
| Live tests are run by a person, as an ordinary customer, never as Sprinklr | The brief and the test script |
| No false claims, identity checks, forms or call recording in a test | `framework/08-live-test-rules.md` |
| Nothing is sent for the SDR. Drafts only | The command's guardrails |
| Prospect content carries only checked, dated facts. No guesses | Code: `digest.py`, `validate.py` |
| No contract or renewal talk in messages | Code: `validate.py` |
| A weak-fit account gets no content | The ICP gate |
| Local marketing and privacy rules are followed | The SDR, with your legal team's guidance |

## Know what a run costs

| Item | What to expect |
|---|---|
| Time | Plan for about 3 hours per account. Version 2 is not timed yet |
| Agents | About 31 per account. Use it for top-tier logos, not every lead |
| Models | Cheaper models do the simpler jobs. The saving is an estimate until measured |
| Web search | A shared allowance. Each agent has a limit |
| Lusha | About 40 credits per account in the pilot. Email reveals are extra and only on request |

After the first version 2 run, write down the real time and plan usage. Use those numbers to plan the team pilot.

## When something needs changing

| You want to | Say to Claude |
|---|---|
| Change who we target or how fit is scored | `update the ICP scorecard: ...` |
| Add an industry question to the research | `add to the voice channel brief: ...` |
| Change the look | `update the theme: ...` |
| Add a new page to the brief | `add a page to the SDR brief that shows ...` |
| See what changed | `summarise the last 5 changes to this repo` |
