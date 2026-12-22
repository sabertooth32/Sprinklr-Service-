#!/usr/bin/env python3
"""Tests for engine/digest.py and engine/merge_parts.py.

Usage: python3 tests/test_digest.py
Exit 0 = every test passed. Exit 1 = at least one failed. No pytest needed.

Each test builds a small, fictional work folder, runs the real script on it and reads what it wrote.
Every name and address in here is invented. tests/test_gates.py calls run() to include these tests.

The scripts run inside this process, to keep the suite quick. One test runs them from the command line.
"""
import contextlib
import copy
import importlib
import io
import json
import subprocess
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "engine"))
RUN = "2026-11-22"
TESTS = []


def test(name):
    def add(fn):
        TESTS.append((name, fn))
        return fn
    return add


def expect(wanted, detail=""):
    """wanted is {what must hold: True or False}. Raises with the lines that did not hold."""
    missed = [k for k, ok in wanted.items() if not ok]
    if missed:
        raise AssertionError("; ".join(missed) + (f" | {detail}" if detail else ""))


# ------------------------------------------------------------------ a fictional work folder
def finding(fid, claim, **more):
    return {"id": fid, "claim": claim, "evidence_type": "third_party", "source_url": f"https://example.com/{fid.lower()}",
            "source_title": f"FICTIONAL source {fid}", "source_date": "2026-09-01", "confidence": "high", "via": "page", **more}


def research(*findings, **more):
    return {"agent": "research", "run_date": RUN, "status": "complete", "findings": list(findings), **more}


def checks(**blocks):
    return {"agent": "validator", "run_date": RUN, **blocks}


def row(ref, verdict="confirmed", how="page", **more):
    return {"finding_ref": ref, "verdict": verdict, "how_checked": how, **more}


def write(work, files):
    for name, doc in files.items():
        path = work / name
        path.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(doc, bytes):
            path.write_bytes(doc)
        else:
            path.write_text(doc if isinstance(doc, str) else json.dumps(doc))


def call_quietly(module, *args):
    """Run a script's main() in this process. Returns (what ended it, printed text): None, 'exit <code>' or the crash."""
    out, old_argv = io.StringIO(), sys.argv
    sys.argv = [module.__name__, *map(str, args)]
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            module.main()
        return None, out.getvalue()
    except SystemExit as e:
        if isinstance(e.code, str):  # sys.exit("a message") prints the message and exits 1
            return "exit 1", out.getvalue() + e.code + "\n"
        return f"exit {e.code or 0}", out.getvalue()
    except Exception as e:  # the thing these tests exist to catch
        return f"{type(e).__name__}: {e}", out.getvalue()
    finally:
        sys.argv = old_argv


def run_engine(script, *args):
    """Run engine/<script> in this process. A crash shows as code 1 and a Traceback line, as on the command line."""
    ended, text = call_quietly(importlib.import_module(script[:-3]), *args)
    if ended is None:
        return SimpleNamespace(code=0, text=text)
    if ended.startswith("exit "):
        return SimpleNamespace(code=int(ended[5:]), text=text)
    return SimpleNamespace(code=1, text=text + f"Traceback (most recent call last):\n{ended}\n")


def run_cli(script, *args):
    """Run engine/<script> from the command line, as an agent does."""
    r = subprocess.run([sys.executable, str(ROOT / "engine" / script), *map(str, args)], capture_output=True, text=True)
    return SimpleNamespace(code=r.returncode, text=r.stdout + r.stderr)


def read_digest(work):
    out = work / "digest"
    recs = {x["id"]: x for x in map(json.loads, (out / "evidence.jsonl").read_text().splitlines())} if (out / "evidence.jsonl").is_file() else {}
    stats = json.loads((out / "stats.json").read_text()) if (out / "stats.json").is_file() else {}
    index = "\n".join(p.read_text() for p in sorted(out.glob("index-*.md")))
    return recs, stats, index


def digest(files):
    """Run the digest on a folder made from files. Returns code, text, recs, stats, index."""
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        write(work, files)
        r = run_engine("digest.py", work, "--run-date", RUN)
        r.recs, r.stats, r.index = read_digest(work)
        return r


def state(r, fid):
    """SAFE, PENDING or internal: the word the index prints for a record."""
    line = next((x for x in r.index.splitlines() if x.startswith(fid + " |")), "")
    return line.split(" | ")[3] if line else "not in the index"


# ------------------------------------------------------------------ decision 1: only a validator's page read is "page"
@test("how_checked: a validator's summary check stays summary when the researcher read the page")
def summary_stays_summary():
    r = digest({
        "research/C2-channel-assistant-messaging.json": research(
            finding("C2-02", "Chat is open 24 hours."), finding("C2-03", "Chat is in the app.")),
        "research/R2-buying-centres.json": research(finding("R2-06", "Fay Listref is Head of Care at the bank.")),
        "validation/V1-factcheck.json": checks(verdicts=[row("C2-02", how="summary"), row("C2-03", how="page")]),
        "validation/V3-people-check.json": checks(people=[{"name": "Fay Listref", "verdict": "current", "finding_refs": ["R2-06"]}],
                                                  remove_from_outreach=[]),
    })
    a, b, c = r.recs["C2-02"], r.recs["C2-03"], r.recs["R2-06"]
    expect({
        "the summary-checked record says summary": a["how_checked"] == "summary",
        "it is not prospect-safe": a["prospect_safe"] is False,
        "it is pending, so V6 picks it up": a.get("pending") is True and state(r, "C2-02") == "PENDING",
        "its confidence is capped at medium": a["confidence"] == "medium",
        "a validator's own page read still counts": b["how_checked"] == "page" and b["prospect_safe"] is True,
        "a people row with no verdict row is a summary check": c["how_checked"] == "summary" and c["prospect_safe"] is False,
        "stats count one page and two summary": r.stats["how_checked"]["page"] == 1 and r.stats["how_checked"]["summary"] == 2,
    }, r.text)


# ------------------------------------------------------------------ decision 2: the finding's own category
@test("category: an AI fact from a channel agent ages as an AI fact")
def own_category_wins():
    old = dict(source_date="2025-03")  # 20 months before the run: too old for a channel fact, fine for an AI fact
    r = digest({
        "research/C2-channel-assistant-messaging.json": research(
            finding("C2-07", "The assistant launched in March 2025.", category="ai", **old),
            finding("C2-08", "The chat button moved in March 2025.", **old),
            finding("C2-09", "The chat page changed in March 2025.", category="strategy", **old),
            finding("C2-10", "The assistant handles card blocks.", category=" AI ", **old)),
        "research/R1-company.json": research(
            finding("R1-30", "Customers complain about hold times.", category="customer_voice", source_date="2025-08"),
            finding("R1-31", "The group set a service goal.", source_date="2025-08")),
        "research/X1-extra.json": research(finding("X1-01", "A dated trigger.", category="trigger")),
        "validation/V2-factcheck.json": checks(verdicts=[row(i) for i in ("C2-07", "C2-08", "C2-09", "C2-10", "R1-30", "R1-31")]),
    })
    c = r.recs
    expect({
        "C2 finding marked ai is category ai": c["C2-07"]["category"] == "ai",
        "it is fresh at 20 months and prospect-safe": c["C2-07"]["stale"] is False and c["C2-07"]["prospect_safe"] is True,
        "the same age with no category is a stale channel fact": c["C2-08"]["category"] == "channel" and c["C2-08"]["verdict"] == "stale",
        "any other own category loses to the prefix": c["C2-09"]["category"] == "channel" and c["C2-09"]["verdict"] == "stale",
        "case and spaces in the word do not matter": c["C2-10"]["category"] == "ai",
        "customer_voice wins too, and brings its 12-month limit": c["R1-30"]["category"] == "customer_voice" and c["R1-30"]["verdict"] == "stale",
        "an R1 finding with no category stays strategy": c["R1-31"]["category"] == "strategy" and c["R1-31"]["prospect_safe"] is True,
        "an unknown prefix still takes the finding's category": c["X1-01"]["category"] == "trigger",
    }, r.text)


# ------------------------------------------------------------------ decision 3: V6 and a corrected record
CORRECTED = {
    "research/C2-channel-assistant-messaging.json": research(finding("C2-06", "Chat reply time is 5 minutes.", via="search_summary")),
    "validation/V1-factcheck.json": checks(verdicts=[row("C2-06", "corrected", "summary", corrected_claim="Chat reply time is 2 minutes.")]),
}
FIRST, FIXED = "Chat reply time is 5 minutes.", "Chat reply time is 2 minutes."


def after_v6(**v6_row):
    return digest({**CORRECTED, "validation/V6-catchup.json": checks(verdicts=[{"finding_ref": "C2-06", **v6_row}])})


