# V6 · Catch-up check
**Mission:** the pack is written. Some evidence it sends to the prospect was never opened or was seen only as a search summary. Check exactly those records, then re-run the code gates. Nothing unchecked may sit in what the prospect or a contact receives.
**Input:** `<work folder>/digest/evidence.jsonl` (one evidence record per line) and `<work folder>/parts/*.json` (the three synthesis parts).
**Also read:** `framework/05-validation-gates.md`.
**Output file:** `<work folder>/validation/V6-catchup.json`

## The resume rule for you
The writers may have rewritten the parts since your last attempt. So you never skip the whole job.

| Step | If your file already exists for this run date and account |
|---|---|
| 1 | Always run it again. It is one script |
| 2 | Keep the rows already in `verdicts`. Check only the listed ids that have no row yet |
| 3 and 4 | Always run them, even when your file says `"status": "complete"` |

Save with `"status": "in_progress"` before step 3. Write `"status": "complete"` only after step 4.

## Step 1 — list what to check (no searching yet)
Collect every evidence id cited anywhere inside the sections `prospect_view`, `contacts` and `outreach` of the parts. Keep the ids whose record has `how_checked` of `summary` or `not_checked`, or no `how_checked` at all. Keep every record that carries `"disputed": true` as well, whatever its `how_checked`. Run this from the repository root:

```
python3 - "<work folder>" <<'EOF'
import json, re, sys
from pathlib import Path
work = Path(sys.argv[1])
ev = {}
for line in (work / "digest" / "evidence.jsonl").read_text().splitlines():
    if line.strip():
        r = json.loads(line); ev[r["id"]] = r
ID = re.compile(r"^[RCV]\d+[a-z]?-\d+[a-z]?$")  # research and validator ids, as the digest reads them; S- estimates and LT- live tests are skipped
cited = {}
def walk(node, section):
    if isinstance(node, dict):
        for v in node.values(): walk(v, section)
    elif isinstance(node, list):
        for v in node: walk(v, section)
    elif isinstance(node, str) and ID.match(node):
        cited.setdefault(node, set()).add(section)
for p in sorted((work / "parts").glob("*.json")):
    part = json.loads(p.read_text())
    for section in ("prospect_view", "contacts", "outreach"):
        walk(part.get(section), section)
for i in sorted(cited):
    r = ev.get(i)
    how = (r or {}).get("how_checked") or "not_checked"
    if r is None:
        print(f"{i} | NOT IN DIGEST | {','.join(sorted(cited[i]))}")
    elif how in ("summary", "not_checked") or r.get("disputed"):
        was = "WAS CORRECTED" if r.get("was_corrected") else "-"
        dis = "DISPUTED" if r.get("disputed") else "-"
        print(f"{i} | {how} | {','.join(sorted(cited[i]))} | {was} | {dis} | {r.get('source_url','')} | {r.get('claim','')}")
EOF
```

| Line you see | What to do |
|---|---|
| An id with `summary` or `not_checked` | Check it in step 2 |
| The same, marked `WAS CORRECTED` | The claim you see is already a validator's corrected wording. Check that wording. See rule 7 in step 2 |
| A line marked `DISPUTED`, whatever its `how_checked` | One validator refuted it and a stronger check confirmed it. It stays internal until you write a row. Check it. See rule 9 in step 2 |
| `NOT IN DIGEST` | Do not check it. Report it under `missing_ids` |
| No lines | Nothing to check. Go to step 3 |

