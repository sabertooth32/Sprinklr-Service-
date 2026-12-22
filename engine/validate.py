#!/usr/bin/env python3
"""Code gates G5 (dossier) and G6 (content rules). See framework/05-validation-gates.md.

Usage: python3 engine/validate.py accounts/<slug>/dossier.json
Exit 0 = pass (warnings allowed). Exit 1 = errors. Writes validation_report.json next to the dossier.

Shared with the page builder:
  indexes(dossier)             volume-weighted Experience and AI indexes, and which channels they cover
  depth(dossier)               how many of the ten channel questions are answered, per channel
  how_checked_counts(dossier)  how the evidence the pack cites was checked
"""
import json
import re
import sys
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import urlparse

import jsonschema

sys.path.insert(0, str(Path(__file__).parent))
import value_model  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
FACTS = ROOT / "framework" / "data" / "sprinklr-service-facts.json"
SCHEMA = Path(__file__).parent / "schema" / "dossier.schema.json"

# Maximum age in months by evidence category (framework/02-evidence-standard.md)
MAX_AGE = {"person": 6, "trigger": 12, "channel": 12, "customer_voice": 12, "ai": 24,
           "technology": 24, "strategy": 24, "volume": 24, "other": 24}
FLAG_AGE = {"technology": 12, "ai": 12}  # still usable, but flagged when older than this
EXP_DIMS = ["access", "speed", "resolution", "continuity", "personal"]
AI_DIMS = ["self_service_ai", "agent_assist", "smart_routing", "insight_quality", "trust_control"]
MIN_DIMS = 3  # a channel index needs 3 of 5 scored dimensions, else it is partial
WARN_WORDS, MAX_WORDS = 20, 30  # sentence length: warn above 20, error above 30 in prospect-facing text

REVERIFY_DAYS = 30  # a pack is re-checked at most 30 days after the run
HOW_CHECKED = ("page", "two_sources", "summary", "live_test", "not_checked")
HOW_SAFE = ("page", "two_sources", "live_test")  # the only checks that can make a fact prospect-safe
QUESTION_IDS = ["get_in", "first_contact", "identity_step", "time_to_answer", "finishes_here", "sent_elsewhere",
                "reach_person", "context_carries", "afterwards", "public_failures"]
SCORECARD_FIELDS = ("evidence_grade", "vs_sprinklr", "play", "say_rule", "decision_window")
PLACEHOLDER_VENDORS = {"", "not public", "unknown", "none", "not disclosed", "undisclosed", "not known", "n/a", "na", "tbc",
                       "in-house", "in house", "inhouse"}
# First words that are too common to treat as a short form of a vendor or product name.
GENERIC_WORDS = {"service", "services", "contact", "customer", "cloud", "digital", "social", "smart", "live", "open", "global",
                 "public", "unified", "enterprise", "business", "agent", "voice", "chat", "messaging", "care", "help",
                 "support", "desk", "power", "next", "data", "team", "teams", "work", "connect", "engage", "experience",
                 "interaction", "quality", "workforce", "knowledge", "virtual", "conversational", "intelligent", "call",
                 "centre", "center", "group", "first", "total", "universal", "possibly", "the"}
# Words the prospect must never read. An estimated decision window is internal only.
TIMING_WORDS = [("contract end", r"\bcontract[- ]end(s|ed|ing)?\b"), ("renewal", r"\brenewals?\b"),
                ("end of support", r"\bend[- ]of[- ]support\b"), ("end of life", r"\bend[- ]of[- ]life\b"),
                ("expires", r"\bexpires\b")]
# The five hard stops of framework/01-icp.md, each with the words that identify it.
HARD_STOPS = [("Fewer than 100 service agents", r"\b100\b.*agent|agent.*\b100\b"),
              ("Pure B2B, low contact volume", r"\bb2b\b"),
              ("Signed a full-suite competitor in the last 12 months", r"competitor|full[- ]suite"),
              ("Sanctions, legal or reputational block", r"sanction|reputation"),
              ("Open Sprinklr Service opportunity already owned by an AE", r"opportunit")]
WORD_LIMITS_BOARD = (("board_problem", 12), ("service_link", 25), ("sprinklr_angle", 20))
SECOND_LEVEL = {"co", "com", "net", "org", "gov", "edu", "ac", "go", "or", "ne", "gob", "mil", "nic", "res", "ltd", "plc"}
DATE = re.compile(r"^(\d{4})(?:-(\d{2}))?(?:-(\d{2}))?$")
LIVE_TEST_ID = re.compile(r"^LT-\d+[a-z]?$")
ANALYST_SOURCE = re.compile(r"^analyst:\s*\S.*\b(19|20)\d{2}\b", re.IGNORECASE)  # "analyst: <name, date>"


# ---------------------------------------------------------------- dates and addresses
def parse_date(text):
    """Return (year, month, day, precision) for YYYY, YYYY-MM or YYYY-MM-DD, else None.

    A year-only date counts as January of that year. precision is 'year', 'month' or 'day'.
    """
    m = DATE.match(str(text or "").strip())
    if not m:
        return None
    y, mo, d = int(m.group(1)), m.group(2), m.group(3)
    precision = "day" if d else "month" if mo else "year"
    mo, d = int(mo or 1), int(d or 1)
    try:
        date(y, mo, d)
    except ValueError:
        return None
    return y, mo, d, precision


def months_old(source_date, run):
    """Age in whole months on the run date. None when the date cannot be read."""
    p = parse_date(source_date)
    if not p:
        return None
    return (run.year - p[0]) * 12 + (run.month - p[1])


def is_year_only(source_date):
    p = parse_date(source_date)
    return bool(p and p[3] == "year")


def after_run(source_date, run):
    """True when the date lies after the run date, compared at the precision the date has."""
    p = parse_date(source_date)
    if not p:
        return False
    y, mo, d, precision = p
    if precision == "year":
        return y > run.year
    if precision == "month":
        return (y, mo) > (run.year, run.month)
    return date(y, mo, d) > run


def reverify_by(run, upcoming):
    """When the pack must be checked again: run date + 30 days, or the first upcoming date after the run if that is sooner.

    A month-only date counts from its first day. Shared with engine/merge_parts.py, which writes meta.reverify_by.
    """
    best = run + timedelta(days=REVERIFY_DAYS)
    for row in upcoming or []:
        p = parse_date(row.get("date") if isinstance(row, dict) else None)
        if p and run < date(p[0], p[1], p[2]) < best:
            best = date(p[0], p[1], p[2])
    return best