@test("catch-up: V6 confirming a corrected record keeps the corrected claim")
def v6_confirm_keeps_the_correction():
    before = digest(CORRECTED)
    r = after_v6(verdict="confirmed", how_checked="page")
    rec = r.recs["C2-06"]
    expect({
        "before V6 the record is corrected, summary, pending": before.recs["C2-06"]["claim"] == FIXED and state(before, "C2-06") == "PENDING",
        "the claim is the corrected wording": rec["claim"] == FIXED,
        "the first wording is nowhere a writer reads": FIRST not in r.index,
        "the verdict stays corrected": rec["verdict"] == "corrected" and rec.get("was_corrected") is True,
        "V6's page read counts": rec["how_checked"] == "page" and rec["prospect_safe"] is True and rec["checked_by"] == "V6",
        "this is not a disagreement": r.stats["verdict_conflicts"] == [] and "conflict" not in rec.get("notes", {}),
        "the first wording is kept as a note": rec["notes"]["original_claim"] == FIRST,
        "stats count it as corrected": r.stats["corrected"] == 1 and r.stats["confirmed"] == 0,
    }, r.text)


@test("catch-up: no V6 row brings the first wording back")
def v6_never_restores_the_first_wording():
    no_claim = after_v6(verdict="corrected", how_checked="page")
    unverified = after_v6(verdict="unverified", how_checked="page")
    stale = after_v6(verdict="stale", how_checked="page")
    repeated = after_v6(verdict="corrected", how_checked="page", corrected_claim=FIXED)
    again = after_v6(verdict="corrected", how_checked="two_sources", corrected_claim="Chat reply time is 3 minutes.",
                     second_source_url="https://example.org/chat")
    weaker = after_v6(verdict="confirmed", how_checked="summary")
    expect({
        "corrected with no claim: the corrected wording stays": no_claim.recs["C2-06"]["claim"] == FIXED,
        "corrected with no claim: read as unverified, not safe": no_claim.recs["C2-06"]["verdict"] == "unverified"
        and no_claim.recs["C2-06"]["prospect_safe"] is False,
        "unverified: the corrected wording stays": unverified.recs["C2-06"]["claim"] == FIXED and unverified.recs["C2-06"]["verdict"] == "unverified",
        "stale: the corrected wording stays": stale.recs["C2-06"]["claim"] == FIXED and stale.recs["C2-06"]["verdict"] == "stale",
        "corrected, claim repeated word for word: corrected and safe": repeated.recs["C2-06"]["claim"] == FIXED
        and repeated.recs["C2-06"]["verdict"] == "corrected" and repeated.recs["C2-06"]["prospect_safe"] is True,
        "V6 may correct it again": again.recs["C2-06"]["claim"] == "Chat reply time is 3 minutes."
        and again.recs["C2-06"]["how_checked"] == "two_sources",
        "a V6 summary confirm leaves it corrected and pending": weaker.recs["C2-06"]["claim"] == FIXED
        and weaker.recs["C2-06"]["verdict"] == "corrected" and state(weaker, "C2-06") == "PENDING",
        "the first wording is in no index": all(FIRST not in x.index for x in (no_claim, unverified, stale, repeated, again, weaker)),
    })


def corrected_on(row_more, **finding_more):
    """One finding with a quote, corrected by V1. Returns the digest run and the record."""
    r = digest({
        "research/R1-company.json": research(finding("R1-50", "A partner says the bank runs 5 service hubs.", **{
            "quote": "The partner said five hubs were live.", "evidence_type": "disclosed", **finding_more})),
        "validation/V1-factcheck.json": checks(verdicts=[row("R1-50", "corrected", corrected_claim="The bank runs 4 service hubs.", **row_more)]),
    })
    return r, r.recs["R1-50"]


@test("corrected: the record takes the validator's source and date, and the first quote goes")
def corrected_record_takes_the_validators_source():
    r, rec = corrected_on({"evidence_url": "https://example.org/hubs", "evidence_date": "2026-10-05"})
    _, worded = corrected_on({"evidence_url": "https://example.org/hubs", "evidence_date": "2026-10-05",
                              "evidence_quote": " Four hubs are live. "})
    _, undated = corrected_on({"evidence_url": "https://example.org/hubs"})
    expect({
        "the claim is the validator's": rec["claim"] == "The bank runs 4 service hubs.",
        "the source is the page the validator checked against": rec["source_url"] == "https://example.org/hubs",
        "the date is that page's date": rec["source_date"] == "2026-10-05",
        "the first title is gone: it names the first page": rec["source_title"] == "",
        "the first quote is gone: it backed the first wording": rec["quote"] == "",
        "the first source, quote and claim stay as notes": rec["notes"]["original_source"] == "https://example.com/r1-50"
        and rec["notes"]["original_quote"] == "The partner said five hubs were live."
        and rec["notes"]["original_claim"] == "A partner says the bank runs 5 service hubs.",
        "the first quote and source are in no index": "five hubs" not in r.index and "example.com/r1-50" not in r.index,
        "a page or summary check names no second source": "check_url" not in rec,
        "a source on another website is third_party, not disclosed": rec["evidence_type"] == "third_party" and "type" in rec["notes"],
        "the validator's own quote replaces the first one": worded["quote"] == "Four hubs are live.",
        "no date for the new source: the record is undated, and not safe": undated["source_date"] == "undated"
        and undated["prospect_safe"] is False,
    }, r.text)


@test("corrected: the same page, or no page, keeps the source. The first quote still goes")
def corrected_record_on_the_same_source():
    _, same = corrected_on({"evidence_url": "https://example.com/r1-50/", "evidence_date": "2026-10-05"})
    _, none = corrected_on({})
    _, same_site = corrected_on({"evidence_url": "https://example.com/hubs", "evidence_date": "2026-10-05"}, via="page", evidence_type="first_hand")
    kept = digest({"research/R1-company.json": research(finding("R1-51", "The bank runs 4 service hubs.", quote="Four hubs are live.")),
                   "validation/V1-factcheck.json": checks(verdicts=[row("R1-51", evidence_url="https://example.org/x")])}).recs["R1-51"]
    expect({
        "same page: source, title and date stay": same["source_url"] == "https://example.com/r1-50" and same["source_date"] == "2026-09-01"
        and same["source_title"] == "FICTIONAL source R1-50" and "original_source" not in same["notes"],
        "same page: the first quote goes": same["quote"] == "" and same["notes"]["original_quote"],
        "no evidence_url: the source stays, the quote goes": none["source_url"] == "https://example.com/r1-50" and none["quote"] == "",
        "another page on the same website keeps the evidence type": same_site["source_url"] == "https://example.com/hubs"
        and same_site["evidence_type"] == "first_hand",
        "a confirmed record keeps its own source and quote": kept["source_url"] == "https://example.com/r1-51"
        and kept["quote"] == "Four hubs are live.",
    })


@test("corrected: a two-source record still names two different websites")
def corrected_two_sources_keeps_two_websites():
    # the usual shape: the validator could not open the first page, and checked against the second source
    _, usual = corrected_on({"how_checked": "two_sources", "second_source_url": "https://example.org/hubs",
                             "evidence_url": "https://example.org/hubs", "evidence_date": "2026-10-05"})
    _, third = corrected_on({"how_checked": "two_sources", "second_source_url": "https://example.org/hubs",
                             "evidence_url": "https://example.net/hubs", "evidence_date": "2026-10-05"})
    expect({
        "the source is the page checked against": usual["source_url"] == "https://example.org/hubs",
        "the first page becomes the second source": usual["how_checked"] == "two_sources" and usual["check_url"] == "https://example.com/r1-50",
        "it stays safe": usual["prospect_safe"] is True,
        "a third website: the second source given stays": third["source_url"] == "https://example.net/hubs"
        and third["check_url"] == "https://example.org/hubs",
    })


@test("corrected: after V6 agrees, the source is still the first validator's page")
def corrected_source_survives_v6():
    files = {
        "research/R1-company.json": research(finding("R1-50", "A partner says the bank runs 5 service hubs.", quote="Five hubs.", via="search_summary")),
        "validation/V1-factcheck.json": checks(verdicts=[row("R1-50", "corrected", "summary", corrected_claim="The bank runs 4 service hubs.",
                                                             evidence_url="https://example.org/hubs", evidence_date="2026-10-05")]),
        "validation/V6-catchup.json": checks(verdicts=[row("R1-50", evidence_url="https://example.org/hubs", evidence_date="2026-10-05")]),
    }
    rec = digest(files).recs["R1-50"]
    expect({
        "V6's page read counts": rec["how_checked"] == "page" and rec["verdict"] == "corrected" and rec["prospect_safe"] is True,
        "the source is the page the wording came from": rec["source_url"] == "https://example.org/hubs" and rec["source_date"] == "2026-10-05",
        "the first quote is gone": rec["quote"] == "",
    })


@test("catch-up: a V6 refute still drops the finding, corrected or not")
def v6_refute_drops():
    r = after_v6(verdict="refuted", how_checked="summary", note="The page gives no reply time.")
    confirmed_first = digest({
        "research/R1-company.json": research(finding("R1-40", "The bank has 40 branches.")),
        "validation/V1-factcheck.json": checks(verdicts=[row("R1-40")]),
        "validation/V6-catchup.json": checks(verdicts=[row("R1-40", "refuted", "summary")]),
    })
    expect({
        "a corrected record V6 refutes leaves the digest": "C2-06" not in r.recs and [x["id"] for x in r.stats["refuted"]] == ["C2-06"],
        "it is counted as dropped": r.stats["dropped"] == 1 and r.stats["corrected"] == 0,
        "a page-confirmed record V6 refutes leaves too": "R1-40" not in confirmed_first.recs and confirmed_first.stats["dropped"] == 1,
    })