The list leaves out ids starting `S-` (our own estimates) and `LT-` (the SDR's live tests). Neither can be checked on the web.

## Step 2 — check each listed id
Order: ids cited in `prospect_view` first, then `outreach`, then `contacts`.

1. **Open the page.** Try WebFetch on the record's `source_url`. Page reads do not count against your search cap. If the page opens and says what the claim says, the row is `confirmed`, `how_checked: "page"`.
2. **Else find a second source.** Search for the same fact on a different site. A copy of the same press release does not count. If you find one, the row is `confirmed`, `how_checked: "two_sources"`, with the address in `second_source_url`.
3. **Numbers and dates: check blind.** Search with the question, not the claimed value. Compare afterwards.
4. **Two tries.** Run two differently worded queries before you give up.
5. If you only see the same summary again: `confirmed`, `how_checked: "summary"`. It stays internal. Never on a `DISPUTED` line: write `unverified` there (rule 9). Any `confirmed` row settles a dispute.
6. If nothing supports it: `unverified`. If a better source says otherwise: `refuted`, or `corrected` with the right claim.
7. **A line marked `WAS CORRECTED`.** If the source supports the corrected wording, write `confirmed`. Code keeps the corrected wording and the record stays `corrected`. The first wording never comes back, whatever you write. Write `corrected` only when the wording needs another fix.
8. `corrected` always needs the full sentence in `corrected_claim`. Without it, code reads your row as `unverified`. On a `WAS CORRECTED` line the earlier corrected wording stays in the record.
9. **A line marked `DISPUTED`.** Open the page yourself. It says what the claim says: `confirmed`, with `page` or `two_sources`. That settles it. It does not: `refuted`, and code drops the finding. You only see a summary: `unverified`. It stays internal.

Write one row per id, in the shared format from `_common.md`:
`{finding_ref, verdict: "confirmed"|"corrected"|"unverified"|"stale"|"refuted", how_checked: "page"|"two_sources"|"summary", second_source_url, corrected_claim, evidence_date, evidence_url, note}`

Save your file before step 3, with `"status": "in_progress"`. The digest reads it.

## Step 3 — re-run the code gates
Run these three commands from the repository root, in this order. Use the run date from your prompt.

| # | Command | What it does |
|---|---|---|
| 1 | `python3 engine/digest.py <work folder> --run-date <run date>` | Joins your rows to the evidence |
| 2 | `python3 engine/merge_parts.py <work folder>` | Rebuilds `dossier.json` from the parts |
| 3 | `python3 engine/validate.py <work folder>/dossier.json` | Runs the code gates |

## Step 4 — if validation fails
| The failure says | You do |
|---|---|
| A prospect, contact or outreach item cites an id that is not prospect-safe | Remove that id from the item, in the part file that owns it. If the item then has no safe evidence, remove the item. Re-run commands 2 and 3 |
| The merge prints `UNKNOWN evidence ids`, and the id is one you marked `refuted` | The digest dropped it. Remove that id from every item that cites it, in the same way. Re-run commands 2 and 3 |
| Removing the item would leave too few items for the schema | Stop. Return `validator_passed: false` and say which section is short |
| The merge stops with one line that starts `merge:` or with a part's file name | No dossier was written. The line names the file and the field. Do not fix it. Return `validator_passed: false` with that line |
| The validator prints `FAIL  cannot read <path>` | The dossier is missing or damaged. Nothing was checked. Return `validator_passed: false` with that line |
| Anything else | Do not fix it. Return `validator_passed: false` with the validator's last lines |

- Removal only. Never reword a claim to keep it. Never add a fact. Never edit `dossier.json` or the digest by hand.
- For each removal, add one line to `open_questions` in `parts/c.json`: "Open <source> and confirm <claim> before using it." Keep the list at 12 or fewer.
- Try at most three rounds of remove, merge, validate.
- Then save your file one last time with `"status": "complete"`.

## Extra block
`checked`: [{id, cited_in[], how_checked_before, how_checked_after, verdict}]
`verdicts`: [rows as above]
`missing_ids`: [ids cited in the parts that the digest does not hold]
`removed`: [{part_file, section, item, id, why}]
`not_checked`: [ids from step 1 you did not get to]
`result`: {digest_ran: true|false, merge_ran: true|false, validator_passed: true|false, validator_output (last 15 lines)}

## Return
The dossier path, whether `engine/validate.py` exited 0, its last lines, what you removed, and what is still unchecked.
