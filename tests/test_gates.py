#!/usr/bin/env python3
"""Mutation tests for the code gates in engine/validate.py, and end-to-end checks of digest.py and merge_parts.py.

Usage: python3 tests/test_gates.py
Exit 0 = every test passed. Exit 1 = at least one failed. No pytest needed.

Each "must fail" test changes one thing in a copy of the fictional sample dossier.
The gate must then fail, and the failure must say why. Each "must pass" test checks
that the gate does not block honest content. The untouched sample must pass.
"""
import copy
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "engine"))
import validate as gates  # noqa: E402
import value_model  # noqa: E402

SAMPLE = json.loads((ROOT / "accounts" / "_sample" / "dossier.json").read_text())
results = []


def report(name, ok, detail=""):
    results.append(ok)
    print(f"{'ok  ' if ok else 'FAIL'}  {name}" + (f"\n        {detail}" if detail and not ok else ""))


def evidence(d, **want):
    """First evidence record that matches every key given."""
    return next(e for e in d["evidence"] if all(e.get(k) == v for k, v in want.items()))


def incumbent(d, **want):
    return next(i for i in d["incumbents"] if all(i.get(k) == v for k, v in want.items()))


def first_email(d):
    return next(st for seq in d["outreach"]["sequences"] for st in seq["steps"] if st["channel"] == "email")


def must_fail(name, change, expect):
    """Apply one change to a copy of the sample. Validation must fail with a message that contains `expect`."""
    d = copy.deepcopy(SAMPLE)
    try:
        change(d)
        errors, _, _ = gates.validate(d)
    except Exception as e:  # a crash is a failed test, not a failed gate
        return report(name, False, f"crashed: {type(e).__name__}: {e}")
    hit = [e for e in errors if expect.lower() in e.lower()]
    report(name, bool(hit), f"wanted an error containing '{expect}'. Got: {errors[:3] or 'no errors'}")


def must_pass(name, change, warn=None):
    """Apply one change. Validation must still pass. `warn` is text one of the warnings must contain."""
    d = copy.deepcopy(SAMPLE)
    try:
        change(d)
        errors, warnings, _ = gates.validate(d)
    except Exception as e:
        return report(name, False, f"crashed: {type(e).__name__}: {e}")
    ok = not errors and (warn is None or any(warn.lower() in w.lower() for w in warnings))
    report(name, ok, f"errors: {errors[:3]}. warnings: {warnings[:6]}")


def check(name, fn):
    try:
        ok = bool(fn())
        report(name, ok, "the check returned false")
    except Exception as e:
        report(name, False, f"crashed: {type(e).__name__}: {e}")


# ------------------------------------------------------------------ the sample itself
must_pass("the untouched sample passes", lambda d: None)


# ------------------------------------------------------------------ the eight mutations of spec B5
def safe_on_summary(d):
    evidence(d, how_checked="summary")["prospect_safe"] = True


def vendor_in_outreach(d):
    row = next(i for i in d["incumbents"] if i.get("say_rule") != "may_name" and gates.incumbent_names(i))
    first_email(d)["body"] += f" We know you run {row['vendor']} today."


def window_without_basis(d):
    dw = incumbent(d, vendor="Pingline Messaging")["decision_window"]
    assert dw["basis"] == "unknown"
    dw["from"], dw["to"] = "2027-Q1", "2027-Q4"


def confirmed_on_grade_c(d):
    row = incumbent(d, status="confirmed")
    row["evidence_grade"] = "C"


def icp_max_not_100(d):
    d["icp"]["scorecard"][0]["max"] = 40


def future_source_date(d):
    evidence(d, how_checked="page")["source_date"] = "2027-01-15"


def missing_gate(d):
    d["meta"]["validation"]["gates"] = [g for g in d["meta"]["validation"]["gates"] if not g["gate"].startswith("G4")]


def stage_of_nine(d):
    d["gap_map"][0]["stage"] = 9


must_fail("prospect-safe on a summary-only record", safe_on_summary, "how_checked is summary")
must_fail("vendor name in outreach", vendor_in_outreach, "names incumbent")
must_fail("decision window with basis unknown but dates set", window_without_basis, "basis 'unknown'")
must_fail("confirmed status on grade C", confirmed_on_grade_c, "needs evidence grade A")
must_fail("ICP maximum points do not add to 100", icp_max_not_100, "not 100")
must_fail("a source date after the run date", future_source_date, "after the run date")
must_fail("a missing gate", missing_gate, "gate G4 is missing")
must_fail("a stage of 9", stage_of_nine, "stage is a whole number from 1 to 7")


# ------------------------------------------------------------------ honest evidence labels (spec A1)
def old_format(d):
    for e in d["evidence"]:
        e.pop("how_checked", None)


def same_site_second_source(d):
    e = evidence(d, how_checked="two_sources")
    e["check_url"] = e["source_url"].replace("https://", "https://press.") + "/copy"


def first_hand_summary(d):
    e = evidence(d, evidence_type="first_hand", via="page")
    e["via"] = "search_summary"


def year_only_safe(d):
    evidence(d, prospect_safe=True, category="strategy")["source_date"] = "2026"


def summary_high_confidence(d):
    evidence(d, how_checked="summary")["confidence"] = "high"


def verdict_without_check(d):
    evidence(d, how_checked="not_checked")["verdict"] = "confirmed"


def live_test_without_via(d):
    evidence(d, how_checked="live_test")["via"] = "page"