@test("catch-up: from the command line, the corrected claim reaches dossier.json through the merge")
def corrected_claim_reaches_the_dossier():
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        write(work, {**CORRECTED, "validation/V6-catchup.json": checks(verdicts=[row("C2-06")]),
                     "parts/a.json": {"meta": {"run_date": RUN}, "why_now": [{"what": "Chat got faster.", "evidence": ["C2-06"]}]}})
        d = run_cli("digest.py", work, "--run-date", RUN)
        m = run_cli("merge_parts.py", work)
        ev = json.loads((work / "dossier.json").read_text())["evidence"] if (work / "dossier.json").is_file() else []
        expect({
            "digest and merge ran": d.code == 0 and m.code == 0,
            "the dossier holds the corrected claim, page-checked": len(ev) == 1 and ev[0]["claim"] == FIXED
            and ev[0]["verdict"] == "corrected" and ev[0]["how_checked"] == "page" and ev[0]["prospect_safe"] is True,
        }, d.text + m.text)


# ------------------------------------------------------------------ decision 4: red-team severity
def red_team(severity):
    issue = {"finding_ref_or_field": "R1-18", "risk_type": "tone", "why": "Reads as a threat.", "fix": "Drop it."}
    if severity != "left out":
        issue["severity"] = severity
    return digest({
        "research/R1-company.json": research(finding("R1-18", "The bank closed 12 branches.")),
        "validation/V1-factcheck.json": checks(verdicts=[row("R1-18")]),
        "validation/V5-red-team.json": checks(issues=[issue, {"finding_ref_or_field": "prospect_view.headline", "why": "Too long."}]),
    })


@test("red team: severity is read like a verdict word (case, spaces, blocker)")
def severity_words():
    blocks = {s: red_team(s) for s in ("block", "Block", "BLOCK", " block ", "blocker", "Blocking", "BLOCKED")}
    passes = {s: red_team(s) for s in ("fix", "Fix", " NOTE", "notes")}
    expect({
        **{f"'{s}' blocks the finding": r.recs["R1-18"]["prospect_safe"] is False and r.stats["red_team"]["block"] == 1 for s, r in blocks.items()},
        **{f"'{s}' is no block": r.recs["R1-18"]["prospect_safe"] is True and r.stats["red_team"]["block"] == 0 for s, r in passes.items()},
        "a known word in another case is not called odd": all(r.stats["red_team_odd_severity"] == [] for r in list(blocks.values()) + list(passes.values())),
        "the note names the severity read": blocks["Block"].recs["R1-18"]["notes"]["red_team"].startswith("block:"),
        "fix and note are counted under their own word": passes["Fix"].stats["red_team"]["fix"] == 1 and passes["notes"].stats["red_team"]["note"] == 1,
    })


@test("red team: an unknown or missing severity counts as block, and is named")
def unknown_severity_blocks():
    runs = {s: red_team(s) for s in ("critical", "", None, "left out")}
    expect({
        **{f"severity {s!r} blocks": r.recs["R1-18"]["prospect_safe"] is False and r.stats["red_team"]["block"] == 1 for s, r in runs.items()},
        **{f"severity {s!r} is named in stats and on the record": r.stats["red_team_odd_severity"] == ["R1-18"]
           and "read as block" in r.recs["R1-18"]["notes"]["severity_word"] for s, r in runs.items()},
        "the output names the file and the finding": "V5-red-team.json: issue on R1-18: unknown severity 'critical' read as block" in runs["critical"].text,
    })


# ------------------------------------------------------------------ decision 5: wrong types never give a traceback
def base_folder():
    """One of everything the digest reads. Used by the wrong-type tests and the fuzz."""
    return {
        "research/R1-company.json": research(
            finding("R1-01", "The bank has 40 branches.", category="strategy", quote="We run 40 branches.", detail="From the annual report.",
                    retrieved_on=RUN, kind="usage", about="account", stale=False),
            finding("R1-02", "About 2M calls a year.", evidence_type="inferred", method="Total x share.", confidence="medium")),
        "research/R2-buying-centres.json": research(
            finding("R2-01", "Jane Removed is Head of Service at the bank.", person="Jane Removed"),
            finding("R2-02", "Fay Listref is Head of Care at the bank.", name="Fay Listref"),
            buying_centres=[{"centre": "Service", "people": [{"name": "Fay Listref", "finding_id": "R2-02"}]}]),
        "validation/V1-factcheck.json": checks(verdicts=[
            row("R1-01", second_source_url="https://example.org/a", evidence_url="https://example.org/b", evidence_date="2026-11-01", note="Seen."),
            row("R1-02", "corrected", "summary", corrected_claim="About 3M calls a year.")]),
        "validation/V3-people-check.json": checks(
            verdicts=[row("R2-02", evidence_date="2026-11-20", evidence_url="https://example.org/fay")],
            people=[{"name": "Jane Removed", "verdict": "moved", "finding_refs": ["R2-01"], "evidence_date": "2026-11-02",
                     "evidence_url": "https://example.org/jane", "note": "Left in October."},
                    {"name": "Fay Listref", "verdict": "current", "finding_refs": ["R2-02"]}],
            remove_from_outreach=["Jane Removed"]),
        "validation/V4-icp-judge.json": checks(scorecard=[], tier="A", total=82, irrelevant_findings=["R1-02"]),
        "validation/V5-red-team.json": checks(
            issues=[{"finding_ref_or_field": "R1-01", "why": "Tone.", "fix": "Soften.", "severity": "fix"}],
            internal_only=[{"finding_ref": "R1-02", "why": "An estimate."}], safe_for_prospect=[{"finding_ref": "R1-01", "why": "Public."}]),
        "validation/V6-catchup.json": checks(verdicts=[row("R1-02", "confirmed", "two_sources", second_source_url="https://example.org/calls")]),
    }


def with_change(file, change):
    files = copy.deepcopy(base_folder())
    change(files[file])
    return digest(files)


def set_finding(fid, **fields):
    def change(doc):
        next(f for f in doc["findings"] if f.get("id") == fid).update(fields)
    return change


def set_key(key, value):
    return lambda doc: doc.__setitem__(key, value)


def set_in(block, n, **fields):
    return lambda doc: doc[block][n].update(fields)


@test("wrong types: one plain line with the file, the finding and the field, never a traceback")
def wrong_types_are_named():
    r1, v1, v3 = "research/R1-company.json", "validation/V1-factcheck.json", "validation/V3-people-check.json"
    cases = {  # what was broken: (run, the line that must be printed, what the digest must do with it)
        "evidence_type a list": (with_change(r1, set_finding("R1-01", evidence_type=["x"])),
                                 "bad value in R1-company.json: finding R1-01, evidence_type is a list, not text",
                                 lambda r: r.recs["R1-01"]["evidence_type"] == "inferred"),
        "confidence a list": (with_change(r1, set_finding("R1-01", confidence=[])),
                              "bad value in R1-company.json: finding R1-01, confidence is a list, not text",
                              lambda r: r.recs["R1-01"]["confidence"] == "low" and r.recs["R1-01"]["prospect_safe"] is False),
        "category an object": (with_change(r1, set_finding("R1-01", category={"a": 1})),
                               "bad value in R1-company.json: finding R1-01, category is an object, not text",
                               lambda r: r.recs["R1-01"]["category"] == "strategy"),
        "claim a number": (with_change(r1, set_finding("R1-01", claim=7)),
                           "bad value in R1-company.json: finding R1-01, claim is a number, not text. Finding skipped",
                           lambda r: "R1-01" not in r.recs and "R1-02" in r.recs),
        "id a list": (with_change(r1, set_finding("R1-01", id=["R1-01"])),
                      "bad value in R1-company.json: a finding, id is a list, not text. Finding skipped",
                      lambda r: "R1-01" not in r.recs and "R1-02" in r.recs),
        "findings a text": (with_change(r1, set_key("findings", "none")),
                            "bad value in R1-company.json: findings is text, not a list",
                            lambda r: "R2-02" in r.recs),
        "a finding that is a number": (with_change(r1, lambda doc: doc["findings"].append(5)),
                                       "bad value in R1-company.json: findings, 1 of 3 rows is a number, not an object. Skipped",
                                       lambda r: "R1-01" in r.recs),
        "severity a list": (with_change("validation/V5-red-team.json", set_in("issues", 0, severity=[])),
                            "bad value in V5-red-team.json: issue on R1-01, severity is a list, not text. Read as block",
                            lambda r: r.recs["R1-01"]["prospect_safe"] is False),
        "finding_refs a number": (with_change(v3, set_in("people", 1, finding_refs=1.5)),
                                  "bad value in V3-people-check.json: people row Fay Listref, finding_refs is a number",
                                  lambda r: "R2-02" in r.recs),
        "irrelevant_findings a number": (with_change("validation/V4-icp-judge.json", set_key("irrelevant_findings", 3)),
                                         "bad value in V4-icp-judge.json: irrelevant_findings is a number, not a list of finding ids",
                                         lambda r: "irrelevant" not in r.recs["R1-02"].get("notes", {})),
        "verdict a list": (with_change(v1, set_in("verdicts", 0, verdict=["confirmed"])),
                           "bad value in V1-factcheck.json: verdict on R1-01, verdict is a list, not text. Read as unverified",
                           lambda r: r.recs["R1-01"]["verdict"] == "unverified"),
        "corrected_claim a list": (with_change(v1, set_in("verdicts", 1, corrected_claim=["About 3M."])),
                                   "bad value in V1-factcheck.json: verdict on R1-02, corrected_claim is a list, not text",
                                   lambda r: r.recs["R1-02"]["claim"] == "About 2M calls a year."),
        "finding_ref a number": (with_change(v1, set_in("verdicts", 0, finding_ref=12)),
                                 "bad value in V1-factcheck.json: verdicts, finding_ref is a number",
                                 lambda r: r.recs["R1-01"]["verdict"] == "not_checked"),
        "remove_from_outreach a number": (with_change(v3, set_key("remove_from_outreach", 4)),
                                          "bad value in V3-people-check.json: remove_from_outreach is a number, not a list of names",
                                          lambda r: "R2-02" in r.recs),
    }
    wanted = {}
    for label, (r, line, then) in cases.items():
        wanted[f"{label}: the digest ends with exit 0"] = r.code == 0
        wanted[f"{label}: no traceback"] = "Traceback" not in r.text
        wanted[f"{label}: the line names file, finding and field"] = line in r.text
        wanted[f"{label}: the line is in stats"] = any(line in x for x in r.stats.get("bad_values", []))
        try:
            wanted[f"{label}: the value is read the cautious way"] = bool(then(r))
        except KeyError:
            wanted[f"{label}: the value is read the cautious way"] = False
    expect(wanted)


