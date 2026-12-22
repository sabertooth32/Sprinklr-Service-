#!/usr/bin/env python3
"""Mutation tests for the code gates in engine/validate.py, and end-to-end checks of digest.py and merge_parts.py.
It also runs tests/test_digest.py and tests/test_pages.py, so this one command runs every test.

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


# ------------------------------------------------------------------ round 2: decision windows rest on a stated source
def stated_window(d):
    return next(i for i in d["incumbents"] if (i.get("decision_window") or {}).get("basis") == "stated_term")


def support_window(d):
    return next(i for i in d["incumbents"] if (i.get("decision_window") or {}).get("basis") == "vendor_end_of_support")


def window_arithmetic(text):
    return lambda d: stated_window(d)["decision_window"].__setitem__("arithmetic", text)


def window_cites(row_of, refs):
    return lambda d: row_of(d)["decision_window"].__setitem__("evidence", refs(d))


def usual_term_in_the_source(d):
    ref = stated_window(d)["decision_window"]["evidence"][0]
    evidence(d, id=ref)["claim"] += " Contracts of this kind usually run for three years."


def confirmed_row_with_no_scorecard_fields(d):
    row = incumbent(d, status="confirmed")
    for key in gates.SCORECARD_FIELDS:
        row.pop(key, None)


def retrieved_in_the_future(d):
    evidence(d, how_checked="page")["retrieved_on"] = "2099-01-01"


COMPANY_FACT = next(e["id"] for e in SAMPLE["evidence"] if e.get("category") == "strategy" and e.get("prospect_safe"))
must_fail("a window from a typical term", window_arithmetic("Signed 2025-03. Typical three-year term, so ends 2028-Q1."), "assumes a term ('Typical'")
must_fail("a window from a standard term", window_arithmetic("Signed 2025-03. Standard three-year term. Ends 2028-Q1."), "assumes a term")
must_fail("a window from what most contracts do", window_arithmetic("Signed 2025-03. Most contracts run three years."), "assumes a term")
must_fail("a window from an industry norm", window_arithmetic("Signed 2025-03. The industry norm is three years."), "assumes a term")
must_fail("a window whose source only says what is usual", usual_term_in_the_source, "assumes a term ('usually' in evidence")
must_fail("a window that cites a record about something else", window_cites(stated_window, lambda d: [COMPANY_FACT]), "which does not name")
must_fail("a window that cites a record that does not exist", window_cites(stated_window, lambda d: ["R9-99"]), "unknown evidence id R9-99")
must_fail("a stated-term window whose source states no term",
          window_cites(stated_window, lambda d: [r for r in stated_window(d)["evidence"] if r not in stated_window(d)["decision_window"]["evidence"]][:1]),
          "no cited source states a term")
must_fail("an end-of-support window whose source gives no such date", window_cites(support_window, lambda d: support_window(d)["since"]["evidence"]),
          "no cited source gives an end-of-support date")
must_fail("a confirmed row stripped of its scorecard fields, beside scored rows", confirmed_row_with_no_scorecard_fields,
          "needs evidence grade A, not none")
must_fail("a retrieved_on date in the future", retrieved_in_the_future, "retrieved_on 2099-01-01")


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


# ------------------------------------------------------------------ round 2: every form of a timing word
def say(text):
    """A change that adds one sentence to the first email."""
    return lambda d: first_email(d).__setitem__("body", first_email(d)["body"] + " " + text)


for word, label in (("renew", "renewal"), ("renews", "renewal"), ("renewing", "renewal"), ("up for renewal", "renewal"),
                    ("expiry", "expires"), ("expiring", "expires"), ("term ends", "term ends"), ("end of contract", "end of contract"),
                    ("contract is ending", "contract end"), ("contract\nend", "contract end"), ("contract\u00a0end", "contract end"),
                    ("end   of support", "end of support"), ("end\u2013of\u2013life", "end of life")):
    must_fail(f"timing word {word!r} in outreach", say(f"We hear the {word} date is close."), f"says '{label}'")
must_pass("'renewable' is not a timing word", say("Your renewable energy plan is public."))
must_pass("'a renewed focus' is not a timing word", say("Your plan shows a renewed focus on service."))
must_fail("'renewed' about a contract in outreach", say("We saw you renewed last spring."), "says 'renewal'")


# ------------------------------------------------------------------ round 2: in-house means the vendor field says so
def in_house_status_on_a_named_vendor(d):
    row = incumbent(d, vendor="VoxCore CX")
    row["status"] = "in-house"
    say(f"We know you run {row['vendor']} today.")(d)


def in_house_status_only(d):
    incumbent(d, vendor="VoxCore CX")["status"] = "in-house"


def in_house_vendor_in_capitals(d):
    incumbent(d, vendor="In-house")["vendor"] = "IN-HOUSE"
    in_house_product_in_prospect_view(d)


def in_house_status_without_the_vendor_word(d):
    row = incumbent(d, vendor="In-house")
    row["vendor"], row["product"] = "Not public", "Madeup Helper"


must_fail("status in-house on a named vendor, named in outreach", in_house_status_on_a_named_vendor, "names incumbent 'VoxCore CX'")
must_pass("status in-house on a named vendor warns", in_house_status_only, warn="status 'in-house' but the vendor is 'VoxCore CX'")
must_pass("vendor 'IN-HOUSE' in capitals is still in-house", in_house_vendor_in_capitals)
must_fail("status in-house with another vendor word: the product must be in the evidence", in_house_status_without_the_vendor_word,
          "'Madeup Helper' is not named in the claim or quote")


# ------------------------------------------------------------------ round 2: every word of a contact name
def family_name_first(d):
    old = d["contacts"][0]["name"]
    d["contacts"][0]["name"] = "Tan Wei Ming"
    for seq in d["outreach"]["sequences"]:
        seq["for_contacts"] = ["Tan Wei Ming" if x == old else x for x in seq["for_contacts"]]
    say("Mr Tan said this last month.")(d)


def greet(name):
    def change(d):
        st = first_email(d)
        assert st["body"].startswith("Hi {{first_name}},")
        st["body"] = st["body"].replace("Hi {{first_name}},", f"Hi {name},", 1)
    return change


def everyday_first_name(d):
    old = d["contacts"][0]["name"]
    new = "May " + old.split(" ", 1)[1]
    d["contacts"][0]["name"] = new
    for seq in d["outreach"]["sequences"]:
        seq["for_contacts"] = [new if x == old else x for x in seq["for_contacts"]]
    say("May I share the view?")(d)


FIRST, DOUBLE = SAMPLE["contacts"][0]["name"].split()  # the sample's first contact has a double surname
HALF_ONE, HALF_TWO = DOUBLE.split("-")
OTHER_FIRST = SAMPLE["contacts"][1]["name"].split()[0]
must_fail("a family name written first", family_name_first, "names a contact (Tan)")
must_fail("the first half of a double surname", say(f"Ms {HALF_ONE} said this last month."), f"names a contact ({HALF_ONE})")
must_fail("the second half of a double surname", say(f"Ms {HALF_TWO} said this last month."), f"names a contact ({HALF_TWO})")
must_fail("a first name in the body of a message", say(f"{FIRST} said this last month."), f"names a contact ({FIRST})")
must_pass("a first name in the greeting of a message to that person", greet(FIRST))
must_fail("another contact's first name in the greeting", greet(OTHER_FIRST), f"names a contact ({OTHER_FIRST})")
must_pass("a name that is also an everyday word warns", everyday_first_name, warn="may name a contact ('May'")


def surname_shared_with_the_account(d):
    brand = d["meta"]["account"].split()[0]  # a family firm: a director carries the firm's name
    old = d["contacts"][0]["name"]
    new = f"{old.split()[0]} {brand}"
    d["contacts"][0]["name"] = new
    for seq in d["outreach"]["sequences"]:
        seq["for_contacts"] = [new if x == old else x for x in seq["for_contacts"]]


must_pass("a surname that is also the account's name warns", surname_shared_with_the_account, warn="is also part of the account's name")


# ------------------------------------------------------------------ round 2: ratings, review counts, index scores, value numbers
RATING = SAMPLE["voice_of_customer"]["ratings"][0]  # the first public rating in the sample
INDEX = gates.indexes(SAMPLE)["experience"]
BASE_VALUE = value_model.compute(SAMPLE)["scenarios"]["base"]["total"]
LEVER = value_model.sig2(value_model.compute(SAMPLE)["scenarios"]["base"]["levers"]["quality_automation"])


def rating_in_prospect_view(d):
    d["prospect_view"]["strengths"][0]["text"] += f" The app is rated {RATING['rating']}."


def rating_in_subject(d):
    first_email(d)["subject"] = "Your app has 4.5 stars"


def rating_in_opener(d):
    d["contacts"][0]["opener"] = f"Your app holds {RATING['rating']} on the main store. May I share our view?"


must_fail("a rating and a review count in outreach", say(f"The app holds a {RATING['rating']} rating from {RATING['review_count']:,} ratings."),
          "quotes a rating or a review count")
must_fail("the bare rating number in outreach", say(f"Customers score the app {RATING['rating']} on the main store."), "quotes a rating")
must_fail("a review count written short", say(f"More than {RATING['review_count'] // 1000}K people have rated the app."), "quotes a review count")
must_fail("stars in an email subject", rating_in_subject, "quotes a star rating")
must_fail("'out of 5' in outreach", say("Customers give the app four out of 5."), "quotes a score out of 5")
must_fail("the index score in outreach", say(f"Your service sits at {INDEX} on our experience index."), "quotes an index score")
must_fail("the index score at the end of a sentence", say(f"On experience, Northstar scores {INDEX}."), "quotes an index score")
must_fail("the index score out of 100", say(f"We place the journey at {INDEX} out of 100."), "quotes an index score")
must_fail("a value number in outreach", say(f"We see {value_model.money(BASE_VALUE)} a year in the visible levers."), "quotes a value number")
must_fail("a value number with no currency sign", say(f"We see {value_model.sig2(BASE_VALUE) / 1e6:g} million a year in the visible levers."),
          "quotes a value number")
must_fail("a rating in the prospect view", rating_in_prospect_view, "prospect_view: quotes a rating")
must_fail("a rating in a contact opener", rating_in_opener, "quotes a rating")
must_pass("a rating said in words", say("The app is well rated."))
must_pass("a count of customers that equals a value lever", say(f"The pilot has {int(LEVER):,} customers."))
must_pass("the index number used as a plain count", say(f"We read {INDEX} public posts."))
must_pass("a year before the word review", say("Your 2026 review of complaint handling is public."))
must_pass("the rating number followed by a unit", say(f"You serve {RATING['rating']} million customers."))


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


# ------------------------------------------------------------------ round 2: hard stops one by one, agent count, named AI
def hard_stops_in_one_row(d):
    d["icp"]["hard_stops"] = [{"stop": "B2B, under 100 agents, competitor signed, sanctions, open opportunity: none apply",
                               "triggered": False, "note": "All clear."}]


def two_hard_stops_share_a_row(d):
    rows = d["icp"]["hard_stops"]
    rows[0]["stop"] = "Fewer than 100 service agents, or pure B2B"
    rows[1]["stop"] = "Not a hard stop at all"


def agents(times):
    def change(d):
        implied = value_model.compute(d)["scenarios"]
        d["business_case"]["agents_fte"].update({s: round(implied[s]["agents_implied"] * times) for s in value_model.SCENARIOS})
    return change


def no_agent_estimate(d):
    d["business_case"]["agents_fte"] = None


def named_ai_in_no_inventory(d):
    for ch in d["channels"]:
        for a in ch.get("ai_inventory") or []:
            if a["kind"] == "customer_facing":
                a["name"] = "Unnamed web assistant"


must_fail("all five hard stops answered in one row", hard_stops_in_one_row, "hard stop not listed in a row of its own")
must_fail("two hard stops share one row", two_hard_stops_share_a_row, "hard stop not listed in a row of its own: 'Pure B2B")
must_fail("agents_fte at 27 times what the volume implies", agents(27), "Above 10 times fails")
must_pass("agents_fte at 5 times what the volume implies warns", agents(5), warn="Above 3 times needs a reason")
must_pass("agents_fte at twice what the volume implies", agents(2))
must_pass("no agent estimate at all", no_agent_estimate)
must_pass("an AI named on the scorecard but in no inventory warns", named_ai_in_no_inventory, warn="sit in no channel's ai_inventory")


def no_agents_warning_on_honest_counts():
    d = copy.deepcopy(SAMPLE)
    agents(2)(d)
    return not any("agents_fte" in w for w in gates.validate(d)[1]) and not any("ai_inventory" in w for w in gates.validate(SAMPLE)[1])


check("no agent-count or AI-inventory warning on honest content", no_agents_warning_on_honest_counts)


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


def repeated_criterion():
    errors = schema_error(lambda d: d["incumbents"][0]["vs_sprinklr"][1].update({"criterion": "one_desk"}))
    return len(errors) == 1 and "List each of the seven criteria once" in errors[0] and len(errors[0]) < 260


def bad_quarter():
    errors = schema_error(lambda d: stated_window(d)["decision_window"].update({"from": "2027-09"}))
    return len(errors) == 1 and "Write a quarter, like 2027-Q3" in errors[0] and "has no dates" not in errors[0]


def six_path_steps():
    def change(d):
        steps = d["journey"]["paths"][0]["steps"]
        while len(steps) < 6:
            steps.append(dict(steps[0], n=len(steps) + 1))
    errors = schema_error(change)
    return len(errors) == 1 and "at most 5 allowed" in errors[0] and "at most five steps" in errors[0]


def thirteen_do_not_say_lines():
    errors = schema_error(lambda d: d["do_not_say"].extend(["One more line."] * (13 - len(d["do_not_say"]))))
    return len(errors) == 1 and "has 13 rows, at most 12 allowed" in errors[0]


check("schema: a repeated versus-Sprinklr criterion says list each once", repeated_criterion)
check("schema: a bad quarter on a dated window says write a quarter", bad_quarter)
check("schema: a paper path of six steps is refused", six_path_steps)
check("schema: thirteen do-not-say lines are refused", thirteen_do_not_say_lines)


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
            "a clean merge passes the integrity gate": gates.digest_differences(d, work) == [],
        }
        reworded = copy.deepcopy(d)
        next(e for e in reworded["evidence"] if e["id"] == "R3a-01")["claim"] = "The bank runs Madeup Voice in every market."
        wanted["a claim reworded after the merge is caught"] = any(
            "evidence R3a-01: claim differs from the digest" in x for x in gates.digest_differences(reworded, work))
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


def validator_command_line_never_shows_a_traceback():
    """A missing path, a folder, bad UTF-8 and bad JSON: one plain line each, exit 1."""
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        (folder / "not-utf8.json").write_bytes(b"\xff\xfe{}")
        (folder / "cut-short.json").write_text('{"meta": ')
        (folder / "a-list.json").write_text("[1]")
        runs = {name: run_engine("validate.py", target) for name, target in (
            ("missing", folder / "nowhere" / "dossier.json"), ("folder", folder), ("not UTF-8", folder / "not-utf8.json"),
            ("not JSON", folder / "cut-short.json"), ("not an object", folder / "a-list.json"))}
        wrong = [name for name, r in runs.items()
                 if r.returncode != 1 or "Traceback" in r.stdout + r.stderr or "FAIL" not in r.stdout + r.stderr
                 or (name != "not an object" and len((r.stdout + r.stderr).strip().splitlines()) != 1)]
        if wrong:
            raise RuntimeError("; ".join(f"{name}: exit {runs[name].returncode}: {(runs[name].stdout + runs[name].stderr)[-160:]}" for name in wrong))
        return ("no such file" in runs["missing"].stdout and "it is a folder" in runs["folder"].stdout
                and "not UTF-8" in runs["not UTF-8"].stdout and "not valid JSON" in runs["not JSON"].stdout)


def value_model_shows_the_implied_agents():
    res = value_model.compute(SAMPLE)
    base = res["scenarios"]["base"]
    return (res["contacts_per_agent_per_year"] == value_model.load_defaults()["contacts_per_agent_per_year"]["value"]
            and abs(base["agents_implied"] - base["assisted_contacts"] / res["contacts_per_agent_per_year"]) < 1e-9)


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
check("validate.py command line: one plain line for a path it cannot read", validator_command_line_never_shows_a_traceback)
check("value model: the agent count the volume implies is in the result", value_model_shows_the_implied_agents)

# ------------------------------------------------------------------ round two, second review: holes on both sides
def email_says(text):
    return lambda d: first_email(d).__setitem__("body", first_email(d)["body"] + " " + text)


for said in ("We hear the support ends date is close.", "We know your contract runs out in 2027.", "We hear your agreement ends in 2027.",
             "The platform goes out of support in 2027.", "We hear the licence ends soon.", "Let us talk before the end of your current contract.",
             "We hear your subscription lapses in May.", "Your support plan expires in May."):
    must_fail(f"timing words in a message: '{said}'", email_says(said), "Contract timing is internal")
for said in ("Card renewal takes two calls today.", "A customer with an expired card is sent to the phone.",
             "Customers renewing a policy wait on hold.", "Passport expiry reminders arrive by text.",
             "At the end of the term deposit, customers get a text.", "It is a 5 minute read.", "You invest in renewable energy.",
             "We saw a renewed focus on service.", "Phone support ends at 8pm on weekdays."):
    must_pass(f"a customer's own product or an everyday phrase is not contract timing: '{said}'", email_says(said))
check("the timing message says how to reword a line about a customer's card or policy",
      lambda: "replacement card" in gates.TIMING_HELP and "extend a policy" in gates.TIMING_HELP)


def rating_in_the_sample():
    return next(f"{gates._as_number(r['rating']):g}" for r in SAMPLE["voice_of_customer"]["ratings"]
                if gates._as_number(r.get("rating")) and gates._as_number(r["rating"]) != int(gates._as_number(r["rating"])))


RATING = rating_in_the_sample()
must_pass("a percentage equal to a rating is not a rating", email_says(f"Complaints rose {RATING}% last year."))
must_pass("a percentage with a space before the sign is not a rating", email_says(f"About {RATING} % of calls drop."))
must_fail("the rating itself still fails", email_says(f"Your app sits at {RATING} in the store."), "quotes a rating")


def contact_named(name, text, where="email"):
    def change(d):
        d["contacts"][-1]["name"] = name
        if where == "email":
            first_email(d)["body"] += "\n" + text  # on a line of its own, after the sign-off
        else:
            d["prospect_view"]["observations"][0]["text"] += " " + text
    return change


must_pass("a contact 'Hong Li' and the words 'Hong Kong'", contact_named("Hong Li", "We compared this with banks in Hong Kong."), warn="may name a contact")
must_pass("a contact 'An Do' and a sentence that opens 'Do you'", contact_named("An Do", "Do you see the same?"), warn="opens a sentence")
must_pass("a contact 'Tran Thi My' and 'My team'", contact_named("Tran Thi My", "My team read the public pages."), warn="opens a sentence")
must_pass("a contact 'Christian Lim' and 'Christian holidays'", contact_named("Christian Lim", "Waits rise over the Christian holidays."),
          warn="may name a contact")
must_pass("a contact 'Selanta Tan' and the market Selanta, which is in meta.region",
          contact_named("Selanta Tan", "Waits are longer in Selanta."), warn="also in the account's region")
must_fail("the surname of that contact still fails", contact_named("Hong Li", "Li told us the plan."), "names a contact (Li)")
must_fail("a first name that is no place, used as a person, still fails", contact_named("Zofia Li", "Zofia told us the plan."), "names a contact (Zofia)")
must_fail("a two-letter surname in the middle of a sentence still fails", contact_named("An Do", "We heard from Do about this."), "names a contact (Do)")


def opener_names_another_contact(d):
    other = d["contacts"][0]["name"].split()[0]
    d["contacts"][1]["opener"] = f"{other} told us you own chat."


def opener_uses_own_name(d):
    first = d["contacts"][1]["name"].split()[0]
    d["contacts"][1]["opener"] = f"{first}, we looked at the journey your customers see today."


must_fail("an opener that names another contact", opener_names_another_contact, "names another contact")
must_pass("an opener may use the name of the person it is said to", opener_uses_own_name)


def ask_line(row_filter, text):
    return lambda d: next(i for i in d["incumbents"] if row_filter(i)).__setitem__("ask_line", text)


def ask_only(i):
    return i.get("say_rule") == "ask_only" and gates.incumbent_names(i)


def objection_says(text):
    return lambda d: d["objections"][0].__setitem__("response", text)


ASK_ONLY_TOOL = gates.incumbent_names(next(i for i in SAMPLE["incumbents"] if ask_only(i)))[0]
MAY_NAME_ROW = next(i for i in SAMPLE["incumbents"] if i.get("say_rule") == "may_name" and not gates._is_in_house(i))
MAY_NAME_TOOL = gates.incumbent_names(MAY_NAME_ROW)[0]
must_fail("an ask_line that names the tool of an ask_only row", ask_line(ask_only, f"How is {ASK_ONLY_TOOL} working for you today?"),
          "this row's say_rule is 'ask_only'")
must_fail("an ask_line that says renewal", ask_line(ask_only, "What are your plans at renewal?"), "ask_line: says 'renewal'")
must_fail("an ask_line that names a contact", ask_line(ask_only, f"Does {SAMPLE['contacts'][0]['name']} own this tool?"), "ask_line: names a contact")
must_pass("an ask_line may name the tool of its own may_name row",
          ask_line(lambda i: i is not None and i.get("layer") == MAY_NAME_ROW["layer"], f"How many screens sit beside {MAY_NAME_TOOL} today?"))
must_fail("an objection response that names an ask_only tool", objection_says(f"Keep {ASK_ONLY_TOOL}. We sit beside it."), "objection 1 response: names incumbent")
must_fail("an objection response that states contract timing", objection_says("Then we talk when the contract ends in 2028."),
          "objection 1 response: says 'contract end'")
must_fail("an objection response that names a contact", objection_says(f"{SAMPLE['contacts'][0]['name']} said the same."), "objection 1 response: names a contact")


def window_source(row_of, basis, claim, grade=None):
    def change(d):
        row = row_of(d)
        d["evidence"].append({"id": "R3-90", "claim": claim, "quote": "", "evidence_type": "third_party", "source_url": "https://news.example.org/x",
                              "source_title": "FICTIONAL notice", "source_date": "2026-06", "confidence": "medium", "verdict": "confirmed",
                              "how_checked": "page", "via": "page", "category": "technology", "prospect_safe": False})
        row["decision_window"] = {"basis": basis, "from": "2027-Q1", "to": "2027-Q2", "confidence": "low",
                                  "arithmetic": "Signed 2024-06. Three-year term stated. Ends 2027-Q2.", "evidence": ["R3-90"]}
        if grade:
            row["evidence_grade"] = grade
    return change


def telephony(d):
    return incumbent(d, vendor="VoxCore CX")


def candidate_only_row(d):
    return next(i for i in d["incumbents"] if i.get("candidate_vendor") and i.get("evidence_grade") == "C")


CANDIDATE = gates._clean_name(candidate_only_row(SAMPLE)["candidate_vendor"])
for claim in ("Northstar has used VoxCore CX for six years.", "VoxCore CX cut waits in the last 12 months.",
              "Northstar moved to VoxCore CX from 2019 to 2021.", "Northstar signed VoxCore CX in 2024."):
    must_fail(f"a stated-term window whose source says only '{claim}'", window_source(telephony, "stated_term", claim), "no cited source states a term")
for claim in ("Northstar signed a five-year contract with VoxCore CX in June 2022.", "The VoxCore CX agreement runs until March 2028.",
              "Northstar extended its VoxCore CX agreement for a further three years.", "The contract with VoxCore CX was signed for 60 months."):
    must_pass(f"a stated-term window whose source says '{claim}'", window_source(telephony, "stated_term", claim))
for claim in ("The VoxCore CX support team won an award in 2025.", "VoxCore CX has a maintenance window on 3 May 2026."):
    must_fail(f"an end-of-support window whose source says only '{claim}'", window_source(telephony, "vendor_end_of_support", claim),
              "no cited source gives an end-of-support date")
for claim in ("VoxCore CX On-Premise reaches end of support in June 2027.", "VoxCore CX will retire the on-premise platform in 2027.",
              "Support for VoxCore CX On-Premise ends on 30 June 2027."):
    must_pass(f"an end-of-support window whose source says '{claim}'", window_source(telephony, "vendor_end_of_support", claim))
must_fail("a stated-term window on a grade C row with only a candidate name",
          window_source(candidate_only_row, "stated_term", f"{CANDIDATE} signed a five-year contract with a bank in 2022."),
          "a dated decision window needs evidence grade A or B, not C")
for words in ("Signed 2025-03. Customary three-year term, so ends 2028-Q1.", "Signed 2025-03. Probably a three-year deal, so ends 2028-Q1.",
              "Signed 2025-03. We estimate three years, so ends 2028-Q1.", "Signed 2025-03. Likely 3 years. Ends 2028-Q1.",
              "Signed 2025-03. Three to five years is common. Ends 2028-Q1.", "Signed 2025-03. Normal term three years.",
              "Signed 2025-03. Default term of 36 months.", "Guess."):
    must_fail(f"a window whose arithmetic says '{words}'", window_arithmetic(words), "assumes a term")
must_pass("'review likely from' in the arithmetic is not an assumed term",
          window_arithmetic("Extended 2025-03. Three-year term stated, to March 2028. Review likely from 2027-Q1."))


def since_in_the_future(d):
    incumbent(d, vendor="VoxCore CX")["since"]["date"] = "2031-06"


def last_seen_in_the_future(d):
    incumbent(d, vendor="VoxCore CX")["last_seen"] = "2040-01"


must_fail("a tool in use since a date after the run", since_in_the_future, "since.date 2031-06 is after the run date")
must_fail("a tool last seen after the run", last_seen_in_the_future, "last_seen 2040-01 is after the run date")


def grade_a_on_unchecked_evidence(d):
    row = incumbent(d, vendor=MAY_NAME_ROW["vendor"])
    assert row["evidence_grade"] == "A"
    for ref in set(row["evidence"]) | set((row.get("since") or {}).get("evidence") or []):
        e = evidence(d, id=ref)
        e["verdict"], e["how_checked"], e["prospect_safe"] = "unverified", "summary", False


def grade_a_possible_row_on_unchecked_evidence(d):
    grade_a_on_unchecked_evidence(d)
    row = incumbent(d, vendor=MAY_NAME_ROW["vendor"])
    row["status"], row["say_rule"] = "likely", "ask_only"
    if (row.get("decision_window") or {}).get("basis") != "unknown":
        row["decision_window"] = {"basis": "unknown", "from": None, "to": None, "confidence": "low", "arithmetic": "", "evidence": []}
    row["ask_line"] = "How many screens does an agent open to close one case?"


must_fail("grade A with no confirmed source, on a row that may be named", grade_a_on_unchecked_evidence,
          "grade A needs one dated, confirmed, fresh source. Use grade C, 'possible' and 'ask_only'")
check("grade A with no confirmed source, on an ask-only row, still warns", lambda: any(
    "grade A but no dated, confirmed source" in w for w in gates.validate(
        (lambda d: (grade_a_possible_row_on_unchecked_evidence(d), d)[1])(copy.deepcopy(SAMPLE)))[1]))


def volume_without_basis(d):
    ch = next(c for c in d["channels"] if isinstance(c.get("volume"), dict))
    ch["volume"].pop("basis")


def agents_without_basis(d):
    d["business_case"]["agents_fte"] = {"low": 900, "base": 1000, "high": 1100}


def schema_errors(change):
    d = copy.deepcopy(SAMPLE)
    change(d)
    return gates.validate(d)[0]


must_fail("a channel volume with no basis gets a short reason", volume_without_basis, "volume: 'basis' is a required property. Give low, base, high and basis, or null")
must_fail("an agent count with no basis gets a short reason", agents_without_basis, "agents_fte: 'basis' is a required property. Give low, base, high and basis, or null")
check("neither message dumps the value", lambda: all(len(e) < 160 and "{" not in e for e in schema_errors(volume_without_basis) + schema_errors(agents_without_basis)))
check("a volume of the wrong type says which type", lambda: any(
    "volume: 'lots' must be of type" in e for e in schema_errors(lambda d: d["channels"][0].__setitem__("volume", "lots"))))

for said in ("We see about 2 million dollars a year.", "We see $2 million a year.", "We see US$2 million a year.",
             "We see 2.2 million US dollars a year.", "The gaps cost about two million dollars a year.", "That is worth 2 million a year.",
             "The prize is SGD 3M."):
    must_fail(f"money in a message, whole or in words: '{said}'", email_says(said), "a money figure")
must_fail("money in an opener", lambda d: d["contacts"][0].__setitem__("opener", "We see $2 million a year in your service."), "a money figure")
for said in ("Your team answers over four million calls a year.", "You serve 6.1 million customers in three markets.",
             "We read 60 public replies from October.", "From 2027 you publish complaint handling times."):
    must_pass(f"a count is not money: '{said}'", email_says(said))


def two_observations_in_one_stage(d):
    obs = d["prospect_view"]["observations"]
    obs[1]["stage"] = obs[0]["stage"]


must_fail("two observations in one journey stage", two_observations_in_one_stage, "The page has room for one per stage")


def run_dated(when):
    def change(d):
        d["meta"]["run_date"] = when
        d["meta"].pop("reverify_by", None)
    return change


must_fail("a run dated far in the future", run_dated("2099-06-30"), "is after today")
must_fail("a run dated three days from now", run_dated((gates.date.today() + gates.timedelta(days=3)).isoformat()), "A run cannot be dated in the future")
check("a run dated today is not refused for its date", lambda: not any(
    "is after today" in e for e in schema_errors(run_dated(gates.date.today().isoformat()))))


# ------------------------------------------------------------------ round 3: evidence integrity, hard stops, first-hand words
DIGEST_KEYS = ("id", "claim", "quote", "source_title", "source_url", "source_date", "how_checked", "verdict", "prospect_safe",
               "evidence_type", "confidence")


def beside_a_digest(change=None, digest_change=None, raw=None):
    """Validate a copy of the sample that sits beside a digest of its own evidence. Returns the errors.

    The digest holds every record but the SDR's live-test notes, as the real one does. `change` edits the dossier
    after the digest is written. `digest_change` edits the digest rows. `raw` is appended to the digest file as it is.
    """
    d = copy.deepcopy(SAMPLE)
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        (folder / "digest").mkdir()
        rows = [{k: e[k] for k in DIGEST_KEYS if k in e} for e in d["evidence"] if not e["id"].startswith("LT-")]
        if digest_change:
            digest_change({r["id"]: r for r in rows})
        (folder / "digest" / "evidence.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\n" + (raw or ""))
        if change:
            change(d)
        errors, _, _ = gates.validate(d, folder)
    return errors


def digest_errors(change=None, **more):
    return [e for e in beside_a_digest(change, **more) if "digest" in e]


def edit_record(field, value, **want):
    def change(d):
        evidence(d, **want)[field] = value
    return change


def integrity_gate_cli():
    """engine/validate.py reads the digest beside the dossier it is given."""
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        d = copy.deepcopy(SAMPLE)
        (folder / "digest").mkdir()
        (folder / "digest" / "evidence.jsonl").write_text("\n".join(json.dumps({k: e[k] for k in DIGEST_KEYS if k in e}) for e in d["evidence"]) + "\n")
        (folder / "dossier.json").write_text(json.dumps(d))
        clean = run_engine("validate.py", folder / "dossier.json")
        d["evidence"][0]["quote"] = "A quote nobody read."
        (folder / "dossier.json").write_text(json.dumps(d))
        edited = run_engine("validate.py", folder / "dossier.json")
        return clean.returncode == 0 and edited.returncode != 0 and f"evidence {d['evidence'][0]['id']}: quote differs from the digest" in edited.stdout


check("integrity: the sample beside a digest of its own evidence passes", lambda: beside_a_digest() == [])
check("integrity: no digest folder, no finding", lambda: gates.digest_differences(SAMPLE, ROOT / "accounts" / "_sample") == []
      and gates.digest_differences(SAMPLE, None) == [])
for field, value in (("claim", "The bank said something else."), ("quote", "A quote nobody read."), ("source_title", "Another page"),
                     ("source_url", "https://example.com/another-page"), ("source_date", "2026-06-09"), ("how_checked", "two_sources"),
                     ("verdict", "corrected")):
    check(f"integrity: a changed {field} fails, and the message names the record and the field", lambda field=field, value=value: any(
        f"evidence {SAMPLE['evidence'][1]['id']}: {field} differs from the digest" in e
        for e in digest_errors(lambda d: d["evidence"][1].__setitem__(field, value))))
check("integrity: the message shows both values, and says who copies evidence", lambda: any(
    "Dossier says 'A quote nobody read.'" in e and "the digest says" in e and "engine/merge_parts.py" in e
    for e in digest_errors(lambda d: d["evidence"][1].__setitem__("quote", "A quote nobody read."))))
check("integrity: a record marked safer than the digest fails", lambda: any(
    "prospect_safe differs from the digest" in e and "never made safer" in e
    for e in digest_errors(edit_record("prospect_safe", True, prospect_safe=False))))


def raised(field, low, high):
    """Find a record the digest holds at `low`, and write `high` in the dossier. The digest keeps `low`."""
    def change(d):
        rec = next(e for e in d["evidence"] if not e["id"].startswith("LT-") and e.get("how_checked") != "live_test")
        rec[field] = high
    def digest_change(rows):
        rec = next(e for e in SAMPLE["evidence"] if not e["id"].startswith("LT-") and e.get("how_checked") != "live_test")
        rows[rec["id"]][field] = low
    return {"change": change, "digest_change": digest_change}


check("integrity: an evidence type made stronger after the fact-check fails", lambda: any(
    "evidence_type differs from the digest" in e for e in digest_errors(**raised("evidence_type", "third_party", "disclosed"))))
for low, high in (("low", "medium"), ("medium", "high"), ("low", "high")):
    check(f"integrity: confidence raised from {low} to {high} fails, and the message says why", lambda low=low, high=high: any(
        "confidence differs from the digest" in e and f"The dossier says {high}, the digest says {low}" in e and "never raised" in e
        for e in digest_errors(**raised("confidence", low, high))))
check("integrity: confidence lowered below the digest passes", lambda: digest_errors(**raised("confidence", "high", "medium")) == []
      and digest_errors(**raised("confidence", "high", "low")) == [])
check("integrity: a record held back from the prospect passes", lambda: digest_errors(edit_record("prospect_safe", False, prospect_safe=True)) == [])
check("integrity: an empty field in the digest and a missing one in the dossier are the same", lambda: digest_errors(
    lambda d: d["evidence"][2].pop("quote", None), digest_change=lambda rows: rows[SAMPLE["evidence"][2]["id"]].update(quote="")) == []
    and digest_errors(lambda d: d["evidence"][2].pop("quote", None), digest_change=lambda rows: rows[SAMPLE["evidence"][2]["id"]].update(quote=None)) == [])
check("integrity: a record the digest does not hold is exempt", lambda: digest_errors(edit_record("claim", "The SDR's own note, reworded.", how_checked="live_test")) == [])
check("integrity: a digest line that is not a record is reported, not skipped", lambda: any(
    "line" in e and "is not an evidence record" in e for e in digest_errors(raw="not json\n")))
check("integrity: engine/validate.py reads the digest beside the dossier", integrity_gate_cli)


def status_clear_on_an_unchecked_stop(d):
    d["icp"]["hard_stops"][3].update(status="clear", note="No sanctions search was run. Nobody has checked.")


def status_triggered_but_flag_off(d):
    d["icp"]["hard_stops"][0].update(status="triggered", triggered=False)


def status_clear_but_flag_on(d):
    d["icp"]["hard_stops"][0].update(status="clear", triggered=True)


def status_triggered(d):
    d["icp"]["hard_stops"][0].update(status="triggered", triggered=True)


def no_status_at_all(d):
    for h in d["icp"]["hard_stops"]:
        h.pop("status", None)


must_fail("hard stop marked clear whose note says nobody checked", status_clear_on_an_unchecked_stop, "Write status not_checked")
for note in ("We did not check this.", "No check run.", "Could not be checked from public sources.", "Not verified.",
             "Nobody could verify it.", "We have not yet checked the list."):
    must_fail(f"hard stop marked clear whose note says '{note}'",
              lambda d, note=note: d["icp"]["hard_stops"][3].update(status="clear", note=note), "Write status not_checked")
must_fail("the hard-stop message prints the words on one line",
          lambda d: d["icp"]["hard_stops"][3].update(status="clear", note="The list was not\nchecked."), "its note says 'not checked'")
for note in ("Checked the public list on the run date. Nothing found.", "Verified against the customer list. Not a customer."):
    must_pass(f"hard stop marked clear with an honest note: '{note}'",
              lambda d, note=note: d["icp"]["hard_stops"][3].update(status="clear", note=note, triggered=False))
must_fail("hard stop with status triggered and triggered false", status_triggered_but_flag_off, "The two must agree")
must_fail("hard stop with status clear and triggered true", status_clear_but_flag_on, "The two must agree")
must_fail("a triggered hard stop still stops the pack", status_triggered, "This account must not get a pack")
must_fail("a hard stop status outside the three words", lambda d: d["icp"]["hard_stops"][0].update(status="checked"), "status")
must_pass("hard stops with no status still pass, with a warning", no_status_at_all, warn="carry no status")
must_pass("a hard stop nobody checked is allowed, as not_checked", lambda d: d["icp"]["hard_stops"][3].update(
    status="not_checked", note="Not checked. No sanctions search was run."))
check("the sample marks the CRM stop not_checked, and every other stop clear", lambda: [h["status"] for h in SAMPLE["icp"]["hard_stops"]]
      == ["clear"] * 4 + ["not_checked"])


def no_live_test(d):
    """Take the SDR's live-test records out of a copy of the sample, with every citation of them."""
    gone = {e["id"] for e in d["evidence"] if e.get("how_checked") == "live_test"}
    d["evidence"] = [e for e in d["evidence"] if e["id"] not in gone]

    def strip(node):
        if isinstance(node, dict):
            for k, v in node.items():
                if k == "evidence" and isinstance(v, list):
                    node[k] = [i for i in v if i not in gone] or [next(e["id"] for e in d["evidence"] if e.get("prospect_safe"))]
                else:
                    strip(v)
        elif isinstance(node, list):
            for v in node:
                strip(v)
    strip({k: v for k, v in d.items() if k != "evidence"})


