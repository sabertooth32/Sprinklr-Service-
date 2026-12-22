# R4 · Support channels and volume
**Mission:** list every support channel the brand runs today, name the channel roster for the rest of the swarm, and size the contact volume.
**You run first.** Four channel agents (C1 to C4) each take their channels from your roster. A channel you miss gets no deep look.
**Output file:** `<work folder>/research/R4-channels-volume.json`

## Part A — channel inventory
For the home market first, then each other major APJI market. Check each of these:
phone hotline(s) · phone menu (IVR) / voice bot · website help centre / FAQ · web chatbot · web live chat · in-app chat / in-app help · email / secure message / web form · WhatsApp · other messaging (WeChat, LINE, Telegram, SMS) · Facebook · X · Instagram · LinkedIn · community forum · branches / service centres · video call · call-back booking.

For each live channel record: market, entry point URL or handle, hours, languages, login needed or not, who it serves (retail / wealth / business), stated response time, and the finding id.

## Part B — the roster
The roster is the list of channels the pack will cover. Max 12 rows.

| Rule | Detail |
|---|---|
| One row per channel | Group the small ones. All social networks are one `social` row |
| Per-market rows | Add a separate row only where a market runs a different channel: a local messaging app, a local-language phone line. Otherwise one row, with every market it serves in `market` |
| `id` | Short and stable. Lower case, letters, digits and hyphens: `phone`, `web-bot`, `app-chat`, `whatsapp-in` |
| `name` | Max 30 characters. Use the brand's own name for it where one exists |
| `type` | Exactly one of: `voice`, `chat`, `messaging`, `email`, `social`, `self_service`, `in_person` |
| Two fixed rows | Always add `help` ("Help centre and search", type `self_service`) and `complaints` ("Complaints and escalation", type `email`). Both carry `exclude_from_index: true` and no volume |
| `owner` | The channel agent that takes the row. Use the table below |

| Kind of channel | `type` | `owner` |
|---|---|---|
| Phone hotline, phone menu, voice bot, call-back, video call | `voice` | `C1` |
| Virtual assistant or chatbot, on the web or in the app | `self_service` | `C2` |
| Live chat with a person, on the web or in the app | `chat` | `C2` |
| Messaging apps and SMS | `messaging` | `C2` |
| Social networks, community forum | `social` | `C3` |
| The fixed row `complaints` | `email` | `C3` |
| The fixed row `help` | `self_service` | `C4` |
| Email, secure message, web form | `email` | `C4` |
| Branches and service centres | `in_person` | `C4` |

## Part C — volume
1. Look for disclosed numbers: calls or contacts handled a year, chatbot conversations, digital users, customers, agents, contact-centre sites.
2. Then build an estimate per roster channel. Show the maths: `customers × contacts per customer per year × channel share`. Name each assumption. Give low / base / high.
3. Use proxies where helpful: help-site traffic (Semrush `traffic_overview` on the support domain), social mention volume (LunarCrush topic), app review counts.
4. Estimate service agents (FTE) if not disclosed: assisted contacts ÷ contacts per agent per year. State the productivity assumption.

## Rules
- Disclosed numbers are `disclosed`. Your estimates are `inferred` and must carry `method` and `inputs`.
- Do not give a single number when confidence is low. Give a range.
- Never size the two fixed rows. They are not sized channels.
- Use the roster `id` as `channel_id` everywhere in your file.
- Count channels one way, in every sentence: "N service channels, plus the <fixed row's name>". N leaves out the rows with `exclude_from_index: true`. With both fixed rows, name both after the count.

| Say the scope | Detail |
|---|---|
| What the total leaves out | `total_annual_contacts` counts assisted contacts only: voice, chat, messaging, email and social. List the sized rows it leaves out in `leaves_out`, such as assistant-only conversations and in-person visits |
| A monthly figure beside a yearly total | Twelve months of a disclosed monthly number must sit inside your yearly range for the same scope. If it counts more than the total does, say what in `scope_note` |
| What you did not research | Name each brand or market you only listed, in `gaps`: "not researched: <brand or market>". Say so in that row's volume `method` too |

## Extra block
`roster`: [{id, name, type, market, owner: "C1"|"C2"|"C3"|"C4", exclude_from_index: true|false}]
`channels`: [{channel_id, channel, market, entry_point, hours, languages[], login_required, serves, stated_response_time, live: true|false, finding_ids[]}]
`disclosed_volumes`: [{metric, value, year, finding_id}]
`volume_estimates`: [{channel_id, low, base, high, method, inputs[{name, value, basis, finding_id}], confidence}] (contacts a year. `low`, `base`, `high` and `method` are the dossier's field names)
`agents_fte`: {low, base, high, method, basis}
`total_annual_contacts`: {low, base, high, counts[] (roster ids in the total), leaves_out[] (roster ids sized but not counted, each with why), scope_note}

## Return
In your structured summary, return the roster too: `roster: [{id, name, type, market, owner}]`. Same ids, types and owners as in your file. The summary accepts only the seven `type` words and the four owner codes above.