def old_record_not_stale(d):
    e = evidence(d, category="channel", how_checked="page")
    e["source_date"] = "2025-01"
    e["stale"] = False


def person_on_summary_too_old(d):
    e = evidence(d, category="person", how_checked="page")
    e["source_date"], e["how_checked"], e["confidence"], e["prospect_safe"] = "2025-01-10", "summary", "medium", False


def person_rechecked_on_page(d):
    e = evidence(d, category="person", how_checked="page")
    e["source_date"], e["prospect_safe"], e["check_date"] = "2025-01-10", False, "2026-11-20"


def person_on_page_with_no_check_date(d):
    e = evidence(d, category="person", how_checked="page")
    e["source_date"], e["prospect_safe"] = "2025-01-10", False


def person_rechecked_long_ago(d):
    e = evidence(d, category="person", how_checked="page")
    e["source_date"], e["prospect_safe"], e["check_date"] = "2025-01-10", False, "2025-02-01"


def live_test_after_the_run(d):
    evidence(d, how_checked="live_test")["source_date"] = "2026-11-30"  # the SDR tested a week after the run


def live_test_in_the_far_future(d):
    evidence(d, how_checked="live_test")["source_date"] = "2099-01-01"


def pending_gate(d):
    d["meta"]["validation"]["gates"][1]["status"] = "pending"


must_fail("old-format dossier with no how_checked", old_format, "old-format")
must_fail("two_sources with a second source on the same site", same_site_second_source, "different website")
must_fail("first_hand seen only as a search summary", first_hand_summary, "first_hand needs via")
must_fail("prospect-safe on a year-only date", year_only_safe, "dated by year only")
must_fail("high confidence on a summary-only check", summary_high_confidence, "capped at medium")
must_fail("a verdict with how_checked not_checked", verdict_without_check, "does not fit")
must_fail("live_test without via sdr_live_test", live_test_without_via, "needs via 'sdr_live_test'")
must_fail("an old record not marked stale", old_record_not_stale, "Mark stale: true")
must_fail("an old person record checked by summary only", person_on_summary_too_old, "Mark stale: true")
must_pass("an old person record re-checked on a page this run", person_rechecked_on_page)
must_fail("an old person record with no date for the re-check", person_on_page_with_no_check_date, "Mark stale: true")
must_fail("an old person record re-checked long ago", person_rechecked_long_ago, "Mark stale: true")
must_pass("a live test dated after the run date", live_test_after_the_run)
must_fail("a live test dated in the future", live_test_in_the_far_future, "after the run date")
must_fail("a gate left pending", pending_gate, "must be pass or pass_with_notes")


def live_test_label_on_a_research_record(d):
    e = evidence(d, how_checked="page", category="channel")
    e["how_checked"], e["via"] = "live_test", "sdr_live_test"


def tool_review_marked_prospect_safe(d):
    e = evidence(d, about="tool")
    e.update({"how_checked": "page", "via": "page", "verdict": "confirmed", "confidence": "medium", "prospect_safe": True})


def reverify_pushed_out(d):
    d["meta"]["reverify_by"] = "2027-06-30"


def reverify_before_the_run(d):
    d["meta"]["reverify_by"] = d["meta"]["run_date"]


def reverify_brought_forward(d):
    d["meta"]["reverify_by"] = "2026-12-01"


def pending_record_in_prospect_view(d):
    d["prospect_view"]["strengths"][0]["evidence"] = ["R1-04"]  # confirmed, but only by a search summary


def internal_record_in_prospect_view(d):
    d["prospect_view"]["strengths"][0]["evidence"] = [evidence(d, verdict="unverified")["id"]]


must_fail("a summary-only record in the prospect view is named as pending", pending_record_in_prospect_view,
          "not prospect_safe. Pending: only a search summary was seen")
must_fail("an unverified record in the prospect view", internal_record_in_prospect_view, "which is not prospect_safe")
must_fail("a live-test label on a research record", live_test_label_on_a_research_record, "only the SDR's own live-test records")
must_fail("prospect-safe on evidence about a tool", tool_review_marked_prospect_safe, "about a tool, not the account")
must_fail("a re-verify date pushed past the rule", reverify_pushed_out, "is too late")
must_fail("a re-verify date on the run date", reverify_before_the_run, "is not after the run date")
must_pass("a re-verify date brought forward", reverify_brought_forward)


# ------------------------------------------------------------------ incumbent scorecard (spec A3)
def may_name_on_grade_c(d):
    row = incumbent(d, evidence_grade="C")
    row["say_rule"] = "may_name"


def vendor_not_in_evidence(d):
    incumbent(d, vendor="Harbourline Assist")["vendor"] = "Madeup Callworks"


def candidate_not_in_evidence(d):
    next(i for i in d["incumbents"] if i.get("candidate_vendor"))["candidate_vendor"] = "Possibly Madeup Socialworks"


def end_of_support_on_grade_c(d):
    row = next(i for i in d["incumbents"] if (i.get("decision_window") or {}).get("basis") == "vendor_end_of_support")
    row["evidence_grade"] = "C"


def assumed_term(d):
    dw = next(i["decision_window"] for i in d["incumbents"] if (i.get("decision_window") or {}).get("basis") == "stated_term")
    dw["arithmetic"] = "Signed 2025-03. Assumed three-year term. Ends about 2028-Q1."


def window_without_source(d):
    dw = next(i["decision_window"] for i in d["incumbents"] if (i.get("decision_window") or {}).get("basis") == "stated_term")
    dw["evidence"] = []