def says_without_a_test(text, where="email"):
    def change(d):
        no_live_test(d)
        for seq in d["outreach"]["sequences"]:
            for st in seq["steps"]:
                st["body"] = "Hi {{first_name}}, a short note on your service journey. Could we talk for 20 minutes? {{sdr_name}}"
        d["prospect_view"]["framing"] = "We read public sources on your service. This is a first view to test with you."
        d["outreach"]["positioning"] = "We read public sources on the bank's service, from the customer's side."
        for c in d["contacts"]:
            c["opener"] = "A short question about your service journey."
        if where == "email":
            first_email(d)["body"] = f"Hi {{{{first_name}}}}, {text} Could we talk for 20 minutes? {{{{sdr_name}}}}"
        elif where == "opener":
            d["contacts"][0]["opener"] = text
        elif where == "prospect_view":
            d["prospect_view"]["framing"] = text
    return change


check("the sample has a live test on record, and says 'the way a customer sees it'", lambda: any(
    e.get("how_checked") == "live_test" for e in SAMPLE["evidence"]) and "the way a customer sees it" in json.dumps(SAMPLE["outreach"]))
for said in ("We wrote two pages on your service, as a customer sees it.", "I can walk you through what we saw.",
             "We saw a long wait on the phone.", "We tested your web assistant last week.", "We tried your chat on a weekday.",
             "I have a short customer's-eye view of your journey.", "We looked at your service the way a customer sees it."):
    must_fail(f"first-hand words with no live test on record: '{said}'", says_without_a_test(said), "No live test is on record")
