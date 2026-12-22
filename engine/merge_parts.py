#!/usr/bin/env python3
"""Assemble dossier.json from the synthesis parts and the evidence digest.

Usage: python3 engine/merge_parts.py accounts/<slug>

Reads   accounts/<slug>/parts/*.json    each part is an object holding some top-level dossier sections
        accounts/<slug>/digest/evidence.jsonl and stats.json
Writes  accounts/<slug>/dossier.json

Agents only reference evidence ids. This script copies the matching records from the digest, so verdicts,
how_checked labels and prospect_safe flags cannot be changed by hand. A part may add:
  "extra_evidence":    new records of type "inferred" with a "method" (for example a channel volume estimate)
  "not_prospect_safe": ids to hold back from prospect content (agents may restrict, never widen)

Only sections the schema declares are carried. Stray agent keys (summary, findings, gaps) are dropped and named.
Objects are merged key by key, so two parts may each add fields to "meta" or "journey". Lists are replaced whole.
Code fills meta.reverify_by: the earlier of run date + 30 days and the first upcoming date after the run.

Live-test notes survive a second merge. The SDR's own records (id LT-n, via sdr_live_test) are added straight to
dossier.json after the pack is built, so they are in no part and not in the digest. This script reads the last
dossier.json first, keeps those records, and puts each live-test answer back on its channel question when the
new part left that question unanswered. Anything else that cited a live test is listed, to be put back by hand.

A part with the wrong shape stops the merge with one plain line that names the file and the field. No dossier is
written from a part that could not be read: a half-merged dossier would look complete.
"""
import json
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from validate import LIVE_TEST_ID, SCHEMA, parse_date, reverify_by, used_evidence_ids, walk_evidence_refs  # noqa: E402

KEEP = ("id", "claim", "evidence_type", "source_url", "source_title", "source_date", "quote", "method",
        "confidence", "verdict", "how_checked", "check_url", "via", "retrieved_on", "stale", "prospect_safe", "category", "about", "check_date")


def deep_merge(base, new):
    """Merge objects key by key. Anything else (lists, text, numbers) is replaced by the newer value."""
    if isinstance(base, dict) and isinstance(new, dict):
        out = dict(base)
        for k, v in new.items():
            out[k] = deep_merge(out[k], v) if k in out else v
        return out
    return new


def rows(value):
    """The objects in a list. An empty list for anything else."""
    return [r for r in value if isinstance(r, dict)] if isinstance(value, list) else []


def texts(value):
    """The texts in a list. An empty list for anything else."""
    return [r for r in value if isinstance(r, str)] if isinstance(value, list) else []


def read_json(path, what, hint=""):
    """Read one JSON file, or stop with a plain line."""
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        sys.exit(f"merge: {what} is missing: {path}.{hint}")
    except (OSError, ValueError, RecursionError) as e:
        sys.exit(f"merge: {what} cannot be read: {path.name}: {e}.{hint}")


def shape_problem(dossier):
    """The first section whose shape would break the evidence walk, as a plain line. '' when all is well."""
    if "incumbents" not in dossier:
        return ""
    incumbents = dossier["incumbents"]
    if not isinstance(incumbents, list) or len(rows(incumbents)) != len(incumbents):
        return "incumbents must be a list of objects"
    for n, inc in enumerate(incumbents):
        marks = inc.get("vs_sprinklr")
        if marks is not None and (not isinstance(marks, list) or len(rows(marks)) != len(marks)):
            return f"incumbents[{n}].vs_sprinklr must be a list of objects"
        if any(not isinstance(m.get("source"), (str, type(None))) for m in marks or []):
            return f"incumbents[{n}].vs_sprinklr: every source must be text"
    return ""


def last_live_tests(work):
    """The SDR's live-test records in the dossier of the last merge, and that dossier. ({}, {}) when there is none."""
    path = work / "dossier.json"
    if not path.is_file():
        return {}, {}
    try:
        old = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, RecursionError):
        print("merge: the last dossier.json is not valid JSON, so no live-test records could be carried over")
        return {}, {}
    if not isinstance(old, dict):
        return {}, {}
    kept = {e["id"]: e for e in rows(old.get("evidence"))
            if isinstance(e.get("id"), str) and LIVE_TEST_ID.match(e["id"]) and e.get("via") == "sdr_live_test"}
    return kept, old


