#!/usr/bin/env python3
"""Join research findings with validator verdicts. Code decides what code can decide.

Usage: python3 engine/digest.py accounts/<slug> [--run-date YYYY-MM-DD]

Reads   accounts/<slug>/research/*.json and validation/*.json
Writes  accounts/<slug>/digest/evidence.jsonl   one compact record per finding: verdict, how_checked and prospect_safe computed
        accounts/<slug>/digest/index-<PREFIX>.md one line per finding: the slim view synthesis agents read first
        accounts/<slug>/digest/blocks/*.json    each research and validation file without its bulky findings list
        accounts/<slug>/digest/stats.json       counts for the validation stamp

Finding ids are <PREFIX>-<number>: R4-07, R3a-12, C2-07, V6-03, LT-1. PREFIX is the agent id before the first hyphen.

How a verdict is joined
  - A validator row is matched to a finding by finding_ref. A row written by the agent that wrote the finding is ignored.
  - Several rows for one finding: the strongest check wins (page or two sources beat a summary).
    Between equal checks the more cautious verdict wins. A disagreement is noted on the record.
  - One exception: the catch-up checker (V6) runs last. When it refutes a finding, the finding is dropped,
    whatever an earlier validator said.
  - No row at all: verdict not_checked, how_checked not_checked.

how_checked (framework/02-evidence-standard.md)
  page         a validator opened the page, or the researcher did (via: page) and a validator confirmed the fact
  two_sources  a validator gave a second source on a different website
  live_test    the SDR saw it in a live test (id LT-n, via: sdr_live_test) and a validator confirmed the record
  summary      a validator only saw a search summary again. Confidence is capped at medium
  not_checked  no validator looked at it

A finding is prospect_safe only if ALL hold: the verdict is confirmed or corrected; how_checked is page, two_sources
or live_test; it is not inferred; confidence is not low; the date gives at least year and month and is not after the
run date; it is inside its freshness window; the red team did not block it or mark it internal-only; the ICP judge
did not mark it irrelevant; the people check did not remove the person it is about; it is about the account,
not about a tool (a tool review or a vendor end-of-support notice says nothing about who uses the tool).
"""
import json
import re
import sys
from collections import Counter
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from validate import (FLAG_AGE, HOW_CHECKED, HOW_SAFE, MAX_AGE, after_run, is_second_source,  # noqa: E402
                      months_old, parse_date)

CATEGORY = {"R1": "strategy", "R2": "person", "R9": "person",
            "R3": "technology", "R3a": "technology", "R3b": "technology", "R3c": "technology", "R3j": "technology",
            "R4": "channel", "R6": "channel", "C1": "channel", "C2": "channel", "C3": "channel", "C4": "channel",
            "R5": "customer_voice", "R7": "ai", "R8": "trigger", "LT": "channel"}
CATEGORIES = {"person", "trigger", "channel", "technology", "strategy", "customer_voice", "ai", "volume", "other"}
ID = re.compile(r"(?<![A-Za-z0-9])((?:[RCV]\d+[a-z]?|LT)-\d+[a-z]?)(?![A-Za-z0-9])")
TYPES = {"first_hand", "disclosed", "third_party", "inferred"}
SEVERITY = {"note": 1, "fix": 2, "block": 3}
VERDICTS = ("confirmed", "corrected", "unverified", "stale", "refuted")
# V3's words for a person, should they reach a verdict row unchanged.
VERDICT_ALIAS = {"current": "confirmed", "likely_current": "confirmed", "moved": "refuted", "unknown": "unverified"}
CAUTION = {"refuted": 5, "corrected": 4, "stale": 3, "unverified": 2, "confirmed": 1}  # the more cautious verdict wins a tie
CONF_RANK = {"low": 0, "medium": 1, "high": 2}
LATE_CHECKERS = {"V6"}  # they run after the other validators, on the evidence the pack cites
TOOL_KINDS = {"tool_review", "end_of_support"}  # harvest findings about a tool, never about the account