@test("wrong types: one id or one name given as text is read as a list of one")
def one_text_is_a_list_of_one():
    v3 = "validation/V3-people-check.json"
    refs = with_change(v3, lambda doc: (doc["people"][1].update(finding_refs="R2-02"), doc.__setitem__("verdicts", [])))
    name = with_change(v3, lambda doc: (doc.__setitem__("remove_from_outreach", "Jane Removed"), doc["people"][0].update(verdict="unknown", finding_refs=[])))
    irrelevant = with_change("validation/V4-icp-judge.json", set_key("irrelevant_findings", "R1-01"))
    two_refs = with_change("validation/V1-factcheck.json", set_in("verdicts", 0, finding_ref=["R1-01", "R1-02"]))
    expect({
        "people finding_refs as one text: the finding is joined": refs.recs["R2-02"]["verdict"] == "confirmed"
        and refs.recs["R2-02"]["how_checked"] == "summary" and refs.recs["R2-02"]["checked_by"] == "V3",
        "remove_from_outreach as one name: her finding is blocked": "R2-01" not in name.recs
        and [b["id"] for b in name.stats["blocked"]] == ["R2-01"] and name.stats["people_removed"] == 1,
        "irrelevant_findings as one id: the finding is marked": irrelevant.recs["R1-01"]["notes"].get("irrelevant") is True
        and irrelevant.recs["R1-01"]["prospect_safe"] is False,
        "finding_ref as a list of ids: both findings get the row": two_refs.recs["R1-01"]["verdict"] == "confirmed"
        and "V1 confirmed (page)" in two_refs.recs["R1-02"]["notes"].get("conflict", ""),
        "none of these prints a bad-value line": all(x.stats["bad_values"] == [] and x.code == 0 for x in (refs, name, irrelevant, two_refs)),
    })


@test("wrong types: a file that is not UTF-8, or holds a broken character, does not stop the digest")
def broken_files_do_not_stop_the_digest():
    not_utf8 = digest({**base_folder(), "research/R4-channels-volume.json": b'{"agent": "\xff\xfe"}'})
    surrogate = digest({**base_folder(), "research/R4-channels-volume.json":
                        '{"agent": "r", "note": "\\ud800", "findings": [{"id": "R4-01", "claim": "Chat \\ud800 is open."}]}'})
    not_object = digest({**base_folder(), "validation/V2-factcheck.json": "[1, 2]"})
    expect({
        "not UTF-8: skipped by name, exit 0, no traceback": not_utf8.code == 0 and "skip R4-channels-volume.json" in not_utf8.text
        and "Traceback" not in not_utf8.text and "R1-01" in not_utf8.recs,
        "a broken character: exit 0, no traceback, the finding is kept": surrogate.code == 0 and "Traceback" not in surrogate.text
        and "R4-01" in surrogate.recs,
        "a file that is a list: skipped by name": not_object.code == 0 and "skip V2-factcheck.json: not a JSON object" in not_object.text,
    })


BAD = [None, True, 1.5, "x", "../x-1", ["x"], [1.5], {"a": 1}, [[]]]


def paths_in(node, path=()):
    """Every place in a JSON document: each key and each list item, containers included."""
    if isinstance(node, dict):
        for k, v in node.items():
            yield path + (k,)
            yield from paths_in(v, path + (k,))
    elif isinstance(node, list):
        for n, v in enumerate(node):
            yield path + (n,)
            yield from paths_in(v, path + (n,))


def put(doc, path, value):
    for step in path[:-1]:
        doc = doc[step]
    doc[path[-1]] = value


@test("fuzz: every field of every agent file, with every wrong type, never stops the digest")
def digest_fuzz():
    import digest as digest_module
    base = base_folder()
    crashes, runs = [], 0
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        write(work, base)
        for name, doc in base.items():
            for path in paths_in(doc):
                for value in BAD:
                    changed = copy.deepcopy(doc)
                    put(changed, path, value)
                    (work / name).write_text(json.dumps(changed))
                    ended, _ = call_quietly(digest_module, work, "--run-date", RUN)
                    runs += 1
                    if ended is not None:
                        crashes.append(f"{name} {'.'.join(map(str, path))} = {json.dumps(value)} -> {ended}")
            (work / name).write_text(json.dumps(doc))
    expect({f"{runs} runs, none stopped": not crashes, "the fuzz covers at least 1,000 runs": runs >= 1000},
           f"{len(crashes)} stopped. First: {crashes[:3]}")


@test("an odd finding id never chooses where the index is written")
def odd_id_stays_in_the_digest_folder():
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp) / "work"
        write(work, {"research/R1-company.json": research(
            finding("R1-01", "The bank has 40 branches."), finding("../../escaped-1", "An id with a path in it."),
            finding("a/b-2", "An id with a slash."), finding("S-01", "An id with a short prefix."))})
        r = run_engine("digest.py", work, "--run-date", RUN)
        recs, stats, _ = read_digest(work)
        names = sorted(p.name for p in (work / "digest").glob("index-*.md"))
        expect({
            "the digest ends with exit 0, no traceback": r.code == 0 and "Traceback" not in r.text,
            "every finding is kept": set(recs) == {"R1-01", "../../escaped-1", "a/b-2", "S-01"},
            "odd prefixes share one index file": names == ["index-R1.md", "index-S.md", "index-other.md"],
            "nothing is written outside the digest folder": sorted(p.name for p in Path(tmp).iterdir()) == ["work"]
            and sorted(p.name for p in work.iterdir()) == ["digest", "research"],
            "the odd ids are named": set(stats["odd_ids"]) == {"../../escaped-1", "a/b-2", "S-01"},
        }, r.text)


# ------------------------------------------------------------------ decision 6: the people join
@test("people: a finding that names a removed person stays internal")
def removed_person_named_elsewhere():
    people = [{"name": "Jane Removed", "verdict": "moved", "finding_refs": []},
              {"name": "Priya Sharedname", "verdict": "moved", "finding_refs": []},
              {"name": "Arjun Sharedname", "verdict": "current", "finding_refs": ["R2-10"]}]
    r = digest({
        "research/R1-company.json": research(
            finding("R1-20", "CEO Jane Removed said service is a priority."),
            finding("R1-21", "Service is a group priority.", source_title="FICTIONAL interview with Jane Removed")),
        "research/R2-buying-centres.json": research(
            finding("R2-10", "Arjun Sharedname is Head of Care at the bank."),
            finding("R2-11", "Priya Sharedname runs the contact centres.")),
        "research/R4-channels-volume.json": research(finding("R4-30", "Removed from the app in 2026: the call-back button.")),
        "research/R9-people-hooks.json": research(
            finding("R9-04", "Ms Removed gave a keynote on service."),
            finding("R9-05", "Arlo Kept spoke at the same event."),
            finding("R9-06", "Removed joined the board in 2024."),
            finding("R9-07", "Arjun Sharedname leads the care team."),
            finding("R9-08", "Dr Priya spoke on a panel about service."),
            finding("R9-09", "Removed was on the same panel.", person="Arlo Kept"),
            finding("R9-10", "Dr Jane Kepton chaired the panel."),
            people=[{"name": "Arlo Kept"}]),
        "validation/V3-people-check.json": checks(
            people=people, remove_from_outreach=["Jane Removed"],
            verdicts=[row(i) for i in ("R1-20", "R1-21", "R2-10", "R2-11", "R4-30", "R9-04", "R9-05", "R9-06", "R9-07", "R9-08", "R9-09", "R9-10")]),
    })
    c = r.recs

    def held(fid):
        return fid in c and c[fid]["prospect_safe"] is False and "removed_person" in c[fid].get("notes", {}) and state(r, fid) == "internal"

    def safe(fid):
        return fid in c and c[fid]["prospect_safe"] is True
    expect({
        "a company finding with her full name is internal": held("R1-20"),
        "a finding whose source title names her is internal": held("R1-21"),
        "a title and her surname is internal": held("R9-04"),
        "her surname alone in a people finding is internal": held("R9-06"),
        "a title and a given name is internal": held("R9-08"),
        "a people finding with a removed full name still leaves the digest": "R2-11" not in c and "R2-11" in [b["id"] for b in r.stats["blocked"]],
        "another person is untouched": safe("R9-05"),
        "a current person who shares a removed surname is untouched": safe("R2-10") and safe("R9-07"),
        "the surname as an ordinary word in a channel finding is untouched": safe("R4-30"),
        "the surname alone is not matched in a finding filed under someone else": safe("R9-09"),
        "a title and a shared first name, then another surname, is someone else": safe("R9-10"),
        "stats count and name the held findings": r.stats["people_findings_internal"] == 5
        and {x["id"]: x["person"] for x in r.stats["kept_internal"]} == {
            "R1-20": "Jane Removed", "R1-21": "Jane Removed", "R9-04": "Jane Removed", "R9-06": "Jane Removed", "R9-08": "Priya Sharedname"},
        "the output names them": "kept 5 findings internal. They name a person removed from outreach" in r.text,
    }, r.text)