def registrable_domain(url):
    """example.co.uk for https://news.example.co.uk/page. A plain rule of thumb, no public-suffix list."""
    try:
        host = (urlparse(str(url or "").strip()).hostname or "").lower().strip(".")
    except ValueError:
        return ""
    labels = [x for x in host.split(".") if x]
    if len(labels) < 2:
        return host
    if labels[0] == "www":
        labels = labels[1:]
    if len(labels) >= 3 and len(labels[-1]) == 2 and labels[-2] in SECOND_LEVEL:
        return ".".join(labels[-3:])
    return ".".join(labels[-2:])


def is_second_source(source_url, check_url):
    """A second source counts only when it sits on a different website."""
    a, b = registrable_domain(source_url), registrable_domain(check_url)
    return bool(b) and str(check_url).strip().lower().startswith("http") and a != b


# ---------------------------------------------------------------- walking the dossier
def sentences(text):
    text = re.sub(r"https?://\S+", "link", text or "")
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", text) if s.strip()]


def walk_strings(node, path=""):
    if isinstance(node, str):
        yield path, node
    elif isinstance(node, dict):
        for k, v in node.items():
            yield from walk_strings(v, f"{path}.{k}" if path else k)
    elif isinstance(node, list):
        for i, v in enumerate(node):
            yield from walk_strings(v, f"{path}[{i}]")


def walk_evidence_refs(node, path=""):
    if isinstance(node, dict):
        for k, v in node.items():
            p = f"{path}.{k}" if path else k
            if k == "evidence" and isinstance(v, list) and all(isinstance(x, str) for x in v):
                yield p, v
            else:
                yield from walk_evidence_refs(v, p)
    elif isinstance(node, list):
        for i, v in enumerate(node):
            yield from walk_evidence_refs(v, f"{path}[{i}]")


def used_evidence_ids(dossier):
    """Every evidence id the dossier cites, outside the evidence list itself."""
    used = set()
    for _, refs in walk_evidence_refs({k: v for k, v in dossier.items() if k != "evidence"}):
        used.update(refs)
    ids = {e.get("id") for e in dossier.get("evidence", []) if isinstance(e, dict)}
    for inc in dossier.get("incumbents", []):
        for row in inc.get("vs_sprinklr") or []:
            if row.get("source") in ids:
                used.add(row["source"])
    return used


# ---------------------------------------------------------------- indexes, depth, how checked
def channel_index(scores, dims):
    scores = scores or {}
    vals = [scores[d]["score"] for d in dims if scores.get(d) and scores[d].get("score") is not None]
    return (sum(vals) / len(vals) * 20, len(vals)) if vals else (None, 0)


def indexes(dossier):
    """Volume-weighted Experience and AI indexes. Shared with the builder so both show the same number.

    A channel is left out of the overall numbers when it has no volume or carries exclude_from_index.
    A channel index built from fewer than 3 of 5 dimensions is 'partial' and is left out of that overall number.
    'covers' names the channels the overall numbers rest on.
    """
    out = {"channels": [], "experience": None, "ai": None,
           "covers": [], "covers_ids": [], "covers_experience": [], "covers_ai": [], "not_covered": []}
    acc = {"experience": [0.0, 0.0], "ai": [0.0, 0.0]}
    for ch in dossier.get("channels", []):
        e, en = channel_index(ch.get("experience"), EXP_DIMS)
        a, an = channel_index(ch.get("ai"), AI_DIMS)
        base = (ch.get("volume") or {}).get("base") or 0
        flagged = bool(ch.get("exclude_from_index"))
        excluded = flagged or not base
        row = {"id": ch["id"], "name": ch.get("name", ch["id"]), "experience": e, "experience_dims": en, "ai": a, "ai_dims": an,
               "weight": 0 if excluded else base, "excluded": excluded,
               "excluded_reason": "marked exclude_from_index" if flagged else "no volume" if excluded else "",
               "partial_experience": en < MIN_DIMS, "partial_ai": an < MIN_DIMS}
        out["channels"].append(row)
        counted = False
        for key, val, partial in (("experience", e, row["partial_experience"]), ("ai", a, row["partial_ai"])):
            if not excluded and val is not None and not partial:
                acc[key][0] += val * base
                acc[key][1] += base
                out[f"covers_{key}"].append(row["name"])
                counted = True
        (out["covers"] if counted else out["not_covered"]).append(row["name"])
        if counted:
            out["covers_ids"].append(row["id"])
    total = sum(c["weight"] for c in out["channels"])
    for c in out["channels"]:
        c["weight_share"] = round(c["weight"] / total, 3) if total else 0
    for key in acc:
        out[key] = round(acc[key][0] / acc[key][1]) if acc[key][1] else None
    return out


def depth(dossier):
    """How deep the channel work goes: answered questions per channel, and whether this is an early read.

    Early read: the three largest channels by volume average under 5 answered questions of the ten.
    """
    rows, sized = [], []
    for ch in dossier.get("channels", []):
        qs = [q for q in (ch.get("questions") or []) if isinstance(q, dict)]
        done = [q for q in qs if str(q.get("answer") or "").strip()]
        row = {"id": ch["id"], "name": ch.get("name", ch["id"]), "answered": len(done),
               "with_evidence": sum(1 for q in done if q.get("evidence")), "total": len(QUESTION_IDS)}
        rows.append(row)
        base = (ch.get("volume") or {}).get("base") or 0
        if base and not ch.get("exclude_from_index"):
            sized.append((base, row))
    top = [r for _, r in sorted(sized, key=lambda x: -x[0])[:3]]
    avg = sum(r["answered"] for r in top) / len(top) if top else 0.0
    return {"channels": rows, "early_read": avg < 5, "top_channels": [r["id"] for r in top], "top_average": round(avg, 1)}


def how_checked_counts(dossier, used_only=True):
    """Count evidence by how it was checked. By default only the records the dossier cites."""
    used = used_evidence_ids(dossier) if used_only else None
    out = {k: 0 for k in HOW_CHECKED}
    for e in dossier.get("evidence", []):
        if used is not None and e.get("id") not in used:
            continue
        how = e.get("how_checked")
        out[how if how in out else "not_checked"] += 1
    return out


def exp_level(i):
    for top, n, name in ((39, 1, "Fragmented"), (54, 2, "Functional"), (69, 3, "Connected"), (84, 4, "Orchestrated"), (100, 5, "Predictive")):
        if i <= top:
            return n, name


def ai_level(i):
    for top, n, name in ((14, 0, "No AI"), (34, 1, "Rule-based"), (54, 2, "Assisted"), (69, 3, "Generative"), (84, 4, "Agentic"), (100, 5, "Autonomous and governed")):
        if i <= top:
            return n, name