def comparison_with_bad_source(d):
    row = next(r for i in d["incumbents"] for r in i.get("vs_sprinklr", []) if r["verdict"] != "unknown")
    row["source"] = "our own opinion"


def unknown_pitch_capability(d):
    next(i for i in d["incumbents"] if i.get("pitch_what"))["pitch_what"] = ["not-a-capability"]


def confirmed_with_no_grade(d):
    incumbent(d, status="confirmed").pop("evidence_grade")


def analyst_source_without_a_date(d):
    row = next(r for i in d["incumbents"] for r in i.get("vs_sprinklr", []) if r["verdict"] != "unknown")
    row["source"] = "analyst: someone said so"


def tool_review_as_proof_of_use(d):
    row = incumbent(d, vendor="VoxCore CX")
    row["evidence"] = [evidence(d, about="tool")["id"]]
    row["since"]["evidence"] = []


must_fail("say_rule may_name on grade C", may_name_on_grade_c, "needs evidence grade A or B")
must_fail("confirmed status with the grade left out", confirmed_with_no_grade, "needs evidence grade A, not none")
must_fail("an analyst source with no date", analyst_source_without_a_date, "is not a capability id")
must_fail("a tool review as the only proof of use", tool_review_as_proof_of_use, "rests only on evidence about the tool")
must_fail("vendor not named in its evidence", vendor_not_in_evidence, "is not named in the claim or quote")
must_fail("candidate vendor not named in its evidence", candidate_not_in_evidence, "'Madeup Socialworks' is not named in")
must_fail("end-of-support window on grade C", end_of_support_on_grade_c, "end-of-support window needs evidence grade A or B")
must_fail("a decision window from an assumed term", assumed_term, "assumes a term")
must_fail("a decision window with no cited source", window_without_source, "needs the cited source")
must_fail("a versus-Sprinklr verdict with a made-up source", comparison_with_bad_source, "is not a capability id")
must_fail("an unknown capability in pitch_what", unknown_pitch_capability, "unknown Sprinklr capability")


# ------------------------------------------------------------------ names and timing words (spec B2)
def short_vendor_name_in_outreach(d):
    row = incumbent(d, vendor="VoxCore CX")
    first_email(d)["body"] += f" Many banks are moving off {row['vendor'].split()[0]}."


def named_vendor_in_prospect_view(d):
    row = incumbent(d, say_rule="may_name", status="confirmed")
    d["prospect_view"]["framing"] += f" Your cases run on {row['vendor']}."


def named_vendor_in_outreach(d):
    row = incumbent(d, say_rule="may_name", status="confirmed")
    first_email(d)["body"] += f" We work alongside {row['vendor']}."


def product_in_kpi(d):
    d["business_case"]["kpis"][0]["kpi"] = f"Cases closed in {incumbent(d, status='confirmed')['product']}"


def surname_in_outreach(d):
    first_email(d)["body"] += f" {d['contacts'][1]['name'].split()[-1]} suggested I write."


def surname_in_prospect_view(d):
    d["prospect_view"]["framing"] += f" {d['contacts'][0]['name'].split()[-1]} leads this."


def renewal_in_outreach(d):
    first_email(d)["body"] += " I hear your renewal is close."


def contract_end_in_subject(d):
    first_email(d)["subject"] = "Before your contract ends"


def end_of_support_in_prospect_view(d):
    d["prospect_view"]["cta"] = "Talk to us before end-of-support arrives."


def in_house_product_in_prospect_view(d):
    d["prospect_view"]["framing"] += " Navi is a clear strength."


def vendor_in_a_printed_source_title(d):
    ref = d["prospect_view"]["observations"][0]["evidence"][0]
    evidence(d, id=ref)["source_title"] = f"Case study: {incumbent(d, status='confirmed')['vendor']} at the bank"


def contact_in_a_printed_source_title(d):
    ref = d["prospect_view"]["strengths"][0]["evidence"][0]
    evidence(d, id=ref)["source_title"] = f"Interview with {d['contacts'][0]['name']}"


must_fail("first word of a vendor name in outreach", short_vendor_name_in_outreach, "names incumbent 'VoxCore'")
must_fail("a vendor in a source title the infographic prints", vendor_in_a_printed_source_title, "prospect_view source")
must_fail("a contact in a source title the infographic prints", contact_in_a_printed_source_title, "names a contact")
must_fail("a may_name vendor in the prospect view", named_vendor_in_prospect_view, "never appear in prospect content")
must_pass("a may_name vendor in outreach", named_vendor_in_outreach)
must_fail("a product name in a KPI row", product_in_kpi, "business_case.kpis: names incumbent")
must_fail("a contact surname in outreach", surname_in_outreach, "names a contact")
must_fail("a contact surname in the prospect view", surname_in_prospect_view, "names a contact")
must_fail("'renewal' in outreach", renewal_in_outreach, "says 'renewal'")
must_fail("'contract ends' in an email subject", contract_end_in_subject, "says 'contract end'")
must_fail("'end-of-support' in the prospect view", end_of_support_in_prospect_view, "says 'end of support'")
must_pass("the brand's own in-house assistant in the prospect view", in_house_product_in_prospect_view)


# ------------------------------------------------------------------ ICP, people, references, value model
def hard_stop_missing(d):
    d["icp"]["hard_stops"] = [h for h in d["icp"]["hard_stops"] if "B2B" not in h["stop"]]