@test("people: a finding one validator refuted stays internal until V6 settles it")
def refuted_conflict_is_disputed():
    base = {
        "research/R1-company.json": research(finding("R1-24", "The bank has 40 branches."), finding("R1-25", "The bank has 9 hubs.")),
        "validation/V1-factcheck.json": checks(verdicts=[row("R1-24", "refuted", "summary"), row("R1-25", "refuted", "page")]),
        "validation/V2-factcheck.json": checks(verdicts=[row("R1-24"), row("R1-25")]),
    }
    r = digest(base)
    settled = digest({**base, "validation/V6-catchup.json": checks(verdicts=[row("R1-24")])})
    unsettled = digest({**base, "validation/V6-catchup.json": checks(verdicts=[row("R1-24", "unverified", "summary")])})
    refuted = digest({**base, "validation/V6-catchup.json": checks(verdicts=[row("R1-24", "refuted", "summary")])})
    rec = r.recs.get("R1-24", {})
    expect({
        "the stronger check still decides the verdict": rec.get("verdict") == "confirmed" and rec.get("how_checked") == "page",
        "but the record is not prospect-safe": rec.get("prospect_safe") is False and rec.get("disputed") is True,
        "it is internal, with the reason in its notes": state(r, "R1-24") == "internal" and "disputed" in rec.get("notes", {}),
        "stats and the output name it": r.stats["disputed"] == ["R1-24"] and "disputed findings: 1." in r.text,
        "a refute on an equal check still drops the finding": "R1-25" not in r.recs,
        "a V6 confirm settles it: safe again": settled.recs["R1-24"]["prospect_safe"] is True and settled.stats["disputed"] == [],
        "a V6 unverified row does not settle it": unsettled.recs["R1-24"]["prospect_safe"] is False,
        "a V6 refute drops it": "R1-24" not in refuted.recs,
    }, r.text)


# ------------------------------------------------------------------ decision 7: stats after the relabel
@test("stats: verdicts are counted after the digest relabels them, and the merge copies those counts")
def stats_after_relabel():
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        write(work, {
            "research/R1-company.json": research(
                finding("R1-23", "Marked corrected, with no new text."),
                finding("R1-25", "Old news, confirmed.", source_date="2023-01"),
                finding("R1-26", "A confirmed fact."),
                finding("R1-27", "A fact with a wrong detail."),
                finding("R1-28", "Nobody looked at this one.")),
            "research/R2-buying-centres.json": research(finding("R2-01", "Jane Removed is Head of Service at the bank.", person="Jane Removed")),
            "validation/V1-factcheck.json": checks(verdicts=[
                row("R1-23", "corrected"), row("R1-25"), row("R1-26"), row("R1-27", "corrected", corrected_claim="A fact with the right detail."),
                row("R2-01")]),
            "validation/V3-people-check.json": checks(people=[{"name": "Jane Removed", "verdict": "unknown", "finding_refs": []}],
                                                      remove_from_outreach=["Jane Removed"]),
            "parts/a.json": {"meta": {"run_date": RUN}},
        })
        d = run_engine("digest.py", work, "--run-date", RUN)
        recs, s, _ = read_digest(work)
        m = run_engine("merge_parts.py", work)
        stamp = json.loads((work / "dossier.json").read_text())["meta"]["validation"] if (work / "dossier.json").is_file() else {}
        expect({
            "corrected with no claim is counted as unverified": recs["R1-23"]["verdict"] == "unverified" and s["unverified"] == 1,
            "only the real correction is counted as corrected": s["corrected"] == 1,
            "a confirmed fact that is too old is counted as stale": recs["R1-25"]["verdict"] == "stale" and s["stale"] == 1 and s["confirmed"] == 1,
            "the top-level counts match the records": all(s[k] == s["verdicts"][k] for k in ("confirmed", "corrected", "unverified", "stale", "not_checked")),
            "a blocked people finding is checked, but not confirmed": "R2-01" not in recs and s["facts_checked"] == 5 and s["facts_total"] == 6,
            "the summary line gives the same numbers": "5 fact-checked (1 confirmed, 1 corrected, 0 dropped), 1 not checked" in d.text,
            "the merge copies them to the validation stamp": m.code == 0 and stamp.get("corrected") == 1 and stamp.get("confirmed") == 1
            and stamp.get("facts_checked") == 5,
        }, d.text + m.text)


# ------------------------------------------------------------------ decision 8: a half-written research file
@test("a research file marked in_progress is still read")
def in_progress_is_read():
    r = digest({"research/R1-company.json": {**research(finding("R1-01", "The bank has 40 branches.")), "status": "in_progress"},
                "validation/V1-factcheck.json": checks(verdicts=[row("R1-01")])})
    expect({"its finding is in the digest": "R1-01" in r.recs and r.recs["R1-01"]["prospect_safe"] is True}, r.text)


# ------------------------------------------------------------------ merge_parts.py
def merged(part, digest_first=True, old=None):
    """Digest the base folder, add one part, merge. Returns code, text and the dossier (or None)."""
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        write(work, {**base_folder(), "parts/a.json": part})
        if old is not None:
            write(work, {"dossier.json": old})
        if digest_first:
            run_engine("digest.py", work, "--run-date", RUN)
        r = run_engine("merge_parts.py", work)
        r.dossier = json.loads((work / "dossier.json").read_text()) if (work / "dossier.json").is_file() and old is None else None
        return r


GOOD_PART = {"meta": {"run_date": RUN}, "why_now": [{"what": "Branches.", "evidence": ["R1-01"]}],
             "incumbents": [{"layer": "Telephony", "vendor": "Madeup Voice", "evidence": ["R1-01"],
                             "vs_sprinklr": [{"criterion": "one_desk", "verdict": "unknown", "note": "", "source": "R2-02"}]}]}


@test("merge: a part may hold a record back with one id given as text")
def hold_back_as_text():
    listed = merged({**GOOD_PART, "not_prospect_safe": ["R1-01"]})
    as_text = merged({**GOOD_PART, "not_prospect_safe": "R1-01"})
    plain = merged(GOOD_PART)

    def safe(r):
        return next(e for e in r.dossier["evidence"] if e["id"] == "R1-01")["prospect_safe"]
    expect({
        "with no hold the record is prospect-safe": plain.code == 0 and safe(plain) is True,
        "a list of ids holds it back": listed.code == 0 and safe(listed) is False,
        "one id as text holds it back too": as_text.code == 0 and safe(as_text) is False,
    }, as_text.text)


@test("merge: a badly shaped part stops the merge with one plain line, never a traceback")
def bad_parts_stop_plainly():
    cases = {
        "a part that is not JSON": (merged('{"meta": '), "a part cannot be read: a.json"),
        "meta a list": (merged({**GOOD_PART, "meta": ["x"]}), "a.json: meta must be an object"),
        "extra_evidence a text": (merged({**GOOD_PART, "extra_evidence": "S-01"}), "a.json: extra_evidence must be a list of evidence records"),
        "extra_evidence row a text": (merged({**GOOD_PART, "extra_evidence": ["S-01"]}), "a.json: extra_evidence must be a list of evidence records"),
        "extra_evidence with no id": (merged({**GOOD_PART, "extra_evidence": [{"evidence_type": "inferred", "method": "m"}]}),
                                      "a.json: every extra_evidence record needs a text id"),
        "extra_evidence id a list": (merged({**GOOD_PART, "extra_evidence": [{"id": ["S-01"], "evidence_type": "inferred", "method": "m"}]}),
                                     "a.json: every extra_evidence record needs a text id"),
        "not_prospect_safe a number": (merged({**GOOD_PART, "not_prospect_safe": 7}), "a.json: not_prospect_safe must be a list of evidence ids"),
        "not_prospect_safe with a list inside": (merged({**GOOD_PART, "not_prospect_safe": [["R1-01"]]}),
                                                 "a.json: not_prospect_safe must be a list of evidence ids"),
        "incumbents a text": (merged({**GOOD_PART, "incumbents": "none"}), "merge: incumbents must be a list of objects"),
        "vs_sprinklr source a list": (merged({**GOOD_PART, "incumbents": [{"vs_sprinklr": [{"source": ["R1-01"]}]}]}),
                                      "merge: incumbents[0].vs_sprinklr: every source must be text"),
        "meta.validation a text": (merged({**GOOD_PART, "meta": {"run_date": RUN, "validation": "passed"}}), "merge: meta.validation must be an object"),
        "no digest yet": (merged(GOOD_PART, digest_first=False), "Run engine/digest.py on this folder first"),
    }
    wanted = {}
    for label, (r, line) in cases.items():
        wanted[f"{label}: stops with a non-zero exit"] = r.code != 0
        wanted[f"{label}: no traceback"] = "Traceback" not in r.text
        wanted[f"{label}: says what is wrong"] = line in r.text
        wanted[f"{label}: writes no dossier"] = r.dossier is None
    expect(wanted)


