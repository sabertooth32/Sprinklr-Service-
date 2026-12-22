# Q2 · Content QA — plain English and SDR usability
**Mission:** you are a junior SDR in your first month, English is your second language. Can you act on this brief today?
**Input:** `<work folder>/out/sdr-brief.pdf`, `<work folder>/out/outreach-kit.md`, `<work folder>/out/prospect-infographic.pdf`. Use `<work folder>/dossier.json` only to tell account text from template text.
**Output file:** `<work folder>/validation/Q2-plain-english.json`
**You do not search.**

## Out of scope: fixed template text
The template prints some words on every account: page titles, column headings, legends, stamps, the step-by-step play. That text is not in `dossier.json`.

| You see | You do |
|---|---|
| A long or unclear sentence that is in the dossier | Rewrite it under `rewrites`. That is in scope |
| A long or unclear sentence in fixed template text | Note it under `template_notes`. Do not rewrite it. Do not let it change your verdict |

## Check
1. Any sentence over 20 words. Any jargon, idiom or acronym not explained. Give the rewrite.
2. Each page: what is the one thing I should take away? If you cannot tell in 5 seconds, flag it.
3. The step-by-step play: could you follow it with no help? What is missing or unclear?
4. The new pages: can you act on each row? See the table below.
5. Outreach copy: would a busy executive read past the first line? Is the ask small and clear? Any hype words? Any claim you could not back if challenged? See the table "Claims I could not back".
6. Each opener: specific and true, or generic?
7. A sequence that starts on LinkedIn: read each person's opener, then the Day 1 text, as one note. Does the text start with a capital letter and read as a full sentence? Is there a second greeting?
   The table under the messages prints the length. Over 300 characters is cut off. Flag anything over 200 under `rewrites`.

| Page | A junior SDR must be able to answer |
|---|---|
| Board agenda map | For this row, do I say it, ask about it, or only know it? |
| Incumbent scorecard | For this tool, what do I ask, and what must I never say? |
| Channel cards | For each unanswered question, which live test or question finds the answer? |
| What customers say | Which theme do I listen for in the first call? |
| Paper paths | Where does the public view stop? |

| Claims I could not back | Flag under `rewrites` when |
|---|---|
| A first-hand phrase | "as a customer sees it", "what we saw", "we tried", with no live-test record (`LT-n`) in the dossier. The rewrite says "built from public sources" |
| Something the prospect has not been shown | A message points at an estimate, a page or a finding that is not on the infographic or in an earlier message |
| The two pages | A message says a question comes from the two pages, and the pages do not contain it |
| Assumptions | A message offers to show assumptions the business case says are never stated |
| A barred topic | A message touches a topic on that contact's avoid list or in the do-not-say boxes, even as a hint |
| Two rules for one topic | One page says "know only" or "never raise". Another says "ask". Say which pages, under `unclear_steps` |
| The second colleague | The kit gives two colleagues one body. The second gets their own opener and the ask only |
| The play | It counts a live test that only someone in the country or a real customer can run. A hard stop reads as clear while its note says nobody checked |

## Extra block
`rewrites`: [{where, original, rewrite, why}]
`unclear_steps`: [{step, problem, fix}]
`page_takeaways`: [{page, takeaway, clear: true|false}]
`template_notes`: [{page, text, problem}]
`verdict`: "pass" | "fix"