def current_without_person_evidence(d):
    c = next(c for c in d["contacts"] if c["role_status"] == "current")
    c["evidence"] = [evidence(d, category="strategy")["id"]]


def board_row_out_of_range(d):
    d["gap_map"][0]["board_row"] = len(d["board_agenda"]) + 1


def theme_on_unknown_channel(d):
    d["voice_of_customer"]["themes"][0]["channel_id"] = "fax"


def text_override(d):
    d["business_case"]["overrides"] = {"cost_per_contact_usd": {"voice": "7.20"}}


def rate_above_half(d):
    d["business_case"]["overrides"] = {"levers": {"ai_resolution": {"low": 0.2, "base": 0.6, "high": 1.5}}}


def ten_times_unit_cost(d):
    d["business_case"]["overrides"] = {"cost_per_contact_usd": {"voice": 72}}


def sane_override(d):
    d["business_case"]["overrides"] = {"cost_per_contact_usd": {"voice": 6.5}, "repeat_share": 0.25}


def icp_line_with_no_points(d):
    lines = d["icp"]["scorecard"]
    lines[1]["max"] += lines[0]["max"]  # the maximum still adds to 100
    lines[0]["max"] = lines[0]["points"] = 0


must_fail("a hard stop left out", hard_stop_missing, "hard stop not listed")
must_fail("an ICP line with a maximum of 0", icp_line_with_no_points, "has a maximum of 0")
must_fail("role 'current' with no evidence about the person", current_without_person_evidence, "no fresh, confirmed evidence")
must_fail("a board_row that points past the board agenda", board_row_out_of_range, "board_row")
must_fail("a customer theme on an unknown channel", theme_on_unknown_channel, "unknown channel_id fax")
must_fail("a text value as a unit-cost override", text_override, "must be a number")
must_fail("a lever rate above 50%", rate_above_half, "between 0 and 0.5")
must_fail("a unit cost ten times the benchmark", ten_times_unit_cost, "3 times the benchmark")
must_pass("a sane, typed override", sane_override)


# ------------------------------------------------------------------ schema failures say why, in a few words
def schema_error(change):
    d = copy.deepcopy(SAMPLE)
    change(d)
    errors, _, _ = gates.validate(d)
    return errors


def nine_questions():
    errors = schema_error(lambda d: d["channels"][0]["questions"].pop())
    return len(errors) == 1 and "has 9 rows, needs at least 10" in errors[0] and "'answer'" not in errors[0] and len(errors[0]) < 260


def missing_criterion():
    errors = schema_error(lambda d: d["incumbents"][0]["vs_sprinklr"].pop(0))
    return any("no row for 'one_desk'" in e for e in errors) and all("'verdict'" not in e and len(e) < 260 for e in errors)


def wrong_question_id():
    errors = schema_error(lambda d: d["channels"][0]["questions"][1].update({"id": "made_up"}))
    return any("must be 'first_contact' here" in e for e in errors) and any("public_failures" in e for e in errors)


check("schema: too few questions prints the count, not the list", nine_questions)
check("schema: a missing versus-Sprinklr row names the criterion", missing_criterion)
check("schema: a wrong question id prints every allowed id", wrong_question_id)


# ------------------------------------------------------------------ older dossiers: warn, do not fail
def strip_new_sections(d):
    for key in ("board_agenda", "voice_of_customer", "upcoming_dates"):
        d.pop(key, None)
    d["journey"].pop("paths", None)
    for ch in d["channels"]:
        for key in ("questions", "ai_inventory", "top_complaints", "languages", "exclude_from_index"):
            ch.pop(key, None)
    for inc in d["incumbents"]:
        for key in ("evidence_grade", "decision_window", "vs_sprinklr", "review_signal", "play", "say_rule", "pitch_when",
                    "pitch_what", "ask_line", "since", "last_seen", "business_unit", "candidate_vendor"):
            inc.pop(key, None)
    for section in ("gap_map", "entry_points", "why_now"):
        for row in d[section]:
            row.pop("board_row", None)
    for t in d["mystery_shop"]:
        for key in ("channel_id", "who_can_run", "feeds"):
            t.pop(key, None)


for wanted in ("board_agenda: missing", "voice_of_customer: missing", "rows lack scorecard fields", "have no ten questions",
               "depth: early read"):
    must_pass(f"no new sections: passes and warns '{wanted}'", strip_new_sections, warn=wanted)


# ------------------------------------------------------------------ helpers the page builder imports
def indexes_shape():
    idx = gates.indexes(SAMPLE)
    rows = {c["id"]: c for c in idx["channels"]}
    excluded = [c for c in idx["channels"] if c["excluded"]]
    return (all(k in idx for k in ("channels", "experience", "ai", "covers"))
            and all(k in c for c in idx["channels"] for k in ("partial_experience", "partial_ai", "excluded", "experience_dims", "ai_dims", "weight"))
            and excluded and all(c["name"] not in idx["covers"] for c in excluded)
            and all((ch.get("volume") or {}).get("base") or rows[ch["id"]]["excluded"] for ch in SAMPLE["channels"])
            and all(rows[ch["id"]]["excluded"] for ch in SAMPLE["channels"] if ch.get("exclude_from_index"))
            and isinstance(idx["experience"], int) and isinstance(idx["ai"], int))


def partial_channel_left_out():
    d = copy.deepcopy(SAMPLE)
    ch = d["channels"][0]
    for dim in gates.AI_DIMS[1:]:
        ch["ai"][dim] = None
    idx = gates.indexes(d)
    row = idx["channels"][0]
    return row["partial_ai"] and not row["partial_experience"] and ch["name"] not in idx["covers_ai"] and ch["name"] in idx["covers"]