def load(path):
    try:
        doc = json.loads(path.read_text())
    except (OSError, json.JSONDecodeError) as e:
        print(f"skip {path.name}: {e}")
        return None
    if not isinstance(doc, dict):
        print(f"skip {path.name}: not a JSON object")
        return None
    return doc


def prefix(fid):
    return str(fid).split("-")[0]


def rows_of(doc, key):
    return [r for r in (doc.get(key) or []) if isinstance(r, dict)] if isinstance(doc.get(key), list) else []


def http(url):
    url = str(url or "").strip()
    return url if url.lower().startswith("http") else ""


def clean_date(value, run):
    """Return (date text or 'undated', note). Only YYYY, YYYY-MM and YYYY-MM-DD count. Nothing is guessed from free text."""
    raw = str(value or "").strip()
    if raw.lower() in ("", "undated", "none", "null", "n/a"):
        return "undated", ""
    if not parse_date(raw):
        return "undated", f"'{raw[:40]}' is not a date. Treated as undated"
    if after_run(raw, run):
        return "undated", f"{raw} is after the run date. Treated as undated"
    return raw, ""


def norm_verdict(value):
    v = str(value or "").strip().lower().replace(" ", "_").replace("-", "_")
    v = VERDICT_ALIAS.get(v, v)
    return (v, "") if v in VERDICTS else ("unverified", f"unknown verdict '{str(value)[:30]}' read as unverified")


def norm_via(finding, fid):
    """page | search_summary | connector:<name> | sdr_live_test | ''. Only the SDR's own LT records may say sdr_live_test."""
    via = str(finding.get("via") or "").strip().lower()
    if via == "sdr_live_test":
        return via if prefix(fid) == "LT" else ""
    if via in ("page", "search_summary") or via.startswith("connector:"):
        return via
    return ""


def row_check(row, source_url):
    """How strong one validator row is: ('page' | 'two_sources' | 'summary', second source address or '')."""
    said = str(row.get("how_checked") or "").strip().lower().replace(" ", "_").replace("-", "_")
    second = http(row.get("second_source_url"))
    second = second if is_second_source(source_url, second) else ""
    if said == "page":
        return "page", second
    if said == "two_sources" and not second:  # some validators put their second source in evidence_url
        other = http(row.get("evidence_url"))
        second = other if is_second_source(source_url, other) else ""
    if said == "two_sources" or (not said and second):
        return ("two_sources", second) if second else ("summary", "")
    return "summary", ""


def decide(cands, source_url):
    """Pick the row that decides a finding. cands is [(agent prefix, row)]. Returns a dict, or None when there is no row."""
    judged = []
    for agent, row in cands:
        verdict, oddity = norm_verdict(row.get("verdict"))
        how, second = row_check(row, source_url)
        judged.append({"agent": agent, "row": row, "verdict": verdict, "how": how, "second": second, "oddity": oddity,
                       "strength": 2 if how in ("page", "two_sources") else 1})
    if not judged:
        return None
    best = max(judged, key=lambda j: (j["strength"], CAUTION[j["verdict"]]))
    late_no = [j for j in judged if j["agent"] in LATE_CHECKERS and j["verdict"] == "refuted"]
    if late_no:
        best = max(late_no, key=lambda j: j["strength"])  # the last look found it wrong: drop it
    agree = [j for j in judged if j["verdict"] == best["verdict"] and j["strength"] == best["strength"]]
    if any(j["how"] == "page" for j in agree):
        best = {**best, "how": "page"}
    best["second"] = next((j["second"] for j in agree if j["second"]), best["second"])
    if len({j["verdict"] for j in judged}) > 1:
        best["conflict"] = "; ".join(f"{j['agent']} {j['verdict']} ({j['how']})" for j in judged)
    return best


def names_of(items):
    out = []
    for x in items if isinstance(items, list) else []:
        name = x.get("name") if isinstance(x, dict) else x
        if isinstance(name, str) and len(name.strip()) >= 3:
            out.append(name.strip())
    return out


def parse_args(argv):
    work, run_arg, rest = None, None, list(argv)
    while rest:
        a = rest.pop(0)
        if a == "--run-date":
            run_arg = rest.pop(0) if rest else ""
        elif a.startswith("--run-date="):
            run_arg = a.split("=", 1)[1]
        elif work is None:
            work = a
    return work, run_arg