# ---------------------------------------------------------------- names the prospect must not read
def _phrase_re(phrase):
    """Whole-word match. Short and all-capital names match case-sensitively, so they do not hit ordinary lower-case words."""
    strict = len(phrase) <= 4 or phrase.isupper()
    body = r"\s+".join(re.escape(w) for w in phrase.split())
    return re.compile(rf"(?<![A-Za-z0-9]){body}(?![A-Za-z0-9])", 0 if strict else re.IGNORECASE)


def _is_placeholder(name):
    return str(name or "").strip().lower() in PLACEHOLDER_VENDORS


def _is_in_house(inc):
    return inc.get("status") == "in-house" or str(inc.get("vendor", "")).strip().lower() in ("in-house", "in house", "inhouse")


def _clean_name(value):
    """'Possibly X.' -> 'X'. A placeholder such as 'Not public' gives ''."""
    name = re.sub(r"^\s*possibly\s+", "", str(value or ""), flags=re.IGNORECASE).strip(" .")
    return "" if _is_placeholder(name) else name


def incumbent_names(inc):
    """The vendor, product and candidate names a row carries. Placeholders and in-house rows give none."""
    if _is_in_house(inc):
        return []
    names = []
    for field in ("vendor", "product", "candidate_vendor"):
        name = _clean_name(inc.get(field))
        if name and name not in names:
            names.append(name)
    return names


def name_phrases(name, channel_words):
    """The full name plus its first word, when that word is distinctive (for example the brand of a product)."""
    out = [name]
    words = name.split()
    head = words[0].strip(",.") if len(words) > 1 else ""
    if len(head) >= 4 and head.lower() not in GENERIC_WORDS and head not in out:
        out.append(head)
    # A channel the customer uses by name (a messaging app, a social network) is public knowledge, not a vendor leak.
    return [p for p in out if p.lower() not in channel_words]


def _named_in(name, text):
    return bool(name) and bool(_phrase_re(name).search(text))


def _pending_hint(e, run):
    """Say when a record is one real check away from prospect-safe. The catch-up checker (V6) works on exactly these."""
    age = months_old(e.get("source_date"), run)
    pending = (e.get("how_checked") in ("summary", "not_checked") and e.get("verdict") in ("confirmed", "corrected", "not_checked")
               and e.get("evidence_type") != "inferred" and e.get("confidence") != "low" and not e.get("stale")
               and e.get("about") != "tool" and age is not None and not is_year_only(e.get("source_date"))
               and age <= MAX_AGE.get(e.get("category", "other"), 24))
    how = "only a search summary was seen" if e.get("how_checked") == "summary" else "no validator looked at it"
    return f". Pending: {how}. Open the page or find a second source, or drop it" if pending else ""


SCHEMA_HINTS = [  # plain words for the schema failures an editor meets most
    (r"decision_window/(from|to)$", "A decision window with basis 'unknown' has no dates. Print 'Unknown. Ask.'"),
    (r"decision_window/evidence$", "A dated decision window needs the cited source that states the term or the end-of-support date"),
    (r"(^|/)(stage|n)$", "A journey stage is a whole number from 1 to 7"),
    (r"vs_sprinklr/\d+$", "A versus-Sprinklr verdict needs a source. With no source the verdict is 'unknown'"),
    (r"questions(/\d+)?$", "Each channel lists all ten questions in order. No answer means answer null, basis 'unknown' and how_to_see"),
]


def schema_hint(where):
    return next((f". {hint}" for pattern, hint in SCHEMA_HINTS if re.search(pattern, where)), "")


def _short(value, limit=40):
    text = json.dumps(value, ensure_ascii=False) if not isinstance(value, str) else f"'{value}'"
    return text if len(text) <= limit else text[:limit - 1] + "…"


def _wanted_const(rule):
    """The id a 'contains' rule asks for, e.g. the criterion 'one_desk'."""
    if isinstance(rule, dict):
        if "const" in rule:
            return rule["const"]
        for v in rule.values():
            found = _wanted_const(v)
            if found is not None:
                return found
    return None


def schema_message(err):
    """The reason a schema rule failed, in a few words. Never a dump of the list that failed."""
    rule, want, got = err.validator, err.validator_value, err.instance
    if rule == "minItems":
        return f"has {len(got)} rows, needs at least {want}"
    if rule == "maxItems":
        return f"has {len(got)} rows, at most {want} allowed"
    if rule == "contains":
        const = _wanted_const(want)
        return f"no row for '{const}'" if const is not None else "a required row is missing"
    if rule == "enum":
        return f"{_short(got)} is not one of: {', '.join(str(x) for x in want)}"
    if rule == "const":
        return f"must be '{want}' here, found {_short(got)}"
    if rule == "type":
        kinds = want if isinstance(want, list) else [want]
        return f"{_short(got)} must be of type {' or '.join(kinds)}"
    msg = err.message
    return msg if len(msg) <= 200 else f"{msg[:50]} … {msg[-130:]}"