@test("fuzz: every field of a part and of the last dossier, with every wrong type, never crashes the merge")
def merge_fuzz():
    import merge_parts as merge_module
    question = {"id": "time_to_answer", "answer": None, "basis": "unknown", "evidence": [], "how_to_see": "Live test: LT-1."}
    part = {**copy.deepcopy(GOOD_PART), "upcoming_dates": [{"date": "2026-12-05", "event": "Results day", "use": "Ask"}],
            "channels": [{"id": "phone", "name": "Phone", "questions": [question], "volume": {"evidence": ["S-01"]}}],
            "extra_evidence": [{"id": "S-01", "claim": "About 4M calls a year.", "evidence_type": "inferred", "method": "Total x share.", "confidence": "medium"}],
            "not_prospect_safe": ["R1-01"], "summary": "a stray key"}
    live = {"id": "LT-1", "claim": "A person answered in four minutes.", "evidence_type": "first_hand", "via": "sdr_live_test",
            "how_checked": "live_test", "verdict": "confirmed", "confidence": "medium", "source_url": "https://example.com/contact",
            "source_date": "2026-11-25", "category": "channel", "prospect_safe": True}
    old = {"evidence": [live], "channels": [{"id": "phone", "questions": [{**question, "answer": "Four minutes.", "basis": "observed", "evidence": ["LT-1"]}]}],
           "journey": {"stages": [{"break_points": [{"id": "BP-1", "evidence": ["LT-1"]}]}]}}
    crashes, runs = [], 0
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        write(work, base_folder())
        if run_engine("digest.py", work, "--run-date", RUN).code != 0:
            raise AssertionError("the digest of the base folder failed")
        (work / "parts").mkdir()
        for label, doc in (("part", part), ("last dossier", old)):
            for path in paths_in(doc):
                for value in BAD:
                    changed = copy.deepcopy(doc)
                    put(changed, path, value)
                    (work / "parts" / "a.json").write_text(json.dumps(changed if label == "part" else part))
                    (work / "dossier.json").write_text(json.dumps(changed if label == "last dossier" else old))
                    ended, _ = call_quietly(merge_module, work)
                    runs += 1
                    if ended is not None and not ended.startswith("exit "):
                        crashes.append(f"{label} {'.'.join(map(str, path))} = {json.dumps(value)} -> {ended}")
    expect({f"{runs} runs, no crash": not crashes, "the fuzz covers at least 500 runs": runs >= 500},
           f"{len(crashes)} crashed. First: {crashes[:3]}")


# ------------------------------------------------------------------ round two: a mark is never lost to how its id is written
def marked(**v5_or_other):
    """Two page-confirmed findings, then one more validator file. Returns the digest run."""
    name = v5_or_other.pop("file", "validation/V5-red-team.json")
    return digest({
        "research/R1-company.json": research(finding("R1-18", "An outage hit the app in August."),
                                             finding("R1-19", "Service is a board priority.")),
        "validation/V1-factcheck.json": checks(verdicts=[row("R1-18"), row("R1-19")]),
        name: checks(**v5_or_other),
    })


def issue(**fields):
    return {"risk_type": "tone", "why": "Reads as a threat.", "fix": "Drop it.", "severity": "block", **fields}


@test("ids: a red-team block reaches its finding however the id is written")
def block_survives_any_spelling():
    runs = {
        "the id in finding_ref, a field path in finding_ref_or_field": marked(issues=[issue(
            finding_ref_or_field="prospect_view.observations[1]", finding_ref="R1-18")]),
        "a lower-case id": marked(issues=[issue(finding_ref_or_field="r1-18")]),
        "an en dash": marked(issues=[issue(finding_ref_or_field="R1\u201318")]),
        "a minus sign": marked(issues=[issue(finding_ref_or_field="R1\u221218")]),
        "spaces round the dash": marked(issues=[issue(finding_ref_or_field="R1 - 18")]),
        "leading zeros": marked(issues=[issue(finding_ref_or_field="R1-018")]),
        "the older key finding_id": marked(issues=[issue(finding_id="R1-18")]),
        "the list key finding_refs": marked(issues=[issue(finding_refs=["R1-18"])]),
        "a bare id key that a finding has": marked(issues=[issue(id="R1-18")]),
        "issues as an object keyed by id": marked(issues={"R1-18": {"severity": "block", "why": "Tone."}}),
        "issues as one row, not in a list": marked(issues=issue(finding_ref="R1-18")),
        "an issue row that is only the id": marked(issues=["R1-18"]),
    }
    wanted = {}
    for label, r in runs.items():
        rec = r.recs.get("R1-18", {})
        wanted[f"{label}: the finding is blocked"] = rec.get("prospect_safe") is False and "red_team" in rec.get("notes", {})
        wanted[f"{label}: the other finding stays safe"] = r.recs["R1-19"]["prospect_safe"] is True
        wanted[f"{label}: counted as one block, no traceback"] = r.stats["red_team"]["block"] == 1 and r.code == 0 and "Traceback" not in r.text
    both = marked(issues=[issue(finding_ref_or_field="R1-18 and R1-19")])
    wanted["two ids in one row block both findings"] = not both.recs["R1-18"]["prospect_safe"] and not both.recs["R1-19"]["prospect_safe"]
    own_number = marked(issues=[issue(id="V5-01", finding_ref_or_field="prospect_view.headline")])
    wanted["a row's own number is not taken for a finding id"] = own_number.recs["R1-18"]["prospect_safe"] is True \
        and own_number.stats["unmatched_refs"] == []
    expect(wanted)


@test("ids: internal_only, safe_for_prospect and irrelevant_findings take an id, a list of ids or rows")
def marks_survive_any_shape():
    internal = {
        "a list of ids": marked(internal_only=["R1-19"]),
        "one id as text": marked(internal_only="R1-19"),
        "a lower-case id in a row": marked(internal_only=[{"finding_ref": "r1-19", "why": "Sensitive."}]),
        "rows keyed finding_ref_or_field": marked(internal_only=[{"finding_ref_or_field": "R1-19", "why": "Sensitive."}]),
        "an object keyed by id": marked(internal_only={"R1-19": "Sensitive."}),
    }
    irrelevant = {
        "rows of objects": marked(file="validation/V4-icp-judge.json", irrelevant_findings=[{"finding_ref": "R1-19"}]),
        "a lower-case id": marked(file="validation/V4-icp-judge.json", irrelevant_findings=["r1-19"]),
        "one id as text, with an en dash": marked(file="validation/V4-icp-judge.json", irrelevant_findings="R1\u201319"),
        "an object keyed by id": marked(file="validation/V4-icp-judge.json", irrelevant_findings={"R1-19": "Off topic."}),
    }
    hint = marked(safe_for_prospect=["R1-18"])
    wanted = {}
    for label, r in internal.items():
        rec = r.recs["R1-19"]
        wanted[f"internal_only as {label}: the finding is internal"] = rec["prospect_safe"] is False and "internal_only" in rec.get("notes", {})
        wanted[f"internal_only as {label}: no 'Skipped' or 'Ignored' line"] = "Skipped" not in r.text and "Ignored" not in r.text \
            and r.stats["bad_values"] == []
    for label, r in irrelevant.items():
        rec = r.recs["R1-19"]
        wanted[f"irrelevant_findings as {label}: the finding is marked and internal"] = rec["prospect_safe"] is False \
            and rec.get("notes", {}).get("irrelevant") is True and r.stats["bad_values"] == []
    wanted["safe_for_prospect as a list of ids is read as a note"] = "safe_for_prospect" in hint.recs["R1-18"].get("notes", {})
    wanted["the keep-internal note carries the reason from an object keyed by id"] = \
        internal["an object keyed by id"].recs["R1-19"]["notes"]["internal_only"] == "Sensitive."
    expect(wanted)