for said in ("This is what we have seen so far.", "We've seen where the handover stops.", "Here is what we have seen in public.",
             "A short view of your service through a customer's eyes.", "We observed a long wait on the phone.",
             "We had seen the same step twice."):
    must_fail(f"first-hand words with no live test on record: '{said}'", says_without_a_test(said), "No live test is on record")
must_fail("first-hand words that span a line break print on one line",
          says_without_a_test("Here is what we\nsaw last week."), "says 'we saw', which claims")
must_fail("first-hand words in an opener, with no live test", says_without_a_test("We saw where your customers wait.", "opener"), "No live test is on record")
must_fail("first-hand words on the prospect page, with no live test",
          says_without_a_test("We looked at your channels the way a customer sees them.", "prospect_view"), "No live test is on record")
must_fail("the message says what to write instead", says_without_a_test("I can walk you through what we saw."), "Say 'built from public sources' instead")
must_pass("the same words pass when a live test is on record", lambda d: first_email(d).__setitem__(
    "body", first_email(d)["body"] + "\n\nI can walk you through what we saw."))
check("with no live test, plain words about public sources raise no first-hand finding", lambda: not any(
    "No live test is on record" in e for e in schema_errors(says_without_a_test("We read public sources on your service, from the customer's side."))))


# ------------------------------------------------------------------ LinkedIn first: the opener and the Day 1 note are sent as one note
NOTE_OPENER = "You took over service in July. A short question."