def depth_shape():
    dp = gates.depth(SAMPLE)
    return (dp["early_read"] is False and len(dp["channels"]) == len(SAMPLE["channels"])
            and all(set(r) >= {"id", "name", "answered", "with_evidence", "total"} and r["with_evidence"] <= r["answered"] <= r["total"] == 10
                    for r in dp["channels"]))


def early_read_when_thin():
    d = copy.deepcopy(SAMPLE)
    for ch in d["channels"]:
        for q in ch.get("questions", [])[4:]:
            q.update({"answer": None, "basis": "unknown", "evidence": [], "how_to_see": "Ask in discovery."})
    errors, warnings, stats = gates.validate(d)
    return gates.depth(d)["early_read"] and stats["early_read"] is True and any("early read" in w for w in warnings)


def how_checked_shape():
    used = gates.how_checked_counts(SAMPLE)
    every = gates.how_checked_counts(SAMPLE, used_only=False)
    return (set(used) == set(gates.HOW_CHECKED) and sum(every.values()) == len(SAMPLE["evidence"])
            and sum(used.values()) <= sum(every.values()) and sum(used.values()) == len(gates.used_evidence_ids(SAMPLE)))


def stats_shape():
    _, _, stats = gates.validate(copy.deepcopy(SAMPLE))
    return all(k in stats for k in ("depth", "early_read", "how_checked", "index_covers", "experience_index", "ai_index",
                                    "evidence_total", "evidence_prospect_safe", "value_low", "value_base", "value_high"))


def value_model_keys():
    res = value_model.compute(SAMPLE)
    base = res["scenarios"]["base"]
    return (res["currency_note"] == "US$ benchmark, not the account's currency" and res["override_problems"] == []
            and 0 < base["agents_remaining"] < base["agents_fte"] and all(v >= 0 for v in base["levers"].values())
            and all(k in res for k in ("scenarios", "unit_costs", "lever_labels", "lever_meta", "credibility_note", "defaults")))


def unit_cost_follows_the_country():
    def run(country, overrides=None):
        d = copy.deepcopy(SAMPLE)
        d["business_case"]["agent_cost_country"] = country
        if overrides:
            d["business_case"]["overrides"] = overrides
        return value_model.compute(d)
    table = value_model.load_defaults()
    us = table["us_reference_loaded_cost_per_agent_usd"]["value"]
    india, australia = run("IN"), run("AU")
    bench = india["unit_costs_benchmark"]["voice"]
    set_by_hand = run("IN", {"cost_per_contact_usd": {"voice": 1.5}})
    return (abs(india["unit_cost_factor"] - table["loaded_cost_per_agent_usd"]["IN"] / us) < 1e-9
            and abs(india["unit_costs"]["voice"] - bench * india["unit_cost_factor"]) < 1e-9
            and australia["unit_cost_factor"] == 1.0 and australia["unit_costs"]["voice"] == bench  # never above the benchmark
            and india["scenarios"]["base"]["total"] < 0.25 * australia["scenarios"]["base"]["total"]
            and abs(india["scenarios"]["base"]["pct_of_cost"] - 0.17) < 0.03  # scaled, the case stays in proportion
            and set_by_hand["unit_costs"]["voice"] == 1.5 and set_by_hand["unit_cost_overridden"] == ["voice"]
            and "scaled" in india["unit_cost_basis"] and india["unit_cost_caution"] is None)


def value_model_never_crashes():
    d = copy.deepcopy(SAMPLE)
    d["business_case"]["overrides"] = {"cost_per_contact_usd": {"voice": "dear"}, "levers": {"ai_resolution": {"base": 1.5}},
                                        "repeat_share": None, "made_up": 1}
    res = value_model.compute(d)
    clean = value_model.compute(SAMPLE)
    return len(res["override_problems"]) == 4 and res["scenarios"]["base"]["total"] == clean["scenarios"]["base"]["total"]


def second_source_rule():
    return (gates.is_second_source("https://www.example.com/a", "https://news.example.org/b")
            and not gates.is_second_source("https://www.example.com/a", "https://press.example.com/b")
            and not gates.is_second_source("https://shop.example.co.uk/a", "https://www.example.co.uk/b")
            and gates.is_second_source("https://one.co.uk/a", "https://two.co.uk/b")
            and not gates.is_second_source("https://www.example.com/a", ""))


def year_only_counts_as_january():
    from datetime import date
    return gates.months_old("2026", date(2026, 11, 22)) == 10 and gates.months_old("2026-11", date(2026, 11, 22)) == 0 \
        and gates.months_old("undated (seen 2026-11-20)", date(2026, 11, 22)) is None


check("indexes(): keys, excluded channels and covers", indexes_shape)
check("indexes(): a channel with under 3 of 5 scores is partial and left out", partial_channel_left_out)
check("depth(): one row per channel, not an early read", depth_shape)
check("depth(): thin answers on the largest channels give an early read", early_read_when_thin)
check("how_checked_counts(): counts the evidence the dossier cites", how_checked_shape)
check("validate(): stats carry depth, early_read, how_checked and covers", stats_shape)
check("value model: currency note, quality lever on remaining agents", value_model_keys)
check("value model: bad overrides are dropped, not used, and never crash", value_model_never_crashes)
check("value model: cost per contact is scaled by the country's agent cost", unit_cost_follows_the_country)
check("second source must sit on a different website", second_source_rule)
check("a year-only date counts as January", year_only_counts_as_january)


