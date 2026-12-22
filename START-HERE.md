# Start here — Account Radar in plain words

New to this? Read this page only. It takes 3 minutes.

## What this is

A helper that researches one company for you. It hands you a sales pack for Sprinklr Service.

| You do | The helper does |
|---|---|
| Type a company name | Researches the company, its support channels, its tools and its people |
| Keep working while it runs | Checks facts and labels how each one was checked |
| Read the brief | Builds your brief, a visual for the prospect, and draft messages |
| Do 5 quick checks, then send | Nothing. It never contacts anyone for you |

## The five steps

```
 ① Open        ② Type                 ③ Wait            ④ Read             ⑤ Check and send
 Claude on  →  /account-radar      →  Keep working   →  Your play       →  Five checks
 this repo     Company Name           It tells you      Scorecard          Then send message 1
                                      when done         Channel cards
```

| Step | What you do | What you should see |
|---|---|---|
| 1 | Open Claude Code (web or desktop) and choose this repository | A chat box |
| 2 | Type `/account-radar` and the company name. Example: `/account-radar Northstar Pacific Bank` | "Workflow launched in background" |
| 3 | Wait. Plan for about 3 hours. You can close the tab and come back | A message: pack ready, with three files |
| 4 | Open **sdr-brief.pdf**. Read the three places below first | What to do, what they use today, where customers struggle |
| 5 | Do the five checks on the "Your play" page. Close the open boxes it points to. Then send the Day 1 message as the sequence says | Your first touch is out |

Use a portal link instead? Type the company name there. Steps 3 to 5 are the same.

| When you write to two people in one team | Do this |
|---|---|
| Timing | Start the second person at least 3 working days after the first |
| Priority 2 contacts | Write after a first reply, or in week two |
| Priority 3 contacts | Know the name. Do not contact cold |
| Wording, same sequence | The second person gets their own opener and the ask only |
| Wording, another sequence | The second person gets that sequence's messages |

## Where to look first

| Order | Page | Look for | Time |
|---|---|---|---|
| 1 | **Your play** | What to do today, and the five checks | 3 min |
| 2 | **Incumbent scorecard** | The tools they use, the grade, the play and your ask line | 5 min |
| 3 | **Channel cards** | How each channel feels to a customer, and what its AI does | 5 min |
| Then | Board agenda map | Which board problem you may raise | 2 min |

### Read a scorecard row in four looks

```
 GRADE              WINDOW                PLAY                   ASK LINE
 How sure are we?   When might they       Replace, sit beside,   The question
 A best, D weakest  review it? Estimate   wait or leave alone    you can use
```

| You see | You do |
|---|---|
| Grade A or B | Read the say rule before you name the tool |
| Grade C or D, or "Possibly X" | Ask what they use. Do not name X |
| "End date unknown. Ask." | Ask how they review their tools. Do not guess a date |

## Three rules you must not break

| # | Rule | Say this instead |
|---|---|---|
| 1 | **Never state a guessed vendor as fact. Ask** | "What do your agents use for calls and chat today?" |
| 2 | **Never mention a contract or renewal date to a prospect** | "How do you decide when to review your service tools?" |
| 3 | **Board lines marked "know only" are not to be said** | Use a line marked "say" or "ask" |

## The three files you get

| File | Who it is for | Use it to |
|---|---|---|
| `sdr-brief.pdf` | Internal only. Never send it to a prospect | Understand the account and know what to do each day |
| `prospect-infographic.pdf` | The prospect | Attach to your first email |
| `outreach-kit.md` | You | Copy and paste emails, LinkedIn notes and call openers. The "When" column says who goes first |

## How far can you trust a fact?

| Label | Meaning | You |
|---|---|---|
| Page | A checker read the page itself | Can use it |
| Two sources | Two separate websites agree | Can use it |
| Live test | You saw it yourself | Can use it as "what a customer sees" |
| Summary only | We saw only a search summary | Open the source before you use it |
| Not checked | Nobody checked it | Do not use it until you have |

You still open the source of every fact you use. It is one of the five checks.

## Words you will meet

| Word | Meaning |
|---|---|
| ICP | Ideal customer profile. A score out of 100 for how well the company fits us |
| Tier A / B / C | A = go now. B = light touch. C = stop |
| Buying centre | A department that has a say in the purchase |
| Incumbent | A tool or vendor they use today |
| Scorecard | The page that compares those tools with Sprinklr |
| Decision window | Our estimate of when they may review a tool. Internal only |
| Channel card | A close look at one support channel |
| Paper path | The steps a customer follows, based on public pages |
| Break point | A moment where the customer's journey goes wrong |
| Experience index / AI index | Two scores out of 100 for how their service and AI look from outside |
| Early read | We could not see enough yet. Treat the scores with care |
| Outside-in | Built only from public information. An estimate, not their internal data |
| Value at stake | A careful estimate of yearly savings. Always say "illustrative" |

## Live tests: you are "Alex", an ordinary customer

Before you send, try the company's support yourself for a few minutes. Many blank answers on the channel cards can be filled only this way.

| Do | Never |
|---|---|
| Act as a normal member of the public | Say you are from Sprinklr, or mention sales or research |
| Give a first name only if asked: "Alex" | Give a full fake identity or pass an ID check |
| Ask general questions: "How do I…?", "What should I do if…?" | Claim an account, a transaction or a complaint you do not have |
| Use your personal email and phone | Use your Sprinklr email, signature or work phone |
| Keep notes for yourself | Share screenshots or name their staff |

Full rules: `framework/08-live-test-rules.md`. Some tests need a local phone or a real customer. The brief says which.

Then type: `here are my live-test notes for <company>: ...`. Claude updates the pack.

When you later email or call the prospect, you are openly an SDR from Sprinklr. Only the live tests are done as a customer.

## If something goes wrong

| You see | Do this |
|---|---|
| "Stopped: ICP gate" | The company is a weak fit. Pick another account |
| "Needs attention" | Type: `fix the pack for <company> and rebuild` |
| "Built with gaps" | The pack is usable. Read which part is missing before you rely on it |
| "Stopped", with any other reason | Type: `resume the run for <company>`. Finished work is not repeated |
| A PDF is missing from the folder | The last build failed. Type: `fix the pack for <company> and rebuild` |
| "Early read" on the cover | Run the live tests first. Then send |
| The "Re-verify by" date has passed | Type: `refresh the pack for <company>` |
| A contact has left the company | Skip that person. Use the next priority-1 contact |
| You are unsure what to say | Ask Claude: `explain the scorecard in simple words` |
| Anything about pricing or contracts | Stop and pass it to your manager or AE |

## You can always ask in plain words

Examples you can type:

- `explain the brief for Northstar Pacific Bank in simple words`
- `which three people should I contact first and why?`
- `which tool on the scorecard should I ask about first?`
- `rewrite email 1 for a Head of Digital, shorter`
- `rebuild the pack for Northstar Pacific Bank`