def joined_note(d, body, name):
    """The note as the SDR sends it: the opener, a space, the text, with the names filled in."""
    return f"{NOTE_OPENER} {body}".replace("{{first_name}}", (name.split() or [""])[0]).replace("{{sdr_name}}", "x" * 20)


def linkedin_first(chars, day=1):
    """Sequence 1 gets a LinkedIn step on `day`. Its text makes the longest joined note of the sequence exactly `chars` long."""
    def change(d):
        seq = d["outreach"]["sequences"][0]
        for c in d["contacts"]:
            if c["name"] in seq["for_contacts"]:
                c["opener"] = NOTE_OPENER
        ask, pad = "Could we talk for 20 minutes? {{sdr_name}}", "We read public sources on your service journey. "
        short = len(joined_note(d, ask, "")) + 2
        body = pad * ((chars - short) // len(pad))
        left = chars - len(joined_note(d, body + ask, ""))
        body += ("A" + "a" * (left - 3) + ". " if left else "") + ask
        assert len(joined_note(d, body, "")) == chars, (chars, len(joined_note(d, body, "")))
        step = {"day": day, "channel": "linkedin", "body": body}
        if day == 1:
            seq["steps"][0] = step
        else:
            seq["steps"] = [st for st in seq["steps"] if st["channel"] != "linkedin"] + [step]
    return change


def note_findings(change):
    d = copy.deepcopy(SAMPLE)
    change(d)
    errors, warnings, _ = gates.validate(d)
    return [m for m in errors + warnings if "opener plus note" in m], errors


check("the sample starts every sequence with an email, so no note is measured", lambda: not gates.linkedin_first_notes(SAMPLE))
must_fail("LinkedIn first: an opener plus note of 301 characters fails", linkedin_first(301), "opener plus note is 301 characters")
must_fail("LinkedIn first: the failure names the sequence and the person", linkedin_first(340),
          "outreach 'Head of Customer Service' day 1 linkedin, to Aiko Tanaka-Reyes: opener plus note is 340 characters. "
          "A LinkedIn connection note allows 300")
must_fail("LinkedIn first: every person who starts in the sequence is measured", linkedin_first(340), "to Priyanka Halvorsen-Tan: opener plus note is 340")
must_pass("LinkedIn first: 300 characters passes with a warning", linkedin_first(300),
          warn="to Aiko Tanaka-Reyes: opener plus note is 300 characters. A free LinkedIn account allows 200")
must_pass("LinkedIn first: 201 characters warns", linkedin_first(201), warn="opener plus note is 201 characters. A free LinkedIn account allows 200")
check("LinkedIn first: 200 characters passes with no finding", lambda: note_findings(linkedin_first(200)) == ([], []))
check("LinkedIn first: a sequence that starts with an email is exempt, however long its LinkedIn note",
      lambda: note_findings(linkedin_first(340, day=3)) == ([], []))


def first_name_counts(d):
    linkedin_first(300)(d)
    step = d["outreach"]["sequences"][0]["steps"][0]
    step["body"] = step["body"].replace("Could we talk", "{{first_name}}, could we talk")


check("LinkedIn first: the person's real first name is counted, and 20 characters for the SDR's name", lambda: sorted(
    (n["name"], n["chars"]) for n in gates.linkedin_first_notes((lambda d: (first_name_counts(d), d)[1])(copy.deepcopy(SAMPLE))))
    == [("Aiko Tanaka-Reyes", 300 + len("Aiko, ")), ("Priyanka Halvorsen-Tan", 300 + len("Priyanka, "))])
check("LinkedIn first: a person is measured only in the first sequence that lists them", lambda: [
    n["persona"] for n in gates.linkedin_first_notes((lambda d: (linkedin_first(250)(d), d["outreach"]["sequences"][1]["for_contacts"].append(
        "Aiko Tanaka-Reyes"), d["outreach"]["sequences"][1]["steps"].__setitem__(0, {"day": 1, "channel": "linkedin", "body": "A short note."}), d)[-1])(
        copy.deepcopy(SAMPLE))) if n["name"] == "Aiko Tanaka-Reyes"] == ["Head of Customer Service"])


# tests/test_digest.py and tests/test_pages.py, when they are there, are part of this one command. Each run() returns (passed, total).
more_passed = more_total = 0
sys.path.insert(0, str(Path(__file__).parent))
for other in ("test_digest", "test_pages"):
    if (Path(__file__).parent / f"{other}.py").is_file():
        try:
            done, of = __import__(other).run()
            more_passed, more_total = more_passed + done, more_total + of
        except Exception as e:  # a crash there is one failed test here, never a silent pass
            report(f"tests/{other}.py runs", False, f"crashed: {type(e).__name__}: {e}")

failed = results.count(False) + (more_total - more_passed)
total = len(results) + more_total
print(f"\n{total - failed} of {total} tests passed")
sys.exit(1 if failed else 0)