def validate(dossier):
    errors, warnings = [], []
    E, W = errors.append, warnings.append

    # --- G5.1 schema
    for err in sorted(jsonschema.Draft202012Validator(json.loads(SCHEMA.read_text())).iter_errors(dossier), key=lambda e: [str(x) for x in e.path]):
        where = "/".join(map(str, err.path))
        E(f"schema: {where or '(root)'}: {schema_message(err)}{schema_hint(where)}")
    if errors:
        return errors, warnings, {}

    try:
        run = date.fromisoformat(dossier["meta"]["run_date"])
    except ValueError:
        E(f"meta.run_date '{dossier['meta']['run_date']}' is not a real date")
        return errors, warnings, {}
    ev = {}
    for e in dossier["evidence"]:
        if e["id"] in ev:
            E(f"evidence: duplicate id {e['id']}")
        ev[e["id"]] = e

    # --- G5.2 every evidence record is traceable, fresh and honestly labelled
    no_how = [e["id"] for e in dossier["evidence"] if not e.get("how_checked")]
    if no_how:
        E(f"evidence: {len(no_how)} of {len(ev)} records have no how_checked. This is an old-format dossier. "
          f"Run engine/digest.py and engine/merge_parts.py again")
    aging = []
    for e in dossier["evidence"]:
        i, how, verdict, via = e["id"], e.get("how_checked"), e["verdict"], e.get("via", "")
        cat = e.get("category", "other")
        if e["evidence_type"] == "inferred":
            if not e.get("method"):
                E(f"evidence {i}: inferred facts must show their method")
        elif not re.match(r"^https?://", e.get("source_url", "")):
            E(f"evidence {i}: missing source_url")
        if e["evidence_type"] == "first_hand" and via not in ("page", "sdr_live_test"):
            E(f"evidence {i}: first_hand needs via 'page' or 'sdr_live_test', not '{via or 'none'}'. A search summary of the brand's page is 'disclosed'")
        age = months_old(e["source_date"], run)
        limit = MAX_AGE.get(cat, 24)
        if age is None and e["source_date"] != "undated":
            E(f"evidence {i}: source_date '{e['source_date']}' must be YYYY, YYYY-MM, YYYY-MM-DD or 'undated'")
        # The SDR runs live tests after the pack is built, so a live-test record may be newer than the run. Never newer than today.
        latest = max(run, date.today()) if how == "live_test" and via == "sdr_live_test" else run
        future = after_run(e["source_date"], latest)
        if future:
            E(f"evidence {i}: source_date {e['source_date']} is after the run date {run.isoformat()}")
        # A person's role may rest on an older source when a validator re-checked it this run, on a real page,
        # and recorded the date of what it saw (check_date). No fresh check_date, no exemption.
        seen_on = e.get("check_date")
        seen_age = months_old(seen_on, run)
        if seen_on and (seen_age is None or after_run(seen_on, run)):
            E(f"evidence {i}: check_date '{seen_on}' must be a date on or before the run date {run.isoformat()}")
            seen_age = None
        reverified = (cat == "person" and verdict in ("confirmed", "corrected") and how in ("page", "two_sources", "live_test")
                      and seen_age is not None and seen_age <= limit)
        too_old = age is not None and age > limit and not reverified
        if too_old and not e.get("stale"):
            E(f"evidence {i}: {age} months old, limit {limit} for '{cat}'. Mark stale: true")
        if age is not None and cat in FLAG_AGE and FLAG_AGE[cat] < age <= limit and not e.get("stale"):
            aging.append(i)
        if how:
            if (how == "not_checked") != (verdict == "not_checked"):
                E(f"evidence {i}: verdict '{verdict}' does not fit how_checked '{how}'. No validator row means both are 'not_checked'")
            if how == "live_test" and via != "sdr_live_test":
                E(f"evidence {i}: how_checked 'live_test' needs via 'sdr_live_test'")
            if (how == "live_test" or via == "sdr_live_test") and not LIVE_TEST_ID.match(i):
                E(f"evidence {i}: only the SDR's own live-test records (id LT-n) may say 'live_test' or 'sdr_live_test'")
            if how == "two_sources" and not is_second_source(e.get("source_url", ""), e.get("check_url", "")):
                E(f"evidence {i}: how_checked 'two_sources' needs a check_url on a different website from source_url")
            if how == "summary" and e["confidence"] == "high":
                E(f"evidence {i}: checked by search summary only, so confidence is capped at medium")
        if e.get("prospect_safe"):
            why = []
            if e.get("about") == "tool":
                why.append("it is about a tool, not the account")
            if verdict not in ("confirmed", "corrected"):
                why.append(f"verdict is {verdict}")
            if how and how not in HOW_SAFE:
                why.append(f"how_checked is {how}")
            if e["evidence_type"] == "inferred":
                why.append("inferred")
            if e["confidence"] == "low":
                why.append("low confidence")
            if e.get("stale") or too_old:
                why.append("stale")
            if e["source_date"] == "undated" or age is None:
                why.append("undated")
            elif is_year_only(e["source_date"]):
                why.append("dated by year only")
            if future:
                why.append("dated after the run")
            if why:
                E(f"evidence {i}: marked prospect_safe but {', '.join(why)}")
    if aging:
        W(f"evidence: {len(aging)} technology or AI records are over 12 months old ({', '.join(aging[:6])}{'…' if len(aging) > 6 else ''})")

    # --- G5.3 every reference resolves
    for path, refs in walk_evidence_refs({k: v for k, v in dossier.items() if k != "evidence"}):
        for r in refs:
            if r not in ev:
                E(f"{path}: unknown evidence id {r}")
    used = used_evidence_ids(dossier)
    orphan = sorted(set(ev) - used)
    if orphan:
        W(f"evidence: {len(orphan)} records are never referenced ({', '.join(orphan[:6])}{'…' if len(orphan) > 6 else ''})")

    facts = json.loads(FACTS.read_text()) if FACTS.exists() else None
    caps = {c["id"] for c in facts["capabilities"]} if facts else None
    proofs = {p["id"] for p in facts.get("proof_points", []) if isinstance(p, dict) and p.get("id")} if facts else set()
    if caps is not None:
        def check_caps(node, path=""):
            if isinstance(node, dict):
                for k, v in node.items():
                    if k in ("capability_ids", "pitch_what") and isinstance(v, list):
                        for c in v:
                            if c not in caps:
                                E(f"{path}.{k}: unknown Sprinklr capability '{c}'")
                    else:
                        check_caps(v, f"{path}.{k}" if path else k)
            elif isinstance(node, list):
                for n, v in enumerate(node):
                    check_caps(v, f"{path}[{n}]")
        check_caps(dossier)

    # --- G5.4 scores carry evidence
    ch_ids = set()
    lt_ids = {t["id"] for t in dossier["mystery_shop"]}
    no_questions, bare_answers, odd_basis, lost_tests, no_inventory = [], 0, 0, [], []
    for ch in dossier["channels"]:
        ch_ids.add(ch["id"])
        for block, dims in (("experience", EXP_DIMS), ("ai", AI_DIMS)):
            scored = 0
            for d in dims:
                s = ch[block].get(d)
                if not s or s.get("score") is None:
                    continue
                scored += 1
                if s["basis"] == "not_visible":
                    E(f"channel {ch['id']}.{block}.{d}: has a score but basis is not_visible. Use null")
                if not s.get("evidence"):
                    E(f"channel {ch['id']}.{block}.{d}: score {s['score']} has no evidence")
            if scored == 0:
                W(f"channel {ch['id']}: no {block} dimension scored")
        v = ch.get("volume")
        if v and not (v["low"] <= v["base"] <= v["high"]):
            E(f"channel {ch['id']}: volume must satisfy low <= base <= high")
        if v and v["basis"] == "estimate" and not v.get("method"):
            E(f"channel {ch['id']}: estimated volume needs a method")
        # depth: the ten questions and the AI inventory
        qs = ch.get("questions")
        if not qs:
            no_questions.append(ch["id"])
        for q in qs or []:
            answered = bool(str(q.get("answer") or "").strip())
            if answered and not q.get("evidence"):
                bare_answers += 1
            if answered == (q.get("basis") == "unknown"):
                odd_basis += 1
            m = re.search(r"\bLT-\d+\b", q.get("how_to_see") or "")
            if m and m.group(0) not in lt_ids:
                lost_tests.append(f"{ch['id']}.{q['id']} {m.group(0)}")
        # A self-service AI score above 2 means AI that understands intent (framework/03). It needs an inventory entry.
        self_ai = (ch["ai"].get("self_service_ai") or {}).get("score")
        if self_ai is not None and self_ai > 2 \
                and not any(a.get("kind") == "customer_facing" for a in ch.get("ai_inventory") or []):
            no_inventory.append(ch["id"])
    if no_questions:
        W(f"channels: {len(no_questions)} of {len(dossier['channels'])} have no ten questions ({', '.join(no_questions[:6])})")
    if bare_answers:
        W(f"channel questions: {bare_answers} answers have no evidence")
    if odd_basis:
        W(f"channel questions: {odd_basis} rows where answer and basis disagree. No answer means basis 'unknown'")
    if lost_tests:
        W(f"channel questions: {len(lost_tests)} point to a live test that is not in mystery_shop ({', '.join(lost_tests[:4])})")
    if not any("ai_inventory" in ch for ch in dossier["channels"]):
        W("ai_inventory: no channel lists its AI. Every customer-facing AI needs an entry")
    elif no_inventory:
        W(f"ai_inventory: {len(no_inventory)} channels score self-service AI above 2 but list no customer-facing AI ({', '.join(no_inventory[:6])})")

    for st in dossier["journey"]["stages"]:
        for bp in st["break_points"]:
            if bp["channel_id"] not in ch_ids:
                E(f"journey stage {st['n']} break point {bp['id']}: unknown channel_id {bp['channel_id']}")
            if not bp["evidence"]:
                E(f"journey break point {bp['id']}: no evidence")
            if bp["prospect_safe"] and not all(ev.get(r, {}).get("prospect_safe") for r in bp["evidence"]):
                E(f"journey break point {bp['id']}: prospect_safe but rests on evidence that is not")
    if [s["n"] for s in dossier["journey"]["stages"]] != list(range(1, 8)):
        E("journey: stages must be numbered 1 to 7 in order")
    for n, p in enumerate(dossier["journey"].get("paths") or [], 1):
        for step in p["steps"]:
            if step.get("channel_id") and step["channel_id"] not in ch_ids:
                E(f"journey path {n} step {step['n']}: unknown channel_id {step['channel_id']}")
    if "paths" not in dossier["journey"]:
        W("journey.paths: missing. The paper-paths page will not print")
    board_rows = len(dossier.get("board_agenda") or [])
    for g in dossier["gap_map"]:
        if g["channel_id"] not in ch_ids:
            E(f"gap_map '{g['gap'][:30]}': unknown channel_id {g['channel_id']}")
        if not g["capability_ids"]:
            E(f"gap_map '{g['gap'][:30]}': no Sprinklr capability mapped")
        if not 1 <= g["stage"] <= 7:
            E(f"gap_map '{g['gap'][:30]}': stage {g['stage']} must be 1 to 7")
    for section in ("gap_map", "entry_points", "why_now"):
        for n, row in enumerate(dossier[section], 1):
            if row.get("board_row") and row["board_row"] > board_rows:
                E(f"{section} row {n}: board_row {row['board_row']} but board_agenda has {board_rows} rows")
    for o in dossier["prospect_view"]["observations"]:
        if not 1 <= o["stage"] <= 7:
            E(f"prospect_view observation '{o['title'][:30]}': stage {o['stage']} must be 1 to 7")

    # --- G5.4b incumbent scorecard: grades, timing and naming
    unscored = []
    for inc in dossier["incumbents"]:
        label = f"incumbent '{inc['layer'][:32]}'"
        grade, in_house = inc.get("evidence_grade"), _is_in_house(inc)
        names = incumbent_names(inc)
        if any(k not in inc for k in SCORECARD_FIELDS):
            unscored.append(inc["layer"][:24])
        if names and not inc["evidence"]:
            E(f"{label}: names a tool but cites no evidence")
        elif not inc["evidence"]:
            W(f"{label}: no evidence")
        scored_row = any(k in inc for k in SCORECARD_FIELDS)  # an older dossier has no scorecard fields at all
        if inc["status"] == "confirmed" and grade != "A" and (grade or scored_row):
            E(f"{label}: status 'confirmed' needs evidence grade A, not {grade or 'none'}. Use 'likely' or 'possible'")
        if inc.get("say_rule") == "may_name" and grade not in ("A", "B"):
            E(f"{label}: say_rule 'may_name' needs evidence grade A or B, not {grade or 'none'}. Use 'ask_only'")
        cited = list(inc["evidence"]) + list((inc.get("since") or {}).get("evidence") or [])
        # A review or a vendor notice is about the TOOL. It never says who uses it, so it cannot prove use here.
        about_tool = [r for r in cited if ev.get(r, {}).get("about") == "tool"]
        cited = [r for r in cited if r not in about_tool]
        text = " ".join(f"{ev[r].get('claim', '')} {ev[r].get('quote', '')}" for r in cited if r in ev)
        if names and about_tool and not cited:
            E(f"{label}: '{names[0]}' rests only on evidence about the tool ({', '.join(about_tool[:3])}). "
              f"A review or a vendor notice never shows who uses the tool")
        if names:
            found = {n: _named_in(n, text) for n in names}
            cand = _clean_name(inc.get("candidate_vendor"))
            if not any(found.values()):
                if cited or not about_tool:
                    E(f"{label}: '{names[0]}' is not named in the claim or quote of any cited evidence")
            elif cand and not found[cand]:
                E(f"{label}: candidate '{cand}' is not named in any cited evidence")
            else:
                missing = [n for n in names if n != cand and not found[n]]
                if missing and inc.get("say_rule") == "may_name":
                    E(f"{label}: say_rule 'may_name' but '{missing[0]}' is not named word for word in the cited evidence")
                elif missing:
                    W(f"{label}: '{missing[0]}' is not named word for word in the cited evidence")
        if grade == "A" and not in_house and not any(
                r in ev and ev[r]["verdict"] in ("confirmed", "corrected") and not ev[r].get("stale") and parse_date(ev[r]["source_date"])
                for r in cited):
            W(f"{label}: grade A but no dated, confirmed source in its evidence")
        dw = inc.get("decision_window")
        if dw:
            basis, start, end = dw["basis"], dw.get("from"), dw.get("to")
            if basis == "unknown":
                if start or end:
                    E(f"{label}: decision window has dates but basis 'unknown'. No stated term means no dates. Print 'Unknown. Ask.'")
            else:
                if not (start and end):
                    E(f"{label}: decision window basis '{basis}' needs 'from' and 'to', or use basis 'unknown'")
                elif start > end:
                    E(f"{label}: decision window runs backwards ({start} to {end})")
                if not dw.get("evidence"):
                    E(f"{label}: decision window needs the cited source that states the term or the end-of-support date")
                if basis == "vendor_end_of_support" and grade not in ("A", "B"):
                    E(f"{label}: an end-of-support window needs evidence grade A or B for the product, not {grade or 'none'}")
                if re.search(r"\bassum", dw.get("arithmetic") or "", re.IGNORECASE):
                    E(f"{label}: decision window arithmetic assumes a term. Use a stated term or basis 'unknown'")
                elif not dw.get("arithmetic"):
                    W(f"{label}: decision window shows no arithmetic")
        for row in inc.get("vs_sprinklr") or []:
            src = str(row.get("source") or "").strip()
            if row["verdict"] != "unknown" and not src:
                E(f"{label}: versus Sprinklr '{row['criterion']}' has a verdict but no source. Use 'unknown'")
            elif src and not (src in ev or (caps is not None and src in caps) or src in proofs or ANALYST_SOURCE.match(src)):
                E(f"{label}: versus Sprinklr '{row['criterion']}' source '{src[:40]}' is not a capability id, an evidence id or 'analyst: name, date'")
        for field, limit in (("pitch_when", 14), ("ask_line", 22)):
            n = len(str(inc.get(field) or "").split())
            if n > limit:
                W(f"{label}: {field} is {n} words, limit {limit}")
    if unscored:
        W(f"incumbents: {len(unscored)} of {len(dossier['incumbents'])} rows lack scorecard fields ({', '.join(unscored[:4])})")

    # --- G5.4c board agenda and voice of customer (internal sections)
    if "board_agenda" not in dossier:
        W("board_agenda: missing. The board agenda page will not print")
    long_board = []
    for n, row in enumerate(dossier.get("board_agenda") or [], 1):
        if row["sdr_use"] == "say" and row.get("read") not in ("page", "uploaded"):
            W(f"board_agenda row {n}: sdr_use 'say' needs read 'page' or 'uploaded'. Treat it as 'ask'")
        for field, limit in WORD_LIMITS_BOARD:
            words = len(str(row.get(field) or "").split())
            if words > limit:
                long_board.append(f"row {n} {field} {words}/{limit}")
    if long_board:
        W(f"board_agenda: {len(long_board)} fields over their word limit ({', '.join(long_board[:4])})")
    voc = dossier.get("voice_of_customer")
    if not voc:
        W("voice_of_customer: missing. The 'what customers say' page will not print")
    else:
        long_para = quoted = 0
        for t in voc.get("themes") or []:
            if t.get("channel_id") and t["channel_id"] not in ch_ids:
                E(f"voice_of_customer theme '{t['theme'][:30]}': unknown channel_id {t['channel_id']}")
            long_para += len(str(t.get("paraphrase") or "").split()) > 25
            quoted += bool(re.search(r"[\"“”][^\"“”]{12,}[\"“”]", str(t.get("paraphrase") or "")))
        if long_para:
            W(f"voice_of_customer: {long_para} paraphrases are over 25 words")
        if quoted:
            W(f"voice_of_customer: {quoted} paraphrases look like verbatim quotes. Paraphrase them")

    # --- G5.5 ICP maths
    icp = dossier["icp"]
    total = sum(l["points"] for l in icp["scorecard"])
    if abs(total - icp["total"]) > 0.01:
        E(f"icp: scorecard adds to {total}, total says {icp['total']}")
    max_total = sum(l["max"] for l in icp["scorecard"])
    if abs(max_total - 100) > 0.01:
        E(f"icp: maximum points add to {max_total:g}, not 100. Use the nine lines of framework/01-icp.md")
    for l in icp["scorecard"]:
        if l["max"] <= 0:
            E(f"icp: '{l['line']}' has a maximum of {l['max']:g}. Every line of the scorecard carries points")
        if l["points"] > l["max"]:
            E(f"icp: '{l['line']}' scores {l['points']} above its maximum {l['max']}")
        if l["points"] < 0:
            E(f"icp: '{l['line']}' scores below zero")
    want = "A" if total >= 75 else "B" if total >= 55 else "C"
    if icp["tier"] != want:
        E(f"icp: {total} points is tier {want}, dossier says {icp['tier']}")
    for stop, pattern in HARD_STOPS:
        if not any(re.search(pattern, h["stop"].lower()) for h in icp["hard_stops"]):
            E(f"icp: hard stop not listed: '{stop}'. All five must be answered")
    if any(h["triggered"] for h in icp["hard_stops"]):
        E("icp: a hard stop is triggered. This account must not get a pack")
    if want == "C":
        E("icp: tier C. This account must not get a pack")

    if len(dossier["outreach"]["positioning"].split()) > 45:
        E(f"outreach.positioning is {len(dossier['outreach']['positioning'].split())} words. Keep it to 45: one idea the SDR can say aloud")
    for ch in dossier["channels"]:
        if len(ch["name"]) > 30:
            E(f"channel {ch['id']}: name \"{ch['name']}\" is {len(ch['name'])} characters. Keep channel names to 30. Put detail in strengths or headline_gap")
    for c in dossier["contacts"]:
        for field in ("best_channel",):
            if len(c[field].split()) > 14:
                W(f"contact {c['name']}: {field} is long. Keep it to 14 words")
    for f in dossier["snapshot"]["facts"]:
        if len(f["label"]) > 32:
            E(f"snapshot fact label \"{f['label']}\" is {len(f['label'])} characters. Keep labels to 32")
        if len(f["value"]) > 20:
            E(f"snapshot fact '{f['label']}': value \"{f['value']}\" is {len(f['value'])} characters. Keep headline values to 20, e.g. \"6.1M\" or \"SGD 22.9B\"")

    # --- G5.6 people
    names = []
    for c in dossier["contacts"]:
        names.append(c["name"])
        if not c["evidence"]:
            E(f"contact {c['name']}: no evidence for the role")
        elif c["role_status"] == "current" and not any(
                r in ev and ev[r].get("category") == "person" and ev[r]["verdict"] in ("confirmed", "corrected") and not ev[r].get("stale")
                for r in c["evidence"]):
            E(f"contact {c['name']}: role_status 'current' but no fresh, confirmed evidence about the person. Use 'likely_current'")
        if c["priority"] == 1 and c["role_status"] != "current":
            W(f"contact {c['name']}: priority 1 but role only 'likely_current'. Check LinkedIn before sending")
        if re.search(r"\b(mystery[- ]shopp\w*|we (tested|audited|tried|asked|called|messaged|chatted)|our (audit|test)s?)\b", c["opener"].lower()):
            E(f"contact {c['name']}: opener describes a test of their channels. Say what a customer sees, not what we did")
        for field, limit in (("hook", 24), ("opener", 30)):
            n = len(c[field].split())
            if n > limit:
                E(f"contact {c['name']}: {field} is {n} words, limit {limit}")
    if len([c for c in dossier["contacts"] if c["priority"] == 1]) < 3:
        W("contacts: fewer than 3 priority-1 contacts")

    # --- G5.7 business case computes, from typed and bounded inputs
    bc = dossier["business_case"]
    defaults = value_model.load_defaults()
    country = bc["agent_cost_country"]
    if country not in defaults["loaded_cost_per_agent_usd"]:
        W(f"business_case: no agent cost for country '{country}'. Using the default. Add it to engine/value_defaults.json")
    _, problems = value_model.clean_overrides(bc.get("overrides"), defaults)
    for p in problems:
        E(f"business_case.overrides: {p}")
    result = value_model.compute(dossier, defaults)
    sc = result["scenarios"]
    if sc["base"]["total"] <= 0:
        E("business_case: no volume on assisted channels, so no value can be computed")
    if not (sc["low"]["total"] <= sc["base"]["total"] <= sc["high"]["total"]):
        E("business_case: scenarios out of order")
    for s in value_model.SCENARIOS:
        bad = [k for k, v in sc[s]["levers"].items() if v < 0]
        if bad:
            E(f"business_case: negative lever in the {s} case ({', '.join(bad)})")
    if sc["base"]["pct_of_cost"] > 0.45:
        W(f"business_case: base value is {sc['base']['pct_of_cost']:.0%} of cost to serve. That will not be believed")
    if result.get("unit_cost_caution"):
        W(f"business_case: {result['unit_cost_caution']}")

    # --- G5.8 the re-verify date follows the code rule. An editor may bring it forward, never push it out.
    due = parse_date(dossier["meta"].get("reverify_by"))
    latest = reverify_by(run, dossier.get("upcoming_dates"))
    if not due or due[3] != "day":
        W("meta.reverify_by: missing or not YYYY-MM-DD. engine/merge_parts.py fills it. The cover prints no re-verify date")
    elif date(*due[:3]) <= run:
        E(f"meta.reverify_by {dossier['meta']['reverify_by']} is not after the run date {run.isoformat()}")
    elif date(*due[:3]) > latest:
        E(f"meta.reverify_by {dossier['meta']['reverify_by']} is too late. The rule gives {latest.isoformat()}: "
          f"the run date plus {REVERIFY_DAYS} days, or the first upcoming date if sooner")

    # --- G6 content rules: what the prospect may see
    pv = dossier["prospect_view"]
    for path, refs in walk_evidence_refs(pv, "prospect_view"):
        for r in refs:
            if r in ev and not ev[r].get("prospect_safe"):
                E(f"{path}: uses evidence {r}, which is not prospect_safe{_pending_hint(ev[r], run)}")
        if not refs:
            E(f"{path}: prospect-facing statement has no evidence")
    pv_text = " ".join(s for _, s in walk_strings(pv)).lower()
    # Everything a prospect can receive: the infographic (prospect_view and the KPI rows it prints) and every message.
    prospect_texts = list(walk_strings(pv, "prospect_view")) + list(walk_strings(bc["kpis"], "business_case.kpis"))
    # The infographic prints a source line for each record the prospect view cites: its title, or its claim when untitled.
    printed = set()
    for _, refs in walk_evidence_refs(pv, "prospect_view"):
        for r in refs:
            if r in ev and r not in printed:
                printed.add(r)
                prospect_texts.append((f"prospect_view source {r}", ev[r].get("source_title") or ev[r].get("claim") or ""))
    outreach_texts = [("outreach.positioning", dossier["outreach"]["positioning"])]
    for seq in dossier["outreach"]["sequences"]:
        for st in seq["steps"]:
            where = f"outreach '{seq['persona']}' day {st['day']} {st['channel']}"
            if st.get("subject"):
                outreach_texts.append((f"{where} subject", st["subject"]))
            outreach_texts.append((where, st["body"]))
    opener_texts = [(f"contact {c['name']} opener", c["opener"]) for c in dossier["contacts"]]

    channel_words = set()
    for ch in dossier["channels"]:
        channel_words.add(ch["name"].lower())
        channel_words.update(w.strip("'\",.()").lower() for w in ch["name"].split())
    vendor_phrases = {}  # phrase -> True when a row with say_rule 'may_name' carries it
    for inc in dossier["incumbents"]:
        for name in incumbent_names(inc):
            for phrase in name_phrases(name, channel_words):
                vendor_phrases[phrase] = vendor_phrases.get(phrase, False) or inc.get("say_rule") == "may_name"
    people_phrases = []
    for n in names:
        parts = n.split()
        people_phrases.append((n, re.compile(rf"(?<![A-Za-z0-9]){re.escape(n)}(?![A-Za-z0-9])", re.IGNORECASE)))
        if len(parts) > 1 and len(parts[-1]) >= 2:
            people_phrases.append((parts[-1], re.compile(rf"(?<![A-Za-z0-9]){re.escape(parts[-1])}(?![A-Za-z0-9])")))
    seen = set()

    def once(msg):
        if msg not in seen:
            seen.add(msg)
            E(msg)

    for path, text in prospect_texts + outreach_texts + opener_texts:
        is_prospect = path.startswith(("prospect_view", "business_case"))
        where = path if not is_prospect else path if path.startswith("prospect_view source") \
            else "prospect_view" if path.startswith("prospect_view") else "business_case.kpis"
        for phrase, may_name in vendor_phrases.items():
            if _phrase_re(phrase).search(text):
                if is_prospect:
                    once(f"{where}: names incumbent '{phrase}'. Vendor names never appear in prospect content")
                elif not may_name:
                    once(f"{where}: names incumbent '{phrase}'. Its say_rule is not 'may_name'")
        if not path.endswith("opener"):
            for label, rx in people_phrases:
                if rx.search(text):
                    once(f"{where}: names a contact ({label}). People never appear in prospect content or message text")
        for label, pattern in TIMING_WORDS:
            if re.search(pattern, text, re.IGNORECASE):
                once(f"{where}: says '{label}'. Contract timing is internal. Ask, never state")
    for bad in ("fail", "fails", "failed", "failure", "terrible", "worst", "broken", "poor", "bad"):
        if re.search(rf"\b{bad}\b", pv_text):
            W(f"prospect_view: contains '{bad}'. Phrase gaps as opportunities")
    crisp = [("prospect_view", pv, True), ("outreach", dossier["outreach"], True),
             ("contacts", dossier["contacts"], False), ("entry_points", dossier["entry_points"], False),
             ("journey", dossier["journey"], False), ("gap_map", dossier["gap_map"], False)]
    long_count = 0
    for label, node, strict in crisp:
        for path, text in walk_strings(node, label):
            for s in sentences(text):
                n = len(s.split())
                if n > MAX_WORDS and strict:
                    E(f"{path}: sentence of {n} words (limit {MAX_WORDS}): \"{s[:60]}…\"")
                elif n > WARN_WORDS:
                    long_count += 1
    if long_count:
        W(f"plain English: {long_count} sentences are longer than {WARN_WORDS} words")
    for seq in dossier["outreach"]["sequences"]:
        for st in seq["steps"]:
            words = len(st["body"].split())
            cap = {"email": 120, "linkedin": 60, "call": 90, "event": 90}[st["channel"]]
            if words > cap:
                E(f"outreach '{seq['persona']}' day {st['day']} {st['channel']}: {words} words, limit {cap}")
            if st["channel"] == "email" and not st.get("subject"):
                E(f"outreach '{seq['persona']}' day {st['day']}: email needs a subject")

    # --- live-test rules (framework/08-live-test-rules.md)
    for t in dossier["mystery_shop"]:
        q = t["opening_question"].lower()
        if "sprinklr" in " ".join(str(v) for v in t.values()).lower():
            E(f"mystery_shop {t['id']}: mentions Sprinklr. Live tests are run as an ordinary member of the public")
        for cid in [t.get("channel_id")] + [f.get("channel_id") for f in t.get("feeds") or []]:
            if cid and cid not in ch_ids:
                E(f"mystery_shop {t['id']}: unknown channel_id {cid}")