# ------------------------------------------------------------------ digest.py and merge_parts.py, end to end
# A small, fictional work folder. Every name and address in it is invented.
RUN = "2026-11-22"


def finding(fid, claim, **more):
    return {"id": fid, "claim": claim, "evidence_type": "third_party", "source_url": f"https://example.com/{fid.lower()}",
            "source_title": f"FICTIONAL source {fid}", "source_date": "2026-09-01", "confidence": "high", "via": "page", **more}


def write_work_folder(work):
    files = {
        "research/R3a-stack-voice.json": {"agent": "R3a-stack-voice", "run_date": RUN, "findings": [
            finding("R3a-01", "A vendor release says the bank runs Madeup Voice.", kind="usage", about="account"),
            finding("R3a-02", "A review site rates Madeup Voice 3.9 from 300 reviews.", kind="tool_review", about="tool"),
            finding("R3a-03", "The bank signed Madeup Voice in 2025.", kind="since"),
            finding("R3a-04", "The hotline is open all day.", via="search_summary"),
            finding("R3a-05", "Nobody looked at this one.", via="search_summary"),
            finding("R3a-06", "Marked corrected, with no new text."),
            finding("R3a-07", "A research finding that calls itself a live test.", evidence_type="first_hand", via="sdr_live_test"),
            finding("R3a-08", "Support for Madeup Voice 9 ends in 2028.", kind="end_of_support"),
        ]},
        "research/R2-buying-centres.json": {"agent": "R2-buying-centres", "run_date": RUN, "findings": [
            finding("R2-01", "Dana Whitlow leads customer service.", person="Dana Whitlow"),
            finding("R2-02", "Ilse Marchetti runs the contact centres.", person="Ilse Marchetti", source_date="2025-06-10"),
        ]},
        "validation/V2-factcheck-tech-ai.json": {"agent": "V2-factcheck-tech-ai", "run_date": RUN, "verdicts": [
            {"finding_ref": "R3a-01", "verdict": "confirmed", "how_checked": "page"},
            {"finding_ref": "R3a-02", "verdict": "confirmed", "how_checked": "page"},
            {"finding_ref": "R3a-03", "verdict": "confirmed", "how_checked": "page"},
            {"finding_ref": "R3a-04", "verdict": "confirmed", "how_checked": "summary"},
            {"finding_ref": "R3a-06", "verdict": "corrected", "how_checked": "page"},
            {"finding_ref": "R3a-07", "verdict": "confirmed", "how_checked": "page"},
            {"finding_ref": "R3a-08", "verdict": "confirmed", "how_checked": "page"},
            {"finding_ref": "V2-01", "verdict": "confirmed", "how_checked": "page"},
        ], "findings": [finding("V2-01", "A fact the validator found itself.")]},
        "validation/V3-people-check.json": {"agent": "V3-people-check", "run_date": RUN, "verdicts": [
            {"finding_ref": "R2-02", "verdict": "confirmed", "how_checked": "page", "evidence_date": "2026-11-20",
             "evidence_url": "https://example.org/people/ilse"},
        ], "people": [{"name": "Dana Whitlow", "verdict": "moved", "finding_refs": ["R2-01"]},
                      {"name": "Ilse Marchetti", "verdict": "current", "finding_refs": ["R2-02"]}],
            "remove_from_outreach": ["Dana Whitlow"]},
        "validation/V6-catchup.json": {"agent": "V6-catchup", "run_date": RUN, "verdicts": [
            {"finding_ref": "R3a-03", "verdict": "refuted", "how_checked": "summary", "note": "The release names another bank."},
            {"finding_ref": "R3a-04", "verdict": "confirmed", "how_checked": "two_sources",
             "second_source_url": "https://example.org/hotline-hours"},
        ]},
    }
    for name, doc in files.items():
        path = work / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(doc))


def run_engine(script, *args):
    return subprocess.run([sys.executable, str(ROOT / "engine" / script), *map(str, args)], capture_output=True, text=True)


