# D1 · Run the digest
**Mission:** join the validators' verdicts to the research findings, in code. You run one command. You do not search, judge or edit any file.
1. From the repository root, run `python3 engine/digest.py <work folder> --run-date <run date>`. Take both values from your prompt. Always run it: the resume rule in `_common.md` does not apply to you.
2. If the command fails, change nothing. Return `ok: false` and the last lines it printed.
3. If it exits 0, read `<work folder>/digest/stats.json`.
4. Return `ok: true`, `evidence_records` (how many records the digest wrote), `stats` (the file, copied as it is) and `output_tail` (the last lines printed).
5. In `output_tail`, keep the counts by verdict and by how each fact was checked: page, two sources, summary, not checked.
6. Keep every line that starts `bad value in <file>` too. Each names an agent file that holds a value of the wrong type, and says what was done with it. Pass them on word for word.

| `stats` key | What it holds |
|---|---|
| `red_team_odd_severity` | Finding ids whose red-team severity was not `block`, `fix` or `note`. Each was read as `block` |
| `disputed` | Finding ids one validator refuted and a stronger check confirmed. Internal until V6 settles them |
| `people_findings_internal`, `kept_internal` | How many findings name a removed person but are not about them, and which. They stay, internal only |
| `bad_values_count`, `bad_values` | How many values had the wrong type, and the first 25 lines |
| `facts_checked` | Still counts the blocked people findings |
| `confirmed`, `corrected` | Counted after relabelling, so a stale record is not in them |