# "What should I do if I see a transaction I do not recognise?" is honest. "I have a fraudulent transaction" is not.
        stated = re.sub(r"\b(if|when|in case|suppose)\b[^?.!]*", "", q)  # drop hypothetical clauses, keep what is asserted
        if re.search(r"\bi (have|had|see|saw|lost|made|sent|paid|was charged|was debited|got charged|want to (make|file|lodge) a complaint|want to complain)\b", stated) or \
                re.search(r"\b(my|our) (card|account|transaction|payment|transfer|money|bill|order|booking|policy|claim|complaint|refund)\b", stated):
            E(f"mystery_shop {t['id']}: the question claims a personal case (\"{t['opening_question'][:60]}\"). Ask a general question instead")
    for seq in dossier["outreach"]["sequences"]:
        for st in seq["steps"]:
            if re.search(r"\b(mystery[- ]shopp\w*|we (tested|audited)|our audit)\b", st["body"].lower()):
                E(f"outreach '{seq['persona']}' day {st['day']}: do not say we tested, audited or mystery-shopped them")

    # --- gates recorded by the swarm: G1 to G4 must each be there and passed
    gates = dossier["meta"]["validation"]["gates"]
    for n in range(1, 5):
        rows = [g for g in gates if re.match(rf"^\s*G{n}\b", g["gate"], re.IGNORECASE)]
        if not rows:
            E(f"gate G{n} is missing. G1 to G4 must each be recorded as pass or pass_with_notes")
        for g in rows:
            if g["status"] == "fail":
                E(f"gate {g['gate']} failed: {g.get('note', '')}")
            elif g["status"] not in ("pass", "pass_with_notes"):
                E(f"gate {g['gate']} is '{g['status']}'. It must be pass or pass_with_notes")
    for g in gates:
        if g["status"] == "fail" and not re.match(r"^\s*G[1-4]\b", g["gate"], re.IGNORECASE):
            E(f"gate {g['gate']} failed: {g.get('note', '')}")

    idx = indexes(dossier)
    if idx["experience"] is None or idx["ai"] is None:
        W("indexes: no sized channel has 3 of 5 scores, so an overall number is missing")
    dp = depth(dossier)
    if dp["early_read"]:
        W(f"depth: early read. The largest channels average {dp['top_average']:g} of 10 questions answered")
    how_used = how_checked_counts(dossier)
    stats = {
        "evidence_total": len(ev),
        "evidence_used": len(used & set(ev)),
        "evidence_prospect_safe": sum(1 for e in ev.values() if e.get("prospect_safe")),
        "evidence_by_verdict": {v: sum(1 for e in ev.values() if e["verdict"] == v)
                                for v in ("confirmed", "corrected", "unverified", "stale", "not_checked")},
        "how_checked": how_used,
        "how_checked_all": how_checked_counts(dossier, used_only=False),
        "evidence_aging": len(aging),
        "experience_index": idx["experience"], "ai_index": idx["ai"],
        "index_covers": idx["covers"], "index_covers_experience": idx["covers_experience"],
        "index_covers_ai": idx["covers_ai"], "index_not_covered": idx["not_covered"],
        "depth": dp, "early_read": dp["early_read"],
        "value_low": result["scenarios"]["low"]["total"], "value_base": result["scenarios"]["base"]["total"],
        "value_high": result["scenarios"]["high"]["total"],
        "currency_note": result.get("currency_note", ""),
    }
    return errors, warnings, stats


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    path = Path(sys.argv[1])
    try:
        dossier = json.loads(path.read_text())
    except json.JSONDecodeError as e:
        print(f"FAIL  dossier is not valid JSON: {e}")
        sys.exit(1)
    errors, warnings, stats = validate(dossier)
    report = {"dossier": str(path), "passed": not errors, "errors": errors, "warnings": warnings, "stats": stats}
    (path.parent / "validation_report.json").write_text(json.dumps(report, indent=1))
    for w in warnings:
        print(f"warn  {w}")
    for e in errors:
        print(f"FAIL  {e}")
    print(f"\n{'PASS' if not errors else 'FAIL'}: {len(errors)} errors, {len(warnings)} warnings")
    if stats:
        print(f"evidence {stats['evidence_total']} ({stats['evidence_prospect_safe']} prospect-safe) · "
              f"Experience index {stats['experience_index']} · AI index {stats['ai_index']} · "
              f"value {value_model.money(stats['value_low'])}–{value_model.money(stats['value_base'])}")
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