def digest_end_to_end():
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        write_work_folder(work)
        r = run_engine("digest.py", work, "--run-date", RUN)
        if r.returncode != 0:
            raise RuntimeError(r.stdout + r.stderr)
        recs = {x["id"]: x for x in map(json.loads, (work / "digest" / "evidence.jsonl").read_text().splitlines())}
        stats = json.loads((work / "digest" / "stats.json").read_text())
        index = (work / "digest" / "index-R3a.md").read_text()
        wanted = {
            "a page-checked fact about the account is safe": recs["R3a-01"]["prospect_safe"] and recs["R3a-01"]["how_checked"] == "page",
            "a tool review is never safe and never pending": recs["R3a-02"].get("about") == "tool" and not recs["R3a-02"]["prospect_safe"]
            and not recs["R3a-02"].get("pending"),
            "an end-of-support notice is about the tool": recs["R3a-08"].get("about") == "tool" and not recs["R3a-08"]["prospect_safe"],
            "the catch-up checker's refute drops a finding an earlier validator confirmed": "R3a-03" not in recs
            and any(x["id"] == "R3a-03" for x in stats["refuted"]),
            "the stronger check wins: summary, then two sources": recs["R3a-04"]["how_checked"] == "two_sources"
            and recs["R3a-04"]["check_url"] == "https://example.org/hotline-hours" and recs["R3a-04"]["prospect_safe"],
            "no validator row means not_checked, and pending": recs["R3a-05"]["verdict"] == recs["R3a-05"]["how_checked"] == "not_checked"
            and recs["R3a-05"].get("pending") is True and recs["R3a-05"]["confidence"] == "medium",
            "corrected with no corrected claim is unverified": recs["R3a-06"]["verdict"] == "unverified" and not recs["R3a-06"]["prospect_safe"],
            "only LT ids may be live tests": recs["R3a-07"]["via"] == "" and recs["R3a-07"]["how_checked"] != "live_test"
            and recs["R3a-07"]["evidence_type"] != "first_hand",
            "a validator's verdict on its own finding is ignored": recs["V2-01"]["verdict"] == "not_checked" and stats["self_verdict_rows_ignored"] == 1,
            "a finding about a removed person leaves the digest": "R2-01" not in recs
            and "R2-01" in [x["id"] for x in stats["blocked"] + stats["refuted"]],
            "an old person finding re-checked on a page stays fresh": recs["R2-02"]["stale"] is False and recs["R2-02"]["check_date"] == "2026-11-20",
            "stats count by how_checked and by verdict": set(stats["how_checked"]) == set(gates.HOW_CHECKED)
            and "not_checked" in stats["verdicts"] and stats["run_date"] == RUN and stats["records"] == len(recs),
            "the index has a how-checked column and the three states": "| how checked |" in index and "| SAFE |" in index
            and "| PENDING |" in index and "| internal |" in index,
            "one block file per agent": (work / "digest" / "blocks" / "V6-catchup.json").is_file(),
        }
        missed = [k for k, ok in wanted.items() if not ok]
        if missed:
            raise RuntimeError("; ".join(missed))
        return True


def digest_fails_loudly():
    with tempfile.TemporaryDirectory() as tmp:
        empty = run_engine("digest.py", tmp, "--run-date", RUN)
        work = Path(tmp)
        write_work_folder(work)
        bad_date = run_engine("digest.py", work, "--run-date", "22 November")
        return empty.returncode != 0 and bad_date.returncode != 0


def merge_end_to_end():
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        write_work_folder(work)
        if run_engine("digest.py", work, "--run-date", RUN).returncode != 0:
            raise RuntimeError("digest failed")
        question = {"id": "time_to_answer", "answer": None, "basis": "unknown", "evidence": [], "how_to_see": "Live test: LT-1."}
        part = {"meta": {"run_date": RUN}, "summary": "a stray agent key",
                "upcoming_dates": [{"date": "2026-12-05", "event": "Results day", "use": "Ask"}],
                "channels": [{"id": "phone", "name": "Phone", "questions": [question]}],
                "incumbents": [{"layer": "Telephony", "vendor": "Madeup Voice", "evidence": ["R3a-01", "R3a-02"]}],
                "extra_evidence": [{"id": "S-01", "claim": "About 4M calls a year.", "evidence_type": "inferred", "method": "Disclosed total x share.",
                                    "confidence": "high", "prospect_safe": True}]}
        part["channels"][0]["volume"] = {"evidence": ["S-01"]}
        (work / "parts").mkdir()
        (work / "parts" / "a.json").write_text(json.dumps(part))
        # the SDR added a live-test note to the last dossier (skill step 5b)
        live = {"id": "LT-1", "claim": "A person answered in four minutes.", "evidence_type": "first_hand", "via": "sdr_live_test",
                "how_checked": "live_test", "verdict": "confirmed", "confidence": "medium", "source_url": "https://example.com/contact",
                "source_date": "2026-11-25", "category": "channel", "prospect_safe": True}
        fake = {"id": "LT-2", "claim": "Not a live test.", "via": "page", "how_checked": "page", "verdict": "confirmed"}
        old = {"evidence": [live, fake],
               "channels": [{"id": "phone", "questions": [{**question, "answer": "A person answered in four minutes.", "basis": "observed",
                                                           "evidence": ["LT-1"]}]}],
               "journey": {"stages": [{"break_points": [{"id": "BP-1", "evidence": ["LT-1"]}]}]}}
        (work / "dossier.json").write_text(json.dumps(old))
        r = run_engine("merge_parts.py", work)
        if r.returncode != 0:
            raise RuntimeError(r.stdout + r.stderr)
        d = json.loads((work / "dossier.json").read_text())
        ev = {e["id"]: e for e in d["evidence"]}
        q = d["channels"][0]["questions"][0]
        wanted = {
            "records come from the digest, cited ones only": set(ev) == {"R3a-01", "R3a-02", "S-01", "LT-1"},
            "the tool label travels with the record": ev["R3a-02"].get("about") == "tool" and "about" not in ev["R3a-01"],
            "an estimate of our own is never prospect-safe": ev["S-01"]["prospect_safe"] is False and ev["S-01"]["verdict"] == "not_checked"
            and ev["S-01"]["confidence"] == "low",
            "the SDR's live-test record survives a second merge": ev["LT-1"]["how_checked"] == "live_test" and ev["LT-1"]["prospect_safe"] is True,
            "its answer goes back on the channel question": q["answer"] == "A person answered in four minutes." and q["evidence"] == ["LT-1"]
            and q["basis"] == "observed",
            "other uses are listed to put back by hand": "journey.stages[0].break_points[0].evidence cited LT-1" in r.stdout,
            "stray keys are dropped": "summary" not in d and "extra_evidence" not in d,
            "code sets the re-verify date": d["meta"]["reverify_by"] == "2026-12-05",
        }
        missed = [k for k, ok in wanted.items() if not ok]
        if missed:
            raise RuntimeError("; ".join(missed) + " | " + r.stdout)
        # citing a finding the digest blocked or dropped must stop the merge
        part["incumbents"][0]["evidence"] = ["R2-01", "R3a-03"]
        (work / "parts" / "a.json").write_text(json.dumps(part))
        r = run_engine("merge_parts.py", work)
        return r.returncode != 0 and "UNKNOWN evidence ids" in r.stdout and "R2-01" in r.stdout and "R3a-03" in r.stdout