@test("ids: a verdict row reaches its finding in any case, and a refute still drops it")
def verdict_rows_survive_any_spelling():
    def second_check(**v2_row):
        return marked(file="validation/V2-factcheck.json", verdicts=[v2_row])
    lower = second_check(finding_ref="r1-19", verdict="refuted", how_checked="page")
    dash = second_check(finding_ref="R1\u201319", verdict="refuted", how_checked="page")
    older_key = second_check(finding_id="R1-19", verdict="refuted", how_checked="page")
    with_stop = second_check(finding_ref="R1-19", verdict="Refuted.", how_checked="page")
    expect({
        "a refute with a lower-case id drops the finding": "R1-19" not in lower.recs and [x["id"] for x in lower.stats["refuted"]] == ["R1-19"],
        "a refute with an en dash drops the finding": "R1-19" not in dash.recs,
        "a refute under the older key finding_id drops the finding": "R1-19" not in older_key.recs,
        "a verdict word with a full stop is still read": "R1-19" not in with_stop.recs,
        "the other finding is untouched": all(r.recs["R1-18"]["prospect_safe"] is True for r in (lower, dash, older_key, with_stop)),
    })


@test("ids: a row whose id matches no finding is printed and listed in stats, never dropped in silence")
def unmatched_rows_are_named():
    r = digest({
        "research/R1-company.json": research(finding("R1-18", "An outage hit the app in August.")),
        "validation/V1-factcheck.json": checks(verdicts=[row("R1-18"), row("R1-81", "refuted", "page"), {"verdict": "refuted", "how_checked": "page"}]),
        "validation/V4-icp-judge.json": checks(irrelevant_findings=["R1-82"]),
        "validation/V5-red-team.json": checks(issues=[issue(finding_ref_or_field="R1-83"), issue(finding_ref_or_field="prospect_view.headline")],
                                              internal_only=["R1-84", "not an id"]),
        "validation/V3-people-check.json": checks(people=[{"name": "Fay Listref", "verdict": "current", "finding_refs": ["R2-85"]}],
                                                  remove_from_outreach=[]),
    })
    refs = {(u["file"], u["block"], u["ref"]) for u in r.stats.get("unmatched_refs", [])}
    clean = marked(issues=[issue(finding_ref_or_field="R1-18")])
    expect({
        "a verdict on an unknown id is listed": ("V1-factcheck", "verdicts", "R1-81") in refs,
        "an irrelevant mark on an unknown id is listed": ("V4-icp-judge", "irrelevant_findings", "R1-82") in refs,
        "an issue on an unknown id is listed": ("V5-red-team", "issues", "R1-83") in refs,
        "an internal_only mark on an unknown id is listed": ("V5-red-team", "internal_only", "R1-84") in refs,
        "a people row's unknown finding_ref is listed": any(u[2] == "R2-85" for u in refs),
        "each is printed with its file": "V5-red-team.json: a row in issues points at R1-83. No finding has this id" in r.text
        and "V1-factcheck.json: a row in verdicts points at R1-81. No finding has this id" in r.text,
        "the output ends with a count": "5 validator rows point at an id no finding has" in r.text,
        "a verdict or keep-internal row with no id at all is named": "V1-factcheck.json verdicts row 3" in r.stats["rows_with_no_id"]
        and "V5-red-team.json internal_only row 2" in r.stats["rows_with_no_id"] and "gives no finding id" in r.text,
        "an issue on a dossier field is not called unmatched": not any("prospect_view" in u[2] for u in refs),
        "the finding that was matched is untouched": r.recs["R1-18"]["prospect_safe"] is True,
        "a clean run lists nothing": clean.stats["unmatched_refs"] == [] and clean.stats["rows_with_no_id"] == []
        and "No finding has this id" not in clean.text,
    }, r.text)


@test("wrong types: the closing line is true. It says each value is named, not that it was read the cautious way")
def closing_line_is_true():
    r = with_change("validation/V4-icp-judge.json", set_key("irrelevant_findings", 3))
    expect({
        "the false line is gone": "was read the cautious way" not in r.text,
        "the line says what happened": "1 values in agent files had the wrong type. Each is named above, with what was done with it" in r.text,
    }, r.text)


# ------------------------------------------------------------------ round two: V6 is known by its agent id, not by a file name
@test("catch-up: V6's file is known however its name is spelled")
def v6_file_name_spellings():
    wanted = {}
    for name in ("v6-catchup.json", "V6_catchup.json", "V6.json", "V6catchup.json", "v6_catch-up.json", "catchup.json"):
        r = digest({**CORRECTED, f"validation/{name}": checks(verdicts=[row("C2-06")])})
        rec = r.recs["C2-06"]
        wanted[f"{name}: the corrected claim stays"] = rec["claim"] == FIXED and rec["verdict"] == "corrected"
        wanted[f"{name}: the first wording is in no index"] = FIRST not in r.index
        wanted[f"{name}: V6's page read counts and is no conflict"] = rec["prospect_safe"] is True and r.stats["verdict_conflicts"] == []
    other = digest({**CORRECTED, "validation/V2-factcheck.json": checks(verdicts=[row("C2-06")])})
    wanted["V2 is still an ordinary validator: its confirm is a disagreement"] = other.stats["verdict_conflicts"] == ["C2-06"]
    expect(wanted)


@test("catch-up: a validator file named in lower case still cannot rule on its own finding")
def self_rows_any_case():
    r = digest({
        "research/R1-company.json": research(finding("R1-18", "An outage hit the app in August.")),
        "validation/v6-catchup.json": {**checks(verdicts=[row("V6-01"), row("R1-18")]),
                                       "findings": [finding("V6-01", "A new fact V6 found.")]},
    })
    expect({
        "the row on its own finding is ignored": r.stats["self_verdict_rows_ignored"] == 1 and r.recs["V6-01"]["verdict"] == "not_checked",
        "its row on a research finding counts": r.recs["R1-18"]["checked_by"] == "V6",
    }, r.text)


# ------------------------------------------------------------------ round two: a finding cannot buy itself a longer life
@test("category: 'ai' never stretches the limit of a people or why-now finding")
def own_category_cannot_stretch():
    old = dict(source_date="2025-10", category="ai")  # 13 months before the run
    r = digest({
        "research/R2-buying-centres.json": research(finding("R2-05", "A leader spoke about the assistant.", **old)),
        "research/R9-people-hooks.json": research(finding("R9-05", "A leader posted about the assistant.", source_date="2026-04", category="ai")),
        "research/R8-triggers.json": research(finding("R8-02", "The assistant was shown at an event.", **old)),
        "research/R7-ai.json": research(finding("R7-02", "The assistant handles card blocks.", **old)),
        "research/C2-channel-assistant-messaging.json": research(finding("C2-07", "The assistant launched.", **old)),
        "research/R3a-stack.json": research(finding("R3a-02", "The assistant runs on its own platform.", **old)),
        "validation/V2-factcheck.json": checks(verdicts=[row(i) for i in ("R2-05", "R9-05", "R8-02", "R7-02", "C2-07", "R3a-02")]),
    })
    c = r.recs
    expect({
        "an R2 finding marked ai stays a person fact, stale at 13 months": c["R2-05"]["category"] == "person" and c["R2-05"]["verdict"] == "stale"
        and c["R2-05"]["prospect_safe"] is False,
        "an R9 finding marked ai is stale at 7 months": c["R9-05"]["category"] == "person" and c["R9-05"]["verdict"] == "stale",
        "an R8 finding marked ai stays a trigger, stale at 13 months": c["R8-02"]["category"] == "trigger" and c["R8-02"]["verdict"] == "stale",
        "the record says why": "ages as a person fact" in c["R2-05"]["notes"]["category"],
        "an R7 finding is an ai fact as before": c["R7-02"]["category"] == "ai" and c["R7-02"]["prospect_safe"] is True,
        "a channel finding marked ai still ages as ai": c["C2-07"]["category"] == "ai" and c["C2-07"]["prospect_safe"] is True,
        "a stack finding marked ai still ages as ai": c["R3a-02"]["category"] == "ai" and c["R3a-02"]["prospect_safe"] is True,
    }, r.text)


# ------------------------------------------------------------------ round two: the people join
def people_run(v3, extra=None):
    return digest({
        "research/R1-company.json": research(finding("R1-20", "CEO Jane Removed said service is a priority.")),
        "research/R2-buying-centres.json": research(
            finding("R2-04", "Jane Removed is Head of Service at the bank."),
            buying_centres=[{"centre": "Service", "people": [{"name": "Jane Removed", "finding_id": "R2-04"}, {"name": "Arlo Kept"}]}]),
        "research/R9-people-hooks.json": research(finding("R9-01", "Jane Removed spoke at a summit."),
                                                  finding("R9-04", "Ms Removed gave a keynote on service."),
                                                  finding("R9-05", "Arlo Kept spoke at the same event."), *(extra or [])),
        "validation/V1-factcheck.json": checks(verdicts=[row(i) for i in ("R1-20", "R2-04", "R9-01", "R9-04", "R9-05")]),
        "validation/V3-people-check.json": checks(**v3),
    })