def restore_live_answers(dossier, old, live):
    """Put live-test answers back on channel questions the new parts left unanswered. Returns (restored, by_hand)."""
    restored, by_hand = [], []
    new_q = {(str(ch.get("id")), str(q.get("id"))): q for ch in rows(dossier.get("channels")) for q in rows(ch.get("questions"))}
    for ch in rows(old.get("channels")):
        for q in rows(ch.get("questions")):
            refs = [r for r in texts(q.get("evidence")) if r in live]
            if not refs:
                continue
            key = (str(ch.get("id")), str(q.get("id")))
            now = new_q.get(key)
            if now is None:
                by_hand.append(f"channel {key[0]} question {key[1]} ({', '.join(refs)}): the channel or question is gone")
            elif all(r in texts(now.get("evidence")) for r in refs):
                continue
            elif not str(now.get("answer") or "").strip():
                now.update({"answer": q.get("answer"), "basis": q.get("basis") or "observed", "evidence": texts(q.get("evidence"))})
                restored.append(f"{key[0]}.{key[1]}")
            else:
                by_hand.append(f"channel {key[0]} question {key[1]} ({', '.join(refs)}): the new part has its own answer")
    # every other place the last dossier cited a live test: scores, break points, prospect observations
    for path, refs in walk_evidence_refs({k: v for k, v in old.items() if k != "evidence"}):
        hit = [r for r in refs if r in live]
        if hit and ".questions[" not in path:
            by_hand.append(f"{path} cited {', '.join(hit)}")
    return restored, by_hand


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    work = Path(sys.argv[1])
    live, old_dossier = last_live_tests(work)
    run_first = " Run engine/digest.py on this folder first."
    digest = {}
    try:
        lines = (work / "digest" / "evidence.jsonl").read_text(encoding="utf-8").splitlines()
    except (OSError, ValueError) as e:
        sys.exit(f"merge: the evidence digest cannot be read: {e}.{run_first}")
    for n, line in enumerate(lines, 1):
        if line.strip():
            try:
                r = json.loads(line)
                digest[r["id"]] = r
            except (ValueError, KeyError, TypeError):
                sys.exit(f"merge: digest/evidence.jsonl line {n} is not an evidence record.{run_first}")
    stats = read_json(work / "digest" / "stats.json", "the digest's stats.json", run_first)
    counts = ("facts_checked", "confirmed", "corrected", "dropped", "people_checked", "people_removed")
    if not isinstance(stats, dict) or any(k not in stats for k in counts):
        sys.exit(f"merge: digest/stats.json does not hold the counts for the validation stamp.{run_first}")
    allowed = set(json.loads(SCHEMA.read_text())["properties"])

    dossier, extra, hold = {}, {}, set()
    parts = sorted((work / "parts").glob("*.json"))
    for p in parts:
        part = read_json(p, "a part", " Fix the part, then run the merge again.")
        if not isinstance(part, dict):
            sys.exit(f"{p.name}: a part must be one JSON object of dossier sections.")
        if not isinstance(part.get("meta"), (dict, type(None))):
            sys.exit(f"{p.name}: meta must be an object.")
        run_hint = (part.get("meta") or {}).get("run_date") or stats.get("run_date") or "undated"
        extras = part.pop("extra_evidence", None) or []
        if not isinstance(extras, list) or len(rows(extras)) != len(extras):
            sys.exit(f"{p.name}: extra_evidence must be a list of evidence records.")
        for r in extras:
            if not isinstance(r.get("id"), str) or not r["id"].strip():
                sys.exit(f"{p.name}: every extra_evidence record needs a text id, such as S-01.")
            if r.get("evidence_type") != "inferred" or not r.get("method"):
                sys.exit(f"{p.name}: extra_evidence {r.get('id')} must be type 'inferred' with a 'method'. Facts come from the digest only.")
            if r.get("id") in digest:
                sys.exit(f"{p.name}: extra_evidence {r.get('id')} reuses an id from the digest. Give estimates their own ids, such as S-01.")
            if LIVE_TEST_ID.match(r["id"]):
                sys.exit(f"{p.name}: extra_evidence {r.get('id')} uses a live-test id. LT-n is for the SDR's own tests only.")
            # An estimate of our own. No validator saw it, and it can never go to a prospect.
            extra[r["id"]] = {**r, "verdict": "not_checked", "how_checked": "not_checked",
                              "confidence": r.get("confidence") if r.get("confidence") in ("medium", "low") else "low",
                              "prospect_safe": False, "source_date": r.get("source_date") or run_hint}
        held = part.pop("not_prospect_safe", None) or []
        held = [held] if isinstance(held, str) else held  # one id given as text is a list of one
        if not isinstance(held, list) or len(texts(held)) != len(held):
            sys.exit(f"{p.name}: not_prospect_safe must be a list of evidence ids. Nothing was merged, so no id it holds back can slip through.")
        hold.update(held)
        if "evidence" in part:
            print(f"{p.name}: ignored its 'evidence' section. Records come from the digest only")
        stray = sorted(k for k in part if k not in allowed)
        if stray:
            print(f"{p.name}: dropped keys the schema does not know: {', '.join(stray)}")
        replaced = sorted(k for k in part if k in dossier and k in allowed and not isinstance(part[k], dict))
        if replaced:
            print(f"{p.name}: replaces sections an earlier part wrote: {', '.join(replaced)}")
        for key, value in part.items():
            if key in allowed and key != "evidence":
                dossier[key] = deep_merge(dossier[key], value) if key in dossier else value

    # The SDR's live-test records from the last dossier. A record the digest also holds comes from the digest.
    live = {i: r for i, r in live.items() if i not in digest}
    restored, by_hand = restore_live_answers(dossier, old_dossier, live) if live else ([], [])

    problem = shape_problem(dossier)
    if problem:
        sys.exit(f"merge: {problem}. Fix the part that wrote it, then run the merge again.")
    used, missing = [], []
    cited = used_evidence_ids({**dossier, "evidence": list(digest.values()) + list(extra.values()) + list(live.values())})
    for r in list(digest) + list(extra):  # digest order first, then our own estimates
        if r in cited and r not in used:
            used.append(r)
    used += list(live)  # a person saw these. They are kept even when no part cites them yet
    missing = sorted(cited - set(used))
    evidence = []
    for r in used:
        rec = digest.get(r) or extra.get(r) or live.get(r)
        rec = {k: rec[k] for k in KEEP if k in rec and rec[k] not in ("", None)}
        if r in hold:
            rec["prospect_safe"] = False
        evidence.append(rec)
    dossier["evidence"] = evidence

    if not isinstance(dossier.get("meta"), dict):
        dossier["meta"] = {}
    meta = dossier["meta"]
    if not meta.get("run_date") and stats.get("run_date"):
        meta["run_date"] = stats["run_date"]
    if not isinstance(meta.get("validation"), (dict, type(None))):
        sys.exit("merge: meta.validation must be an object. Fix the part that wrote it, then run the merge again.")
    v = meta["validation"] = meta.get("validation") or {}
    v.update({"facts_checked": stats["facts_checked"], "confirmed": stats["confirmed"], "corrected": stats["corrected"],
              "dropped": stats["dropped"], "people_checked": stats["people_checked"], "people_removed": stats["people_removed"]})
    v.setdefault("gates", [])
    run = parse_date(meta.get("run_date"))
    if run:
        meta["reverify_by"] = reverify_by(date(run[0], run[1], run[2]), rows(dossier.get("upcoming_dates"))).isoformat()

    (work / "dossier.json").write_text(json.dumps(dossier, ensure_ascii=False, indent=1), encoding="utf-8", errors="replace")
    how = {}
    for e in evidence:
        label = str(e.get("how_checked") or "not_checked")
        how[label] = how.get(label, 0) + 1
    print(f"merged {len(parts)} parts -> {work / 'dossier.json'}: "
          f"{len(evidence)} evidence records ({sum(1 for e in evidence if e.get('prospect_safe'))} prospect-safe; "
          + ", ".join(f"{n} {k}" for k, n in sorted(how.items())) + ")"
          + (f". Re-verify by {meta['reverify_by']}" if meta.get("reverify_by") else ""))
    if live:
        print(f"kept {len(live)} live-test records from the last dossier: {', '.join(live)}")
        if restored:
            print(f"put {len(restored)} live-test answers back on channel questions: {', '.join(restored)}")
        if by_hand:
            print("put these back by hand (.claude/skills/account-radar step 5b). The last dossier used a live test here:")
            for line in list(dict.fromkeys(by_hand))[:20]:
                print(f"  - {line}")
    if missing:
        print("UNKNOWN evidence ids (not in the digest, not in extra_evidence): " + ", ".join(missing))
        sys.exit(1)


if __name__ == "__main__":
    main()