def checkpoint_round_trip():
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp) / "work"
        work.mkdir()
        write_work_folder(work)
        (work / "out").mkdir()
        (work / "out" / "outreach-kit.md").write_text("built pack, not saved")
        saved = run_engine("checkpoint.py", "save", work)
        bundle = json.loads((work / "checkpoint.json").read_text())
        before = (work / "research" / "R3a-stack-voice.json").read_text()
        for path in list(work.rglob("*.json")):
            if path.name != "checkpoint.json":
                path.unlink()
        # a checkpoint is data from a shared store: entries that point outside the folder must be ignored
        bundle["../escaped.json"] = "{}"
        bundle["research/run.sh"] = "echo no"
        (work / "checkpoint.json").write_text(json.dumps(bundle))
        restored = run_engine("checkpoint.py", "restore", work)
        return (saved.returncode == 0 and restored.returncode == 0 and "out/outreach-kit.md" not in bundle
                and (work / "research" / "R3a-stack-voice.json").read_text() == before
                and not (Path(tmp) / "escaped.json").exists() and not (work / "research" / "run.sh").exists()
                and "skipped 2" in restored.stdout)


def build_no_pdf(dossier):
    """Render the pages of a dossier in a scratch folder, without the PDF step. Returns (exit code, output, out folder files, report)."""
    import os
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "dossier.json"
        path.write_text(dossier if isinstance(dossier, str) else json.dumps(dossier))
        r = subprocess.run([sys.executable, str(ROOT / "engine" / "build.py"), str(path), "--no-pdf"], capture_output=True, text=True,
                           env={**os.environ, "NO_BRAND_ASSETS": "1"})
        out = Path(tmp) / "out"
        files = {p.name: p.read_text() for p in out.iterdir() if p.is_file()} if out.is_dir() else {}
        return r.returncode, r.stdout + r.stderr, files, json.loads(files.get("build_report.json", "{}"))


def build_renders_the_sample():
    code, text, files, report = build_no_pdf(SAMPLE)
    brief = files.get("sdr-brief.html", "")
    return (code == 0 and report["validation_passed"] is True and report["layout_passed"] is None
            and all(f'data-title="{name}"' in brief for name in ("Your play", "Board agenda map", "Incumbent scorecard", "Paper paths",
                                                                   "What customers say", "Channel cards 1"))
            and all(label in brief for label in ("Re-verify by", "End date unknown. Ask.", "Possibly Chorus Social"))
            and ">partial<" in brief  # under 3 of 5 scores: the word, never a number
            and "Early read" not in brief)


def build_renders_an_older_dossier():
    d = copy.deepcopy(SAMPLE)
    strip_new_sections(d)
    for key in ("reverify_by", "models", "connectors"):
        d["meta"].pop(key, None)
    code, text, files, report = build_no_pdf(d)
    brief = files.get("sdr-brief.html", "")
    return (code == 0 and report.get("validation_passed") is True and 'data-title="Incumbent scorecard"' in brief
            and 'data-title="Board agenda map"' not in brief and 'data-title="Channel cards 1"' not in brief)


def build_refuses_a_failing_dossier():
    d = copy.deepcopy(SAMPLE)
    stage_of_nine(d)
    code, text, files, report = build_no_pdf(d)
    broken_code, broken_text, broken_files, broken_report = build_no_pdf('{"meta": ')
    return (code == 1 and "Build refused" in text and set(files) == {"build_report.json"} and report["validation_passed"] is False
            and broken_code == 1 and "not valid JSON" in broken_text and broken_report.get("validation_passed") is False)


def warnings_fit_the_validation_page():
    import build
    many = [f"channel c{n}: no ai dimension scored" for n in range(12)]
    rows, more = build.warning_rows(many)
    long_rows, long_more = build.warning_rows(["x" * 900, "short one", "one too many"])
    return (len(rows) == 3 and more == 9 and len(long_rows) == 2 and long_more == 1 and len(long_rows[0]) <= 280
            and build.warning_rows([]) == ([], 0))


check("build: the sample renders with every new page and label", build_renders_the_sample)
check("build: an older dossier with no new sections still renders", build_renders_an_older_dossier)
check("build: a failing or unreadable dossier is refused, and the report says so", build_refuses_a_failing_dossier)
check("build: any number of validator warnings fits the validation page", warnings_fit_the_validation_page)
check("digest: verdicts, how_checked, tool findings, people blocks and stats", digest_end_to_end)
check("digest: exits non-zero on an empty folder or a bad run date", digest_fails_loudly)
check("merge: digest records only, live-test notes kept, blocked ids stop it", merge_end_to_end)
check("checkpoint: saves text files, restores them, never writes outside the folder", checkpoint_round_trip)

failed = results.count(False)
print(f"\n{len(results) - failed} of {len(results)} tests passed")
sys.exit(1 if failed else 0)