@test("people: a removed person is removed however V3 writes the name or the row")
def removed_person_any_shape():
    runs = {
        "a title before the name": people_run({"remove_from_outreach": ["Ms Jane Removed"], "people": []}),
        "a role in brackets": people_run({"remove_from_outreach": ["Jane Removed (Head of Service)"], "people": []}),
        "a role after a comma": people_run({"remove_from_outreach": ["Jane Removed, Head of Service"], "people": []}),
        "the surname first": people_run({"remove_from_outreach": ["Removed, Jane"], "people": []}),
        "a row with the key person": people_run({"remove_from_outreach": [{"person": "Jane Removed", "why": "Left."}], "people": []}),
        "an object keyed by name": people_run({"remove_from_outreach": {"Jane Removed": "Left in October."}}),
        "a moved row and no remove_from_outreach key": people_run({"people": [{"name": "Jane Removed", "verdict": "moved"}]}),
        "the verdict word left": people_run({"people": [{"name": "Jane Removed", "verdict": "left"}], "remove_from_outreach": []}),
        "the verdict word Departed": people_run({"people": [{"name": "Jane Removed", "verdict": "Departed"}], "remove_from_outreach": []}),
        "the verdict word gone": people_run({"people": [{"person": "Jane Removed", "verdict": "gone"}], "remove_from_outreach": []}),
    }
    wanted = {}
    for label, r in runs.items():
        wanted[f"{label}: her people findings leave the digest"] = sorted(b["id"] for b in r.stats["blocked"]) == ["R2-04", "R9-01"]
        wanted[f"{label}: findings that name her are internal"] = sorted(x["id"] for x in r.stats["kept_internal"]) == ["R1-20", "R9-04"] \
            and r.recs["R1-20"]["prospect_safe"] is False
        wanted[f"{label}: one person removed, the other untouched"] = r.stats["people_removed"] == 1 and r.recs["R9-05"]["prospect_safe"] is True
        wanted[f"{label}: no bad-value line"] = r.stats["bad_values"] == [] and r.code == 0
    expect(wanted)


@test("people: an unknown verdict word is printed and read as unknown, and a removed name no finding holds is printed")
def people_oddities_are_named():
    odd = people_run({"people": [{"name": "Jane Removed", "verdict": "on sabbatical", "finding_refs": ["R2-04"]}], "remove_from_outreach": []})
    lost = people_run({"remove_from_outreach": ["Jane Removed", "Zed Nowhere", {"role": "no name here"}], "people": []})
    expect({
        "the unknown word is printed": "people row Jane Removed: verdict 'on sabbatical' is not current, likely_current, moved or unknown. "
                                       "Read as unknown" in odd.text and odd.stats["people_odd_verdicts"] == ["Jane Removed"],
        "read as unknown: V3's row on her finding counts as unverified": "V3 unverified (summary)" in odd.recs["R2-04"]["notes"].get("conflict", ""),
        "she is not removed by an unknown word": odd.stats["people_removed"] == 0,
        "a removed name that no finding holds is printed": "removed from outreach, but no finding names this person: Zed Nowhere" in lost.text
        and lost.stats["removed_people_in_no_finding"] == ["Zed Nowhere"],
        "a person who was found is not printed": "no finding names this person: Jane Removed" not in lost.text,
        "an entry with no name is printed": "remove_from_outreach: 1 of 3 entries give no name" in lost.text,
    }, odd.text + lost.text)


@test("people: a full name in a company finding is caught with any spacing, a middle initial, or the surname first")
def full_name_any_spacing():
    claims = {
        "R1-30": "Jane  Removed said service is a priority.", "R1-31": "Jane\u00a0Removed said service is a priority.",
        "R1-32": "Jane\nRemoved said service is a priority.", "R1-33": "Jane A. Removed said service is a priority.",
        "R1-34": "J. Removed said service is a priority.", "R1-35": "Removed, Jane said service is a priority.",
        "R1-36": "JANE REMOVED said service is a priority.", "R1-37": "Removed staff were moved to chat in June.",
        "R1-38": "Jane Kept said the same. Then Removed services came back.",
    }
    r = digest({
        "research/R1-company.json": research(*[finding(i, c) for i, c in claims.items()]),
        "validation/V1-factcheck.json": checks(verdicts=[row(i) for i in claims]),
        "validation/V3-people-check.json": checks(people=[{"name": "Jane Removed", "verdict": "moved"}], remove_from_outreach=["Jane Removed"]),
    })
    labels = {"R1-30": "two spaces", "R1-31": "a no-break space", "R1-32": "a line break", "R1-33": "a middle initial",
              "R1-34": "an initial and the surname", "R1-35": "the surname first", "R1-36": "capitals"}
    expect({
        **{f"{what}: internal": r.recs[i]["prospect_safe"] is False and "removed_person" in r.recs[i].get("notes", {}) for i, what in labels.items()},
        "the surname as an ordinary word in a company finding is still safe": r.recs["R1-37"]["prospect_safe"] is True
        and r.recs["R1-38"]["prospect_safe"] is True,
    }, r.text)


# ------------------------------------------------------------------ round two: nobody but the SDR makes a live test
@test("live tests: an agent file cannot mint an LT record")
def agents_cannot_mint_live_tests():
    lt = finding("LT-3", "The phone menu asks for the card number twice.", evidence_type="first_hand", via="sdr_live_test")
    r = digest({
        "research/R6-journey-walk.json": research(lt, finding("R6-01", "The phone menu has five options.")),
        "research/R4-channels-volume.json": research(finding("lt-4", "Chat answered in two minutes.", via="sdr_live_test"),
                                                     finding("R4-09", "Seen in a test.", evidence_type="first_hand", via="sdr_live_test")),
        "validation/V1-factcheck.json": checks(verdicts=[row("LT-3", "confirmed", "summary"), row("R6-01"), row("R4-09")]),
    })
    expect({
        "the LT finding is not in the digest": "LT-3" not in r.recs and "lt-4" not in r.recs,
        "no record says live_test": r.stats["how_checked"]["live_test"] == 0 and all(x["how_checked"] != "live_test" for x in r.recs.values()),
        "no record carries via sdr_live_test": all(x["via"] != "sdr_live_test" for x in r.recs.values()),
        "a first-hand claim seen in 'a live test' by an agent is downgraded": r.recs["R4-09"]["evidence_type"] == "disclosed",
        "the skip is printed with the file and the id": "skip R6-journey-walk: finding LT-3 uses a live-test id" in r.text,
        "stats list the skipped ids": sorted(r.stats["live_test_ids_skipped"]) == ["LT-3", "lt-4"],
        "the other findings are read as usual": r.recs["R6-01"]["prospect_safe"] is True,
        "the verdict row on it is listed as unmatched": [u["ref"] for u in r.stats["unmatched_refs"]] == ["LT-3"],
    }, r.text)


# ------------------------------------------------------------------ round two: a disputed finding has a way out
@test("disputed: the message says what to do, and promises a V6 check only for a cited record")
def disputed_message_is_true():
    r = digest({
        "research/R1-company.json": research(finding("R1-24", "The bank has 40 branches.")),
        "validation/V1-factcheck.json": checks(verdicts=[row("R1-24", "refuted", "summary")]),
        "validation/V2-factcheck.json": checks(verdicts=[row("R1-24")]),
    })
    rec = r.recs["R1-24"]
    expect({
        "the record is disputed and internal": rec.get("disputed") is True and rec["prospect_safe"] is False,
        "it is not marked pending, so nothing waits for V6": not rec.get("pending") and state(r, "R1-24") == "internal",
        "the output says what to do": "only when prospect text, a contact or outreach cites it. Otherwise drop it" in r.text,
        "the output does not promise a V6 check": "until V6 checks them" not in r.text,
        "the record's note says the same": "Otherwise drop it" in rec["notes"]["disputed"],
    }, r.text)


# ------------------------------------------------------------------ round two: a run cannot be dated in the future
@test("run date: a date after today stops the digest with one line")
def future_run_date_stops():
    from datetime import date, timedelta
    files = {"research/R1-company.json": research(finding("R1-50", "The bank has 40 branches.", source_date="2027-01"))}

    def at(run_date, how="argument"):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            docs = files if how == "argument" else {k: {**v, "run_date": run_date} for k, v in files.items()}
            write(work, docs)
            r = run_engine("digest.py", work, *(["--run-date", run_date] if how == "argument" else []))
            r.wrote = (work / "digest" / "evidence.jsonl").is_file()
            return r
    far = at("2099-06-30")
    soon = at((date.today() + timedelta(days=3)).isoformat())
    from_files = at("2099-06-30", how="research files")
    today = at(date.today().isoformat())
    expect({
        "a far date stops the digest": far.code == 1 and not far.wrote,
        "with one plain line, no traceback": "is after today" in far.text and "Traceback" not in far.text and len(far.text.strip().splitlines()) == 1,
        "three days ahead stops it too": soon.code == 1 and not soon.wrote,
        "a future date in the research files stops it too": from_files.code == 1 and "from the research files" in from_files.text,
        "today's date runs": today.code == 0 and today.wrote,
    }, far.text + soon.text + today.text)


# ------------------------------------------------------------------ runner
def run():
    """Run every test. Prints one line per test, in the style of tests/test_gates.py. Returns (passed, total)."""
    passed = 0
    for name, fn in TESTS:
        try:
            fn()
            ok, detail = True, ""
        except AssertionError as e:
            ok, detail = False, str(e)
        except Exception as e:  # a crash is a failed test
            ok, detail = False, f"crashed: {type(e).__name__}: {e}"
        passed += ok
        print(f"{'ok  ' if ok else 'FAIL'}  {name}" + (f"\n        {detail[:1500]}" if detail else ""))
    return passed, len(TESTS)


if __name__ == "__main__":
    done, total = run()
    print(f"\n{done} of {total} digest and merge tests passed")
    sys.exit(0 if done == total else 1)