def pick_run_date(run_arg, docs):
    """The run date: the command line first, then the date most research files carry, then today."""
    if run_arg is not None:
        try:
            return date.fromisoformat(run_arg), "argument"
        except ValueError:
            sys.exit(f"--run-date must be YYYY-MM-DD, got '{run_arg}'")
    seen = Counter()
    for doc in docs:
        try:
            seen[date.fromisoformat(str(doc.get("run_date")))] += 1
        except ValueError:
            continue
    if seen:
        return seen.most_common(1)[0][0], "research files"
    return date.today(), "today"


def main():
    work_arg, run_arg = parse_args(sys.argv[1:])
    if not work_arg:
        sys.exit(__doc__)
    work = Path(work_arg)
    research = {p.stem: load(p) for p in sorted((work / "research").glob("*.json"))}
    validation = {p.stem: load(p) for p in sorted((work / "validation").glob("*.json"))}
    research = {k: v for k, v in research.items() if v}
    validation = {k: v for k, v in validation.items() if v}
    if not research:
        sys.exit(f"digest: no readable research files in {work / 'research'}")
    run, run_from = pick_run_date(run_arg, list(research.values()) + list(validation.values()))
    if run_from == "today":
        print(f"digest: no run date given and none in the research files. Using today, {run.isoformat()}. Pass --run-date")

    # ---- what the validators said
    cands, red, internal, safe_hint, irrelevant = {}, {}, {}, {}, set()
    removed_names, blocked_ids, self_rows = [], {}, 0
    people_checked = people_removed = 0
    icp = {}
    for name, v in validation.items():
        agent = prefix(name)
        explicit = set()
        for row in rows_of(v, "verdicts"):
            for i in ID.findall(str(row.get("finding_ref", ""))):
                if prefix(i) == agent:
                    self_rows += 1  # a validator never rules on its own finding
                    continue
                cands.setdefault(i, []).append((agent, row))
                explicit.add(i)
        for row in rows_of(v, "issues"):
            for i in ID.findall(str(row.get("finding_ref_or_field") or row.get("finding_ref") or "")):
                if SEVERITY.get(row.get("severity"), 0) >= SEVERITY.get(red.get(i, {}).get("severity"), 0):
                    red[i] = {"severity": row.get("severity"), "why": row.get("why", ""), "fix": row.get("fix", "")}
        for row in rows_of(v, "internal_only"):
            for i in ID.findall(str(row.get("finding_ref", ""))):
                internal[i] = row.get("why", "")
        for row in rows_of(v, "safe_for_prospect"):
            for i in ID.findall(str(row.get("finding_ref", ""))):
                safe_hint[i] = row.get("why", "")
        irrelevant.update(i for x in (v.get("irrelevant_findings") or []) for i in ID.findall(str(x)))
        if "remove_from_outreach" in v:
            gone = names_of(v.get("remove_from_outreach"))
            people = rows_of(v, "people")
            people_checked = len(people)
            people_removed = len(gone)
            removed_names.extend(gone)
            gone_lower = {g.lower() for g in gone}
            for person in people:
                pname = str(person.get("name") or "").strip()
                pverdict = str(person.get("verdict") or "").strip().lower()
                refs = [i for x in (person.get("finding_refs") or []) for i in ID.findall(str(x))]
                if pname.lower() in gone_lower or pverdict == "moved":
                    if pname and pname.lower() not in gone_lower:
                        removed_names.append(pname)
                    for i in refs:
                        blocked_ids[i] = pname or "a removed person"
                # An older people block without verdict rows still counts as a check of those findings.
                if pverdict in VERDICT_ALIAS:
                    for i in refs:
                        if i not in explicit and prefix(i) != agent:
                            cands.setdefault(i, []).append((agent, {
                                "verdict": pverdict, "how_checked": "summary", "evidence_date": person.get("evidence_date"),
                                "evidence_url": person.get("evidence_url"), "note": person.get("note", "")}))
        if "scorecard" in v and "tier" in v:
            icp = {"total": v.get("total"), "tier": v.get("tier")}
    removed_rx = [(n, re.compile(rf"(?<![A-Za-z0-9]){re.escape(n)}(?![A-Za-z0-9])", re.IGNORECASE)) for n in dict.fromkeys(removed_names)]

    # ---- one record per finding
    records, dropped, blocked, conflicts, odd_ids = [], [], [], [], []
    seen_ids = set()
    counts = Counter()
    future_dates = 0
    sources = {**research, **validation}
    for name, doc in sources.items():
        is_research = name in research
        for f in rows_of(doc, "findings"):
            fid = str(f.get("id") or "").strip()
            if not fid:
                continue
            if fid in seen_ids:
                print(f"skip {name}: finding id {fid} is already used by another finding")
                continue
            seen_ids.add(fid)
            if not ID.fullmatch(fid):
                odd_ids.append(fid)
            pre = prefix(fid)
            source_url = str(f.get("source_url") or "")
            win = decide(cands.get(fid, []), source_url)
            row = win["row"] if win else {}
            verdict = win["verdict"] if win else "not_checked"
            how = win["how"] if win else "not_checked"
            notes = {}
            if is_research:
                counts[verdict] += 1
            if verdict == "refuted":
                dropped.append({"id": fid, "claim": f.get("claim"), "why": row.get("note", "")})
                continue

            # category first: it sets the freshness window and tells us which findings are about a person
            own_cat = f.get("category") if f.get("category") in CATEGORIES else None
            cat = CATEGORY.get(pre) or own_cat or "other"
            # blocked when V3 lists the finding under a removed person, when the finding is filed under that
            # person, or when a person finding names them
            about = " ".join(str(f.get(k) or "") for k in ("claim", "detail", "quote", "person", "name"))
            filed_under = {str(f.get(k) or "").strip().lower() for k in ("person", "name")}
            person = blocked_ids.get(fid) \
                or next((n for n in removed_names if n.lower() in filed_under), None) \
                or next((n for n, rx in removed_rx if cat == "person" and rx.search(about)), None)
            if person:
                blocked.append({"id": fid, "person": person, "why": "The people check removed this person from outreach"})
                continue

            raw_type = f.get("evidence_type")
            etype = raw_type if raw_type in TYPES else "inferred"
            if etype != raw_type:
                notes["type"] = f"evidence type '{str(raw_type)[:20]}' is not known. Treated as inferred"
            via = norm_via(f, fid)
            if etype == "first_hand" and via not in ("page", "sdr_live_test"):
                etype = "third_party" if via.startswith("connector:") else "disclosed"
                notes["type"] = f"first_hand needs via page. Seen via '{via or 'unknown'}', so it is {etype}"
            if etype == "inferred" and cat == "channel":
                cat = "volume"
            about_tool = str(f.get("about") or "").strip().lower() == "tool" or str(f.get("kind") or "").strip().lower() in TOOL_KINDS

            # how strong the check was
            if win and verdict in ("confirmed", "corrected") and via == "sdr_live_test":
                how = "live_test"
            elif win and how == "summary" and verdict == "confirmed" and via == "page":
                how = "page"  # the researcher read the page itself and a validator confirmed the fact
            check_url = win["second"] if win else ""

            conf = f.get("confidence") if f.get("confidence") in CONF_RANK else "low"
            if conf == "high" and (how == "summary" or (how == "not_checked" and via not in ("page", "sdr_live_test"))):
                conf = "medium"
                notes["confidence"] = "capped at medium: seen as a search summary only"

            sdate, date_note = clean_date(f.get("source_date"), run)
            if date_note:
                notes["date"] = date_note
                future_dates += "after the run date" in date_note
            # A person's role may rest on an older source when a validator re-checked it this run on a real page.
            effective, check_date = sdate, ""
            if cat == "person" and verdict in ("confirmed", "corrected") and how in ("page", "two_sources"):
                seen_on, _ = clean_date(row.get("evidence_date"), run)
                if seen_on != "undated" and (sdate == "undated" or (months_old(seen_on, run) or 0) < (months_old(sdate, run) or 0)):
                    effective = check_date = seen_on
            age = months_old(effective, run)
            limit = MAX_AGE.get(cat, 24)
            stale = bool(f.get("stale")) or verdict == "stale" or (age is not None and age > limit)
            if age is not None and cat in FLAG_AGE and FLAG_AGE[cat] < age <= limit:
                notes["age"] = f"{age} months old. Check it before naming a tool"

            # choose the claim BEFORE relabelling a stale record, so a corrected claim is never lost
            fixed = str(row.get("corrected_claim") or "").strip()
            was_corrected = verdict == "corrected" and bool(fixed)
            if verdict == "corrected" and not fixed:
                verdict = "unverified"
                notes["fact_check_gap"] = "marked corrected, but no corrected claim was given. Treated as unverified"
            claim = fixed if was_corrected else str(f.get("claim") or "")
            if was_corrected:
                notes["original_claim"] = str(f.get("claim") or "")[:200]
            if stale and verdict in ("confirmed", "corrected"):
                verdict = "stale"

            rt = red.get(fid)
            dated = parse_date(sdate)
            basics = (etype != "inferred" and conf != "low" and dated is not None and dated[3] != "year"
                      and not stale and fid not in internal and not (rt and rt["severity"] == "block")
                      and fid not in irrelevant and bool(http(source_url)) and not about_tool)
            ok = basics and verdict in ("confirmed", "corrected") and how in HOW_SAFE
            # pending: one real check away from safe. The catch-up checker (V6) looks at these.
            pending = basics and not ok and not rt and how in ("summary", "not_checked") and verdict in ("confirmed", "corrected", "not_checked")

            rec = {
                "id": fid, "claim": claim, "evidence_type": etype, "source_url": source_url,
                "source_title": str(f.get("source_title") or ""), "source_date": sdate, "quote": str(f.get("quote") or "")[:300],
                "confidence": conf, "verdict": verdict, "how_checked": how, "via": via, "stale": stale, "category": cat,
                "prospect_safe": ok,
            }
            if check_url:
                rec["check_url"] = check_url
            if about_tool:
                rec["about"] = "tool"
                notes["about_tool"] = "about the tool, not the account. Never proof of use. Internal only"
            got = str(f.get("retrieved_on") or "").strip()
            if re.fullmatch(r"\d{4}-\d{2}-\d{2}", got) and parse_date(got):
                rec["retrieved_on"] = got
            if etype == "inferred":
                rec["method"] = f.get("method") or str(f.get("detail", ""))[:200] or "Estimate. See the research file."
            if pending:
                rec["pending"] = True
            if was_corrected:
                rec["was_corrected"] = True
            if check_date:
                rec["check_date"] = check_date
            if win:
                rec["checked_by"] = win["agent"]
                if row.get("note"):
                    notes["fact_check"] = row["note"]
                if win.get("oddity"):
                    notes["verdict_word"] = win["oddity"]
                if win.get("conflict"):
                    notes["conflict"] = win["conflict"]
                    conflicts.append(fid)
            if rt:
                notes["red_team"] = f"{rt['severity']}: {rt['fix'] or rt['why']}"
            if fid in internal:
                notes["internal_only"] = internal[fid]
            if fid in safe_hint:
                notes["safe_for_prospect"] = safe_hint[fid]
            if fid in irrelevant:
                notes["irrelevant"] = True
            if notes:
                rec["notes"] = notes
            records.append(rec)

    # ---- write
    out = work / "digest"
    (out / "blocks").mkdir(parents=True, exist_ok=True)
    for old in list(out.glob("index-*.md")) + list((out / "blocks").glob("*.json")):
        old.unlink()  # derived files only: a second run must not leave lines from the first
    with (out / "evidence.jsonl").open("w") as fh:
        for r in records:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    # A slim, greppable index per agent prefix: what synthesis agents read first.
    by_prefix = {}
    for r in records:
        by_prefix.setdefault(prefix(r["id"]), []).append(r)
    hidden = ("safe_for_prospect", "original_claim")
    for pre, rows in by_prefix.items():
        lines = [f"# Evidence index {pre} — id | verdict | how checked | prospect | type | confidence | date | claim | notes",
                 "SAFE = may go to a prospect. PENDING = one real check away from safe (V6 tries it). internal = never.",
                 "Full records are in evidence.jsonl. Reference ids only; merge_parts.py copies the records.", ""]
        for r in rows:
            n = r.get("notes", {})
            note = " ; ".join(f"{k}: {str(v)[:110]}" for k, v in n.items() if k not in hidden)
            state = "SAFE" if r["prospect_safe"] else "PENDING" if r.get("pending") else "internal"
            lines.append(f"{r['id']} | {r['verdict']} | {r['how_checked']} | {state} | {r['evidence_type']} | "
                         f"{r['confidence']} | {r['source_date']} | {r['claim']}" + (f" | {note}" if note else ""))
        (out / f"index-{pre}.md").write_text("\n".join(lines) + "\n")
    for name, doc in sources.items():
        slim = {k: v for k, v in doc.items() if k not in ("findings", "verdicts", "not_checked")}
        (out / "blocks" / f"{name}.json").write_text(json.dumps(slim, ensure_ascii=False, indent=1))
    checked = sum(counts[v] for v in VERDICTS)
    stats = {
        "run_date": run.isoformat(), "run_date_from": run_from,
        "facts_total": sum(len(rows_of(d, "findings")) for d in research.values()),
        "facts_checked": checked, "confirmed": counts["confirmed"], "corrected": counts["corrected"],
        "dropped": counts["refuted"], "unverified_or_stale": counts["unverified"] + counts["stale"],
        "unverified": counts["unverified"], "stale": counts["stale"], "not_checked": counts["not_checked"],
        "people_checked": people_checked, "people_removed": people_removed,
        "people_findings_blocked": len(blocked),
        "records": len(records),
        "prospect_safe": sum(1 for r in records if r["prospect_safe"]),
        "pending": sum(1 for r in records if r.get("pending")),
        "how_checked": {k: sum(1 for r in records if r["how_checked"] == k) for k in HOW_CHECKED},
        "verdicts": {k: sum(1 for r in records if r["verdict"] == k) for k in ("confirmed", "corrected", "unverified", "stale", "not_checked")},
        "red_team": {s: sum(1 for v in red.values() if v["severity"] == s) for s in SEVERITY},
        "via": {k or "unknown": sum(1 for r in records if r["via"] == k) for k in sorted({r["via"] for r in records})},
        "self_verdict_rows_ignored": self_rows, "verdict_conflicts": conflicts,
        "dates_after_run": future_dates, "odd_ids": odd_ids,
        "icp": icp, "refuted": dropped, "blocked": blocked,
    }
    (out / "stats.json").write_text(json.dumps(stats, ensure_ascii=False, indent=1))
    h = stats["how_checked"]
    print(f"digest: {len(records)} evidence records, {stats['prospect_safe']} prospect-safe, "
          f"{checked} fact-checked ({counts['confirmed']} confirmed, {counts['corrected']} corrected, {counts['refuted']} dropped), "
          f"{counts['not_checked']} not checked -> {out}")
    print(f"how checked: {h['page']} page, {h['two_sources']} two sources, {h['live_test']} live test, "
          f"{h['summary']} summary only, {h['not_checked']} not checked. {stats['pending']} pending. Run date {run.isoformat()}.")
    if blocked:
        print(f"blocked {len(blocked)} findings about people removed from outreach: {', '.join(b['id'] for b in blocked[:8])}")
    if self_rows:
        print(f"ignored {self_rows} verdict rows that a validator wrote about its own findings")
    if conflicts:
        print(f"validators disagree on {len(conflicts)} findings: {', '.join(conflicts[:8])}. See the notes on each record")
    if odd_ids:
        print(f"{len(odd_ids)} finding ids do not follow <PREFIX>-<number>, so no verdict can reach them: {', '.join(odd_ids[:8])}")


if __name__ == "__main__":
    main()
