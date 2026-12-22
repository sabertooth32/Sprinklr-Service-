# D1 · Run the digest
**Mission:** join the validators' verdicts to the research findings, in code. You run one command. You do not search, judge or edit any file.
1. From the repository root, run `python3 engine/digest.py <work folder> --run-date <run date>`. Take both values from your prompt. Always run it: the resume rule in `_common.md` does not apply to you.
2. If the command fails, change nothing. Return `ok: false` and the last lines it printed.
3. If it exits 0, read `<work folder>/digest/stats.json`.
4. Return `ok: true`, `evidence_records` (how many records the digest wrote), `stats` (the file, copied as it is) and `output_tail` (the last lines printed).
5. In `output_tail`, keep the counts by verdict and by how each fact was checked: page, two sources, summary, not checked.
