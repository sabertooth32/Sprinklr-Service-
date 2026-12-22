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


def last_live_tests(work):
    """The SDR's live-test records in the dossier of the last merge, and that dossier. ({}, {}) when there is none."""
    path = work / "dossier.json"
    if not path.is_file():
        return {}, {}
    try:
        old = json.loads(path.read_text())
    except json.JSONDecodeError:
        print("merge: the last dossier.json is not valid JSON, so no live-test records could be carried over")
        return {}, {}
    if not isinstance(old, dict):
        return {}, {}
    kept = {e["id"]: e for e in old.get("evidence") or []
            if isinstance(e, dict) and LIVE_TEST_ID.match(str(e.get("id") or "")) and e.get("via") == "sdr_live_test"}
    return kept, old


def restore_live_answers(dossier, old, live):
    """Put live-test answers back on channel questions the new parts left unanswered. Returns (restored, by_hand)."""
    restored, by_hand = [], []
    new_q = {(ch.get("id"), q.get("id")): q for ch in dossier.get("channels") or [] if isinstance(ch, dict)
             for q in ch.get("questions") or [] if isinstance(q, dict)}
    for ch in old.get("channels") or []:
        for q in (ch.get("questions") or []) if isinstance(ch, dict) else []:
            refs = [r for r in q.get("evidence") or [] if r in live] if isinstance(q, dict) else []
            if not refs:
                continue
            key = (ch.get("id"), q.get("id"))
            now = new_q.get(key)
            if now is None:
                by_hand.append(f"channel {key[0]} question {key[1]} ({', '.join(refs)}): the channel or question is gone")
            elif all(r in (now.get("evidence") or []) for r in refs):
                continue
            elif not str(now.get("answer") or "").strip():
                now.update({"answer": q.get("answer"), "basis": q.get("basis") or "observed", "evidence": list(q.get("evidence") or [])})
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
    digest = {}
    for line in (work / "digest" / "evidence.jsonl").read_text().splitlines():
        if line.strip():
            r = json.loads(line)
            digest[r["id"]] = r
    stats = json.loads((work / "digest" / "stats.json").read_text())
    allowed = set(json.loads(SCHEMA.read_text())["properties"])

    dossier, extra, hold = {}, {}, set()
    parts = sorted((work / "parts").glob("*.json"))
    for p in parts:
        part = json.loads(p.read_text())
        if not isinstance(part, dict):
            sys.exit(f"{p.name}: a part must be one JSON object of dossier sections.")
        run_hint = (part.get("meta") or {}).get("run_date") or stats.get("run_date") or "undated"
        for r in part.pop("extra_evidence", None) or []:
            if r.get("evidence_type") != "inferred" or not r.get("method"):
                sys.exit(f"{p.name}: extra_evidence {r.get('id')} must be type 'inferred' with a 'method'. Facts come from the digest only.")
            if r.get("id") in digest:
                sys.exit(f"{p.name}: extra_evidence {r.get('id')} reuses an id from the digest. Give estimates their own ids, such as S-01.")
            if LIVE_TEST_ID.match(str(r.get("id") or "")):
                sys.exit(f"{p.name}: extra_evidence {r.get('id')} uses a live-test id. LT-n is for the SDR's own tests only.")
            # An estimate of our own. No validator saw it, and it can never go to a prospect.
            extra[r["id"]] = {**r, "verdict": "not_checked", "how_checked": "not_checked",
                              "confidence": r.get("confidence") if r.get("confidence") in ("medium", "low") else "low",
                              "prospect_safe": False, "source_date": r.get("source_date") or run_hint}
        hold.update(part.pop("not_prospect_safe", None) or [])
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

    meta = dossier.setdefault("meta", {})
    if not meta.get("run_date") and stats.get("run_date"):
        meta["run_date"] = stats["run_date"]
    v = meta.setdefault("validation", {})
    v.update({"facts_checked": stats["facts_checked"], "confirmed": stats["confirmed"], "corrected": stats["corrected"],
              "dropped": stats["dropped"], "people_checked": stats["people_checked"], "people_removed": stats["people_removed"]})
    v.setdefault("gates", [])
    run = parse_date(meta.get("run_date"))
    if run:
        meta["reverify_by"] = reverify_by(date(run[0], run[1], run[2]), dossier.get("upcoming_dates")).isoformat()

    (work / "dossier.json").write_text(json.dumps(dossier, ensure_ascii=False, indent=1))
    how = {}
    for e in evidence:
        how[e.get("how_checked", "not_checked")] = how.get(e.get("how_checked", "not_checked"), 0) + 1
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
