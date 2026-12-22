#!/usr/bin/env python3
"""Join research findings with validator verdicts. Code decides what code can decide.

Usage: python3 engine/digest.py accounts/<slug> [--run-date YYYY-MM-DD]

Reads   accounts/<slug>/research/*.json and validation/*.json
Writes  accounts/<slug>/digest/evidence.jsonl   one compact record per finding: verdict, how_checked and prospect_safe computed
        accounts/<slug>/digest/index-<PREFIX>.md one line per finding: the slim view synthesis agents read first
        accounts/<slug>/digest/blocks/*.json    each research and validation file without its bulky findings list
        accounts/<slug>/digest/stats.json       counts for the validation stamp

Finding ids are <PREFIX>-<number>: R4-07, R3a-12, C2-07, V6-03. PREFIX is the agent id before the first hyphen.
A finding whose prefix is not plain letters and digits is listed in index-other.md.
An LT-n id belongs to the SDR's own live tests. A finding in an agent file that uses one is skipped, by name.

How a validator row finds its finding
  - Every id field of the row is read: finding_ref, finding_ref_or_field, finding_refs, finding_id, finding_ids.
  - Case, the kind of dash, spaces round the dash and leading zeros do not matter: r1-18, R1–18 and R1-018 all mean R1-18.
  - A list of rows may also be one id, a list of ids, or an object keyed by id.
  - A row whose id matches no finding is never dropped in silence. It is printed, and listed in stats.unmatched_refs.

How a verdict is joined
  - A validator row is matched to a finding by finding_ref. A row written by the agent that wrote the finding is ignored.
  - Several rows for one finding: the strongest check wins (page or two sources beat a summary).
    Between equal checks the more cautious verdict wins. A disagreement is noted on the record.
  - A row marked corrected with no corrected_claim is read as unverified.
  - A corrected record prints the validator's claim, so it takes the validator's source too: evidence_url becomes
    source_url, evidence_date becomes source_date, and the first title goes. The first quote backed the first
    wording: it is dropped, or replaced by the row's evidence_quote. The first source, quote and claim stay in notes.
    A first_hand or disclosed record whose source moved to another website becomes third_party.
  - The catch-up checker (V6) runs last. It reads the record as the earlier validators left it.
    Its file is known by its agent id, however the file name is spelled: V6-catchup, v6-catchup, V6_catchup.
      - V6 refutes: the finding is dropped, whatever an earlier validator said.
      - The record was corrected and V6 confirms: V6 confirmed the corrected wording. The record stays corrected.
      - Whatever V6 says, the first wording of a corrected record never comes back.
  - One validator refuted the finding and a stronger check confirmed it: the record is disputed. It stays internal.
    Only a V6 row for it settles it. V6 lists a disputed record only when prospect text, a contact or outreach cites it.
  - No row at all: verdict not_checked, how_checked not_checked.

how_checked (framework/02-evidence-standard.md)
  page         a validator opened the page. A researcher's own page read (via: page) does not count
  two_sources  a validator gave a second source on a different website
  live_test    never set here. The SDR adds live-test records to dossier.json; engine/merge_parts.py carries them
  summary      a validator only saw a search summary again. Confidence is capped at medium
  not_checked  no validator looked at it

Category sets the freshness window. The id prefix decides it. A finding's own category, ai or customer_voice,
wins over a channel, technology, strategy or unknown prefix: an AI fact found by a channel agent (C1 to C4) ages as
an AI fact. It never wins over a people or why-now prefix (R2, R9, R8), and never makes a limit longer than 24 months.

A finding is prospect_safe only if ALL hold: the verdict is confirmed or corrected; how_checked is page, two_sources
or live_test; it is not inferred; confidence is not low; the date gives at least year and month and is not after the
run date; it is inside its freshness window; the red team did not block it or mark it internal-only; the ICP judge
did not mark it irrelevant; it does not name a person the people check removed; it is not disputed; it is about
the account, not about a tool (a tool review or a vendor end-of-support notice says nothing about who uses the tool).

Red-team severity is read like a verdict word: case and spaces do not matter, "blocker" is block.
A severity that is missing or not known counts as block.

People removed from outreach
  - Removed = named in remove_from_outreach, or a people row whose verdict is moved (left, departed and gone mean moved).
    A people verdict word that is not known is printed and read as unknown.
  - A title or a role written with the name is taken off first: "Ms Jane Lee (Head of Service)" is Jane Lee.
  - A finding V3 lists under a removed person, or filed under that person, leaves the digest. So does a people
    finding (R2, R9) that gives the full name.
  - Any other finding that names the person stays, but internal only: the full name (any spacing, a middle initial,
    "J. Lee", "Lee, Jane"), or a title with part of the name ("Ms Lee"), in any finding; the surname alone in a
    people finding that is filed under nobody else.
  - The surname is the last word of the name. A word the name shares with a person still in outreach is never
    matched on its own. A surname alone in a company or channel finding is not caught: it may be an ordinary word.
  - A removed person no finding names is printed: the name may be spelled another way in the research.

A value of the wrong type in an agent file (a list where a word belongs) never stops the digest. It prints one line
with the file, the finding id and the field, and says what was done with the value.
"""
import json
import re
import sys
from collections import Counter
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from validate import (FLAG_AGE, HOW_CHECKED, HOW_SAFE, MAX_AGE, after_run, is_second_source,  # noqa: E402
                      latest_run_date, months_old, parse_date)

CATEGORY = {"R1": "strategy", "R2": "person", "R9": "person",
            "R3": "technology", "R3a": "technology", "R3b": "technology", "R3c": "technology", "R3j": "technology",
            "R4": "channel", "R6": "channel", "C1": "channel", "C2": "channel", "C3": "channel", "C4": "channel",
            "R5": "customer_voice", "R7": "ai", "R8": "trigger", "LT": "channel"}
CATEGORIES = {"person", "trigger", "channel", "technology", "strategy", "customer_voice", "ai", "volume", "other"}
OWN_CATEGORY_WINS = {"ai", "customer_voice"}  # a finding may claim these, unless its prefix is a people or why-now agent
PREFIX_ALWAYS_WINS = {"person", "trigger"}   # R2, R9 and R8 keep their short freshness limits, whatever the finding says
ID = re.compile(r"(?<![A-Za-z0-9])((?:[RCV]\d+[a-z]?|LT)-\d+[a-z]?)(?![A-Za-z0-9])")
DASH = "-\u2010\u2011\u2012\u2013\u2014\u2015\u2212"  # hyphen, the dashes and the minus sign
# An id as a validator may write it: any case, any dash, spaces round the dash, leading zeros.
ID_LOOSE = re.compile(rf"(?<![A-Za-z0-9])((?:[RCV]\d+[a-z]?|LT)\s*[{DASH}]\s*\d+[a-z]?)(?![A-Za-z0-9])", re.IGNORECASE)
ID_FIELDS = ("finding_ref", "finding_ref_or_field", "finding_refs", "finding_id", "finding_ids")
ROW_KEYS = ID_FIELDS + ("verdict", "severity", "why", "fix", "how_checked", "note", "risk_type", "corrected_claim")
LIVE_TEST = re.compile(rf"\s*LT\s*[{DASH}]\s*\d+[a-z]?\s*", re.IGNORECASE)
TYPES = {"first_hand", "disclosed", "third_party", "inferred"}
SEVERITY = {"note": 1, "fix": 2, "block": 3}
SEVERITY_ALIAS = {"blocker": "block", "blockers": "block", "blocking": "block", "blocked": "block", "blocks": "block",
                  "fixes": "fix", "notes": "note"}
VERDICTS = ("confirmed", "corrected", "unverified", "stale", "refuted")
# V3's words for a person, should they reach a verdict row unchanged.
VERDICT_ALIAS = {"current": "confirmed", "likely_current": "confirmed", "moved": "refuted", "unknown": "unverified"}
# Other words a people check may use for someone who is no longer in the role.
MOVED_WORDS = {"left", "departed", "gone", "former", "ex", "resigned", "retired", "removed", "remove", "moved_on", "has_left",
               "has_moved", "no_longer_there", "no_longer_in_role", "no_longer_in_the_role", "not_current", "left_the_company"}
NAME_FIELDS = ("name", "person", "full_name", "contact")
CAUTION = {"refuted": 5, "corrected": 4, "stale": 3, "unverified": 2, "confirmed": 1}  # the more cautious verdict wins a tie
CONF_RANK = {"low": 0, "medium": 1, "high": 2}
LATE_CHECKERS = {"V6"}  # they run after the other validators, on the evidence the pack cites
TOOL_KINDS = {"tool_review", "end_of_support"}  # harvest findings about a tool, never about the account
TITLES = "Mr|Mrs|Ms|Miss|Mx|Dr|Prof|Professor|Sir|Dame|Madam|Mdm"
NO_CLAIM = "marked corrected, but no corrected claim was given. Treated as unverified"

bad_values = []  # one plain line per value of the wrong type in an agent file


def kind_of(value):
    if isinstance(value, bool):
        return "true or false"
    if isinstance(value, (int, float)):
        return "a number"
    return {list: "a list", dict: "an object", str: "text", type(None): "empty"}.get(type(value), type(value).__name__)


def bad(file, where, field, value, wanted, then):
    """Say, in one plain line, that an agent wrote the wrong kind of value. The digest carries on."""
    line = f"bad value in {file}.json: {where + ', ' if where else ''}{field} is {kind_of(value)}, not {wanted}. {then}"
    bad_values.append(line)
    print(line)


def word(row, field, file, where, then):
    """row[field] when it is text. None when it is missing. A wrong type is reported and read as missing."""
    value = row.get(field)
    if value is None or isinstance(value, str):
        return value
    bad(file, where, field, value, "text", then)
    return None


def load(path):
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, RecursionError) as e:  # unreadable, not UTF-8, not JSON, or nested too deep
        print(f"skip {path.name}: {e}")
        return None
    if not isinstance(doc, dict):
        print(f"skip {path.name}: not a JSON object")
        return None
    return doc


def save(path, text):
    path.write_text(text, encoding="utf-8", errors="replace")  # a broken character in agent text must not stop the run


def prefix(fid):
    return str(fid).split("-")[0]


def agent_of(stem):
    """The agent id a file name starts with: V6 for V6-catchup, v6-catchup, V6_catchup and V6catchup. R3a for r3a-stack."""
    m = re.match(r"([A-Za-z]+\d+)([A-Za-z](?![A-Za-z0-9]))?", str(stem).strip())
    if not m:
        return prefix(stem)
    return m.group(1).upper() + (m.group(2) or "").lower()


def is_late(stem, agent):
    """True for the catch-up checker's file, by its agent id or by its name."""
    return agent in LATE_CHECKERS or "catchup" in re.sub(r"[^a-z]", "", str(stem).lower())


def id_key(fid):
    """One spelling for an id: r1-18 for 'R1-18', 'r1-18', 'R1–18', 'R1 - 18' and 'R1-018'."""
    m = re.fullmatch(rf"\s*([A-Za-z]+\d*[A-Za-z]?)\s*[{DASH}]\s*0*(\d+)([A-Za-z]?)\s*", str(fid))
    return f"{m.group(1)}-{m.group(2)}{m.group(3)}".lower() if m else str(fid).strip().lower()


def rows_of(doc, key, file=None, id_rows=False):
    """The objects in doc[key]. Pass file to have a wrong shape reported.

    id_rows = each row points at a finding. Then the list may also be one id, a list of ids, or an object keyed by id.
    A row given as plain text becomes {"finding_ref": text, "_text": True}, so no mark is lost to its shape.
    """
    value = doc.get(key)
    if value is None:
        return []
    if id_rows and isinstance(value, str):
        value = [value]
    if id_rows and isinstance(value, dict):
        if any(k in value for k in ROW_KEYS):
            value = [value]  # one row, not in a list
        else:  # {"R1-18": {"severity": "block"}} or {"R1-18": "why"}
            value = [{**(v if isinstance(v, dict) else {"why": v} if isinstance(v, str) else {}), "finding_ref": k} for k, v in value.items()]
    if not isinstance(value, list):
        if file:
            bad(file, "", key, value, "a list", "Ignored")
        return []
    rows, odd = [], []
    for r in value:
        if isinstance(r, dict):
            rows.append(r)
        elif id_rows and isinstance(r, str):
            rows.append({"finding_ref": r, "_text": True})
        else:
            odd.append(r)
    if file and odd:
        bad(file, key, f"{len(odd)} of {len(value)} rows", odd[0], "an object", "Skipped")
    return rows


def ids_in(value):
    """(finding ids as written, ok). Reads a text, a list, or an object: its id fields, or its keys when it has none.

    ok is False when anything else was found, such as a number.
    """
    if value is None:
        return [], True
    if isinstance(value, str):
        return list(dict.fromkeys(ID_LOOSE.findall(value))), True
    if isinstance(value, dict):
        fields = [k for k in ID_FIELDS if value.get(k) is not None]
        value = [value[k] for k in fields] if fields else [k for k in value if isinstance(k, str)]
    if not isinstance(value, list):
        return [], False
    found, ok = [], True
    for x in value:
        if x is None:
            ok = False
            continue
        more, fine = ids_in(x)
        found += more
        ok = ok and fine
    return list(dict.fromkeys(found)), ok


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
    v = str(value or "").strip(" \t\n.,;:!").lower().replace(" ", "_").replace("-", "_") if not isinstance(value, (list, dict)) else "?"
    v = VERDICT_ALIAS.get(v, v)
    return (v, "") if v in VERDICTS else ("unverified", f"unknown verdict '{str(value)[:30]}' read as unverified")


def norm_severity(value):
    """A red-team severity, read the way verdict words are. Returns (block | fix | note, note on an odd word)."""
    s = value.strip().lower().replace(" ", "_").replace("-", "_") if isinstance(value, str) else None
    s = SEVERITY_ALIAS.get(s, s)
    if s in SEVERITY:
        return s, ""
    shown = "none given" if value is None or value == "" else f"'{str(value)[:30]}'"
    return "block", f"unknown severity {shown} read as block"


def norm_via(finding):
    """page | search_summary | connector:<name> | ''. An agent file never holds the SDR's own live tests, so never sdr_live_test."""
    via = str(finding.get("via") or "").strip().lower()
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


def judge(agent, row, source_url, late=False):
    """Read one validator row: its verdict, how strong the check was, and the corrected claim it carries."""
    said, oddity = norm_verdict(row.get("verdict"))
    how, second = row_check(row, source_url)
    fix = row.get("corrected_claim")
    fix = fix.strip() if isinstance(fix, str) else ""
    verdict, gap = said, ""
    if said == "corrected" and not fix:
        verdict, gap = "unverified", NO_CLAIM
    if verdict != "corrected":
        fix = ""
    # what the corrected wording rests on: the page this validator checked against, its date and, when given, its words
    words = row.get("evidence_quote")
    basis = {"url": http(row.get("evidence_url")), "date": row.get("evidence_date"),
             "quote": words.strip() if isinstance(words, str) else ""} if fix else None
    return {"agent": agent, "row": row, "said": said, "verdict": verdict, "how": how, "second": second, "fix": fix, "basis": basis,
            "oddity": oddity, "gap": gap, "strength": 2 if how in ("page", "two_sources") else 1, "late": late}


def strongest(rows):
    """The strongest check. Between equal checks, the more cautious verdict. Between equals, the first row given."""
    return max(rows, key=lambda j: (j["strength"], CAUTION[j["verdict"]])) if rows else None


def decide(cands, source_url):
    """Pick the row that decides a finding. cands is [(agent id, row, written by the catch-up checker)]. None when there is no row.

    The result's "fix" is the corrected claim to print, or "". It can be set while the verdict is not corrected:
    the catch-up checker could not verify a corrected record. The corrected wording stays. The first never returns.
    """
    judged = [judge(agent, row, source_url, late) for agent, row, late in cands]
    if not judged:
        return None
    late = [j for j in judged if j["late"]]
    first = strongest([j for j in judged if not j["late"]])  # where the earlier validators left it
    kept = first["fix"] if first and first["verdict"] == "corrected" else ""
    late_no = [j for j in late if j["verdict"] == "refuted"]
    if late_no:
        best = strongest(late_no)  # the last look found it wrong: drop it
    else:
        for j in late:
            if kept and j["verdict"] == "confirmed":  # the catch-up checker read the corrected wording and agreed
                j["verdict"], j["fix"], j["upheld"] = "corrected", kept, first["agent"]
        best = strongest(late[::-1] + ([first] if first else []))  # a later look wins a tie
    best = dict(best)
    agree = [j for j in judged if j["verdict"] == best["verdict"] and j["strength"] == best["strength"] and j["fix"] == best["fix"]]
    if any(j["how"] == "page" for j in agree):
        best["how"] = "page"
    best["second"] = next((j["second"] for j in agree if j["second"]), best["second"])
    best["fix"] = best["fix"] or (kept if best["verdict"] != "refuted" else "")
    # the row that wrote the wording we print, not a later row that only agreed with it
    best["basis"] = next((j["basis"] for j in judged if j["basis"] and j["fix"] == best["fix"]), None) if best["fix"] else None
    wordings = {j["fix"] for j in judged if j["fix"] and not j.get("upheld")}
    if len({j["verdict"] for j in judged}) > 1 or len(wordings) > 1:
        best["conflict"] = "; ".join(f"{j['agent']} {j['said']} ({j['how']})" for j in judged)
    settled = any(j["verdict"] in ("confirmed", "corrected") for j in late)
    best["disputed"] = (best["verdict"] in ("confirmed", "corrected") and not settled
                        and any(j["verdict"] == "refuted" for j in judged))
    return best


def clean_person(text):
    """'Ms Jane Lee (Head of Service)' -> 'Jane Lee'. A title or a role written with a name is taken off."""
    name = re.sub(r"[(\[{][^)\]}]*[)\]}]", " ", str(text or ""))  # (Head of Service)
    name = re.split(rf"\s[{DASH}:|]\s|\s*[;/]\s*", name, maxsplit=1)[0]  # Jane Lee - Head of Service
    head, _, tail = name.partition(",")
    words = tail.split()
    # "Lee, Jane" is a name written surname first. "Jane Lee, Head of Service" is a name, then a role.
    swap = len(head.split()) == 1 and 1 <= len(words) <= 2 and all(w[:1].isupper() for w in words)
    name = f"{tail} {head}" if swap else head
    name = re.sub(rf"^\s*(?:(?:{TITLES})\.?\s+)+", "", name, flags=re.IGNORECASE)
    return " ".join(name.split())


def names_of(items):
    """(names, entries that give no name) from a list of names or of objects with a name. One name as text is a list of one.

    An object may hold the name under name, person, full_name or contact. An object keyed by name is read by its keys.
    """
    if isinstance(items, str):
        items = [items]
    elif isinstance(items, dict):
        items = [items] if any(k in items for k in NAME_FIELDS) else list(items)
    elif not isinstance(items, list):
        items = []
    out, lost = [], 0
    for x in items:
        raw = next((x[k] for k in NAME_FIELDS if isinstance(x.get(k), str) and x[k].strip()), None) if isinstance(x, dict) else x
        name = clean_person(raw) if isinstance(raw, str) else ""
        if len(name) >= 3:
            out.append(name)
        else:
            lost += 1
    return out, lost


def name_parts(name):
    return re.findall(r"[^\W\d_][\w'’-]*", name)


def same_person(a, b):
    """Jane Lee and JANE LEE. Also J. Lee and Jane Lee: the same surname, and one first name starts the other."""
    x, y = [p.lower() for p in name_parts(a)], [p.lower() for p in name_parts(b)]
    if not x or not y:
        return False
    if x == y:
        return True
    return len(x) > 1 and len(y) > 1 and x[-1] == y[-1] and (x[0].startswith(y[0]) or y[0].startswith(x[0]))


def people_in(docs):
    """Names in the people lists of the research files (R2 buying centres, R9 people)."""
    out = []
    for doc in docs:
        centres = doc.get("buying_centres") if isinstance(doc.get("buying_centres"), list) else []
        for group in [doc.get("people")] + [c.get("people") for c in centres if isinstance(c, dict)]:
            out.extend(names_of(group)[0])
    return out


def name_rules(removed, others):
    """How to spot each removed person in a finding: (name, full name, title or initial + part of the name, surname alone).

    The full name matches with any spacing, with a middle initial, and surname first ("Lee, Jane").
    A part of the name that a person still in outreach shares is never matched on its own.
    """
    shared = {p.lower() for n in others for p in name_parts(n)}
    gap = r"\s+(?:[^\W\d_]\.?\s+){0,2}"  # spaces, a no-break space or a line break, and up to two middle initials
    rules = []
    for name in dict.fromkeys(removed):
        parts = name_parts(name)
        forms = [gap.join(re.escape(p) for p in parts) if parts else re.escape(name)]
        if len(parts) > 1:
            forms.append(rf"{re.escape(parts[-1])}\s*,\s*{re.escape(parts[0])}")
        full = re.compile(rf"(?<!\w)(?:{'|'.join(forms)})(?!\w)", re.IGNORECASE)
        # "Ms Lee" names her. "Dr Jane Other" does not: a first word followed by another name is someone else.
        own = [re.escape(p) + ("" if n == len(parts) - 1 else r"(?!\s+[A-Z])")
               for n, p in enumerate(parts) if len(p) >= 2 and p.lower() not in shared]
        last = parts[-1] if len(parts) > 1 and len(parts[-1]) >= 3 and parts[-1].lower() not in shared else None
        short = [rf"(?i:{TITLES})\.?\s+(?:{'|'.join(own)})"] if own else []
        if last:
            short.append(rf"{re.escape(parts[0][0].upper())}(?:\.\s*|\s+){re.escape(last)}")  # J. Lee
        titled = re.compile(rf"(?<!\w)(?:{'|'.join(short)})(?!\w)") if short else None
        surname = re.compile(rf"(?<!\w){re.escape(last)}(?!\w)") if last else None
        rules.append((name, full, titled, surname))
    return rules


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
    """The run date: the command line first, then the date most research files carry, then today. Never a date to come."""
    if run_arg is not None:
        try:
            run, source = date.fromisoformat(run_arg), "argument"
        except ValueError:
            sys.exit(f"--run-date must be YYYY-MM-DD, got '{run_arg}'")
    else:
        seen = Counter()
        for doc in docs:
            try:
                seen[date.fromisoformat(str(doc.get("run_date")))] += 1
            except ValueError:
                continue
        run, source = (seen.most_common(1)[0][0], "research files") if seen else (date.today(), "today")
    if run > latest_run_date():
        sys.exit(f"digest: the run date {run.isoformat()} (from the {source}) is after today, {date.today().isoformat()}. "
                 f"A run cannot be dated in the future. Nothing was written")
    return run, source


def main(argv=None):
    work_arg, run_arg = parse_args(sys.argv[1:] if argv is None else argv)
    if not work_arg:
        sys.exit(__doc__)
    del bad_values[:]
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

    # ---- the findings, read once. A validator row is matched to them by id
    sources = {**research, **validation}
    findings, seen_ids, by_key, live_ids = [], set(), {}, []
    for name, doc in sources.items():
        for f in rows_of(doc, "findings", name):
            if f.get("id") is not None and not isinstance(f.get("id"), str):
                bad(name, "a finding", "id", f.get("id"), "text", "Finding skipped")
                continue
            fid = str(f.get("id") or "").strip()
            if not fid:
                continue
            if f.get("claim") is not None and not isinstance(f.get("claim"), str):
                bad(name, f"finding {fid}", "claim", f.get("claim"), "text", "Finding skipped")
                continue
            if LIVE_TEST.fullmatch(fid):
                live_ids.append(fid)
                print(f"skip {name}: finding {fid} uses a live-test id. LT-n is for the SDR's own tests, which are added to "
                      f"dossier.json by hand. Give the finding the agent's own id")
                continue
            if fid in seen_ids:
                print(f"skip {name}: finding id {fid} is already used by another finding")
                continue
            seen_ids.add(fid)
            by_key.setdefault(id_key(fid), []).append(fid)
            findings.append((name, f, fid))

    # ---- what the validators said
    cands, red, internal, safe_hint, irrelevant = {}, {}, {}, {}, set()
    removed_names, kept_names, blocked_ids, self_rows = [], [], {}, 0
    people_checked = 0
    odd_severity, unmatched, no_id_rows, odd_people = [], [], [], []
    icp = {}

    def resolve(written, file, block):
        """The findings that ids, as a validator wrote them, point at. An id no finding has is printed, never dropped in silence."""
        found = []
        for w in written:
            hit = [w] if w in seen_ids else by_key.get(id_key(w), [])
            if hit:
                found += [i for i in hit if i not in found]
            else:
                unmatched.append({"file": file, "block": block, "ref": " ".join(w.split())})
                print(f"{file}.json: a row in {block} points at {' '.join(w.split())}. No finding has this id. Nothing was marked for it")
        return found

    def refs(row, file, block, where=None):
        """(findings a validator row points at, how many ids the row gave). Every id field of the row is read."""
        written = []
        for field in ID_FIELDS:
            if row.get(field) is None:
                continue
            more, ok = ids_in(row[field])
            if not ok:
                bad(file, where or block, field, row[field], "a finding id, or a list of them", "Read what could be read")
            written += [w for w in more if w not in written]
        if not written and isinstance(row.get("id"), str):
            # A bare "id" is most often the row's own number. It counts as a finding id only when a finding has it.
            hit = [w for w in ids_in(row["id"])[0] if w in seen_ids or id_key(w) in by_key]
            written += hit
        return resolve(written, file, block), len(written)

    def no_id(file, block, n):
        no_id_rows.append(f"{file}.json {block} row {n}")
        print(f"{file}.json: {block} row {n} gives no finding id. The row was not applied")

    for name, v in validation.items():
        agent = agent_of(name)
        late = is_late(name, agent)
        explicit = set()
        for n, row in enumerate(rows_of(v, "verdicts", name, id_rows=True), 1):
            if row.get("_text"):
                bad(name, "verdicts", f"row {n}", row["finding_ref"], "an object", "Read as a finding id with no verdict: unverified")
            ids, given = refs(row, name, "verdicts")
            if not given:
                no_id(name, "verdicts", n)
            where = f"verdict on {', '.join(ids) or 'no finding'}"
            word(row, "verdict", name, where, "Read as unverified")
            word(row, "how_checked", name, where, "Read as summary")
            word(row, "corrected_claim", name, where, "Read as no corrected claim")
            for i in ids:
                if prefix(i).lower() == agent.lower():
                    self_rows += 1  # a validator never rules on its own finding
                    continue
                cands.setdefault(i, []).append((agent, row, late))
                explicit.add(i)
        for row in rows_of(v, "issues", name, id_rows=True):
            ids, _ = refs(row, name, "issues")
            if not ids:
                continue  # an issue on a dossier field, not on a finding
            where = f"issue on {', '.join(ids)}"
            raw = row.get("severity")
            if raw is not None and not isinstance(raw, str):
                bad(name, where, "severity", raw, "text", "Read as block")
            severity, oddity = norm_severity(raw)
            if oddity:
                print(f"{name}.json: {where}: {oddity}")
            for i in ids:
                if oddity:
                    odd_severity.append(i)
                if SEVERITY[severity] >= SEVERITY.get(red.get(i, {}).get("severity"), 0):
                    red[i] = {"severity": severity, "why": str(row.get("why") or ""), "fix": str(row.get("fix") or ""), "oddity": oddity}
        for block, marks in (("internal_only", internal), ("safe_for_prospect", safe_hint)):
            for n, row in enumerate(rows_of(v, block, name, id_rows=True), 1):
                ids, given = refs(row, name, block)
                if not given:
                    no_id(name, block, n)
                for i in ids:
                    marks[i] = str(row.get("why") or "")
        written, ok = ids_in(v.get("irrelevant_findings"))
        if not ok:
            bad(name, "", "irrelevant_findings", v.get("irrelevant_findings"), "a list of finding ids", "Read what could be read")
        irrelevant.update(resolve(written, name, "irrelevant_findings"))
        if "remove_from_outreach" in v or "people" in v:
            listed = v.get("remove_from_outreach")
            if listed is not None and not isinstance(listed, (list, str, dict)):
                bad(name, "", "remove_from_outreach", listed, "a list of names", "Nobody is removed by this list")
            gone, lost = names_of(listed)
            if lost:
                print(f"{name}.json: remove_from_outreach: {lost} of {lost + len(gone)} entries give no name. Nobody is removed by them")
            people = rows_of(v, "people", name)
            people_checked += len(people)
            removed_names.extend(gone)
            for person in people:
                pname = clean_person(next((person[k] for k in NAME_FIELDS if isinstance(person.get(k), str) and person[k].strip()), ""))
                said = person.get("verdict")
                pverdict = said.strip(" \t\n.,;:!").lower().replace(" ", "_").replace("-", "_") if isinstance(said, str) else ""
                where = f"people row {pname or '(no name)'}"
                if pverdict in MOVED_WORDS:
                    pverdict = "moved"
                elif said is not None and pverdict not in VERDICT_ALIAS:
                    if not isinstance(said, str):
                        bad(name, where, "verdict", said, "text", "Read as unknown")
                    else:
                        print(f"{name}.json: {where}: verdict '{said.strip()[:30]}' is not current, likely_current, moved or unknown. Read as unknown")
                    odd_people.append(pname or "(no name)")
                    pverdict = "unknown"
                # one id given as text is a list of one
                written, ok = ids_in(person.get("finding_refs"))
                if not ok:
                    bad(name, where, "finding_refs", person.get("finding_refs"), "a list of finding ids", "Read what could be read")
                person_refs = resolve(written, name, where)
                is_gone = pverdict == "moved" or (pname and any(same_person(pname, g) for g in gone))
                if is_gone:
                    if pname and not any(same_person(pname, g) for g in removed_names):
                        removed_names.append(pname)
                    for i in person_refs:
                        blocked_ids[i] = pname or "a removed person"
                elif len(pname) >= 3:
                    kept_names.append(pname)
                # An older people block without verdict rows still counts as a check of those findings.
                if pverdict in VERDICT_ALIAS:
                    for i in person_refs:
                        if i not in explicit and prefix(i).lower() != agent.lower():
                            cands.setdefault(i, []).append((agent, {
                                "verdict": pverdict, "how_checked": "summary", "evidence_date": person.get("evidence_date"),
                                "evidence_url": person.get("evidence_url"), "note": person.get("note", "")}, late))
        if "scorecard" in v and "tier" in v:
            icp = {"total": v.get("total"), "tier": v.get("tier")}
    people_removed = len({n.lower() for n in removed_names})
    # everyone else we know by name: a surname they share with a removed person is not matched on its own.
    # The removed person's own entry in a research people list is not "someone else", however the name is written there.
    others = [n for n in kept_names + people_in(research.values()) if not any(same_person(n, r) for r in removed_names)]
    removed = name_rules(removed_names, others)

    # ---- one record per finding
    records, dropped, blocked, held, conflicts, disputed, odd_ids = [], [], [], [], [], [], []
    counts = Counter()
    future_dates = 0
    named = set()  # removed people that at least one finding names
    for name, f, fid in findings:
        is_research = name in research
        if True:  # one finding
            if not ID.fullmatch(fid):
                odd_ids.append(fid)
            pre = prefix(fid)
            where = f"finding {fid}"
            source_url = str(f.get("source_url") or "")
            win = decide(cands.get(fid, []), source_url)
            row = win["row"] if win else {}
            verdict = win["verdict"] if win else "not_checked"
            how = win["how"] if win else "not_checked"
            notes = {}
            if verdict == "refuted":
                counts["refuted"] += is_research
                dropped.append({"id": fid, "claim": f.get("claim"), "why": row.get("note", "")})
                continue
            # A corrected claim rests on what the validator checked against, not on the researcher's page.
            # The record takes that source and its date. The first quote backed the first wording, so it goes.
            basis = win.get("basis") if win else None
            first_url, moved = source_url, False
            if basis and basis["url"] and basis["url"].rstrip("/") != source_url.strip().rstrip("/"):
                source_url, moved = basis["url"], True

            # category first: it sets the freshness window and tells us which findings are about a person
            own_cat = (word(f, "category", name, where, "Category set from the id") or "").strip().lower()
            from_id = CATEGORY.get(pre)
            if own_cat in OWN_CATEGORY_WINS and from_id not in PREFIX_ALWAYS_WINS:
                cat = own_cat  # an AI fact ages as an AI fact, when a channel, stack or company agent found it
            else:
                cat = from_id or (own_cat if own_cat in CATEGORIES else "other")
                if from_id in PREFIX_ALWAYS_WINS and own_cat in OWN_CATEGORY_WINS:
                    # a people or why-now finding keeps its own short limit. Calling it "ai" must not buy it 18 more months
                    notes["category"] = f"marked '{own_cat}', but a {pre} finding ages as a {from_id} fact"
            people_finding = "person" in (from_id, cat)  # R2 and R9 findings stay people findings, whatever they are marked
            # blocked when V3 lists the finding under a removed person, when the finding is filed under that
            # person, or when a people finding gives the full name
            about = " ".join(str(f.get(k) or "") for k in ("claim", "detail", "quote", "person", "name"))
            filed_under = {clean_person(f.get(k)).lower() for k in ("person", "name")} - {""}
            person = blocked_ids.get(fid) \
                or next((n for n in removed_names if any(same_person(n, x) for x in filed_under)), None) \
                or next((n for n, full, _, _ in removed if people_finding and full.search(about)), None)
            if person:
                named.add(person)
                counts["blocked_after_check"] += bool(win) and is_research
                blocked.append({"id": fid, "person": person, "why": "The people check removed this person from outreach"})
                continue
            # any other finding that names a removed person stays, but never goes to a prospect or a contact
            named_in = about + " " + str(f.get("source_title") or "")
            names_removed = next((n for n, full, titled, surname in removed
                                  if full.search(named_in) or (titled and titled.search(named_in))
                                  or (surname and people_finding and not filed_under and surname.search(named_in))), None)

            raw_type = word(f, "evidence_type", name, where, "Read as inferred")
            etype = raw_type if raw_type in TYPES else "inferred"
            if etype != raw_type:
                notes["type"] = f"evidence type '{str(raw_type)[:20]}' is not known. Treated as inferred"
            via = norm_via(f)
            if etype == "first_hand" and via != "page":
                etype = "third_party" if via.startswith("connector:") else "disclosed"
                notes["type"] = f"first_hand needs via page. Seen via '{via or 'unknown'}', so it is {etype}"
            if moved and etype in ("first_hand", "disclosed") and is_second_source(first_url, source_url):
                # the corrected wording rests on another website. Nobody showed that it is the account's own
                notes["type"] = f"{etype} was the first source. The corrected claim rests on another website, so it is third_party"
                etype = "third_party"
            if etype == "inferred" and cat == "channel":
                cat = "volume"
            about_tool = str(f.get("about") or "").strip().lower() == "tool" or str(f.get("kind") or "").strip().lower() in TOOL_KINDS

            # how strong the check was. Only a validator's own look counts: via says how the researcher saw it.
            # A live test is never set here: the SDR adds those records to dossier.json and the merge carries them.
            check_url = win["second"] if win else ""
            if moved:  # the second source must sit on a different website from the source the record now names
                others = (check_url, http(first_url)) if how == "two_sources" else (check_url,)  # the first page is the other of the two
                check_url = next((u for u in others if u and is_second_source(source_url, u)), "")

            conf = word(f, "confidence", name, where, "Read as low")
            conf = conf if conf in CONF_RANK else "low"
            if conf == "high" and (how == "summary" or (how == "not_checked" and via != "page")):
                conf = "medium"
                notes["confidence"] = "capped at medium: seen as a search summary only"

            sdate, date_note = clean_date(basis["date"] if moved else f.get("source_date"), run)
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
            limit = min(MAX_AGE.get(cat, 24), 24)
            stale = bool(f.get("stale")) or verdict == "stale" or (age is not None and age > limit)
            if age is not None and cat in FLAG_AGE and FLAG_AGE[cat] < age <= limit:
                notes["age"] = f"{age} months old. Check it before naming a tool"

            # choose the claim BEFORE relabelling a stale record, so a corrected claim is never lost
            fixed = win["fix"] if win else ""
            claim = fixed or str(f.get("claim") or "")
            title, quote = str(f.get("source_title") or ""), str(f.get("quote") or "")[:300]
            if fixed:
                notes["original_claim"] = str(f.get("claim") or "")[:200]
                if quote:
                    notes["original_quote"] = quote[:200]
                quote = basis["quote"][:300] if basis else ""
                if moved:
                    notes["original_source"] = first_url[:200]
                    title = ""  # the first title names the first page
            if win and win["gap"]:
                notes["fact_check_gap"] = win["gap"]
            if stale and verdict in ("confirmed", "corrected"):
                verdict = "stale"
            counts[verdict] += is_research  # counted after every relabel, so the stamp matches the records

            rt = red.get(fid)
            is_disputed = bool(win and win["disputed"])
            dated = parse_date(sdate)
            basics = (etype != "inferred" and conf != "low" and dated is not None and dated[3] != "year"
                      and not stale and fid not in internal and not (rt and rt["severity"] == "block")
                      and fid not in irrelevant and bool(http(source_url)) and not about_tool
                      and not names_removed and not is_disputed)
            ok = basics and verdict in ("confirmed", "corrected") and how in HOW_SAFE
            # pending: one real check away from safe. The catch-up checker (V6) looks at these.
            pending = basics and not ok and not rt and how in ("summary", "not_checked") and verdict in ("confirmed", "corrected", "not_checked")

            rec = {
                "id": fid, "claim": claim, "evidence_type": etype, "source_url": source_url,
                "source_title": title, "source_date": sdate, "quote": quote,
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
                method = f.get("method")
                rec["method"] = method if isinstance(method, str) and method.strip() \
                    else str(f.get("detail") or "")[:200] or "Estimate. See the research file."
            if pending:
                rec["pending"] = True
            if fixed:
                rec["was_corrected"] = True
            if check_date:
                rec["check_date"] = check_date
            if win:
                rec["checked_by"] = win["agent"]
                if row.get("note"):
                    notes["fact_check"] = row["note"]
                if win.get("upheld") and win["upheld"] != win["agent"]:
                    notes["corrected_by"] = f"{win['upheld']} corrected the claim. {win['agent']} confirmed the corrected wording"
                if win.get("oddity"):
                    notes["verdict_word"] = win["oddity"]
                if win.get("conflict"):
                    notes["conflict"] = win["conflict"]
                    conflicts.append(fid)
            if is_disputed:
                rec["disputed"] = True
                notes["disputed"] = "one validator refuted this. Internal until V6 settles it. V6 lists it only when prospect text, a contact or outreach cites it. Otherwise drop it"
                disputed.append(fid)
            if names_removed:
                named.add(names_removed)
                notes["removed_person"] = f"names {names_removed}, whom the people check removed from outreach. Internal only"
                held.append({"id": fid, "person": names_removed})
            if rt:
                notes["red_team"] = f"{rt['severity']}: {rt['fix'] or rt['why']}"
                if rt["oddity"]:
                    notes["severity_word"] = rt["oddity"]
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
    save(out / "evidence.jsonl", "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records))
    # A slim, greppable index per agent prefix: what synthesis agents read first.
    by_prefix = {}
    for r in records:
        pre = prefix(r["id"])
        # the prefix becomes a file name. An odd id must never choose where a file is written
        by_prefix.setdefault(pre if re.fullmatch(r"[A-Za-z0-9]{1,12}", pre) else "other", []).append(r)
    hidden = ("safe_for_prospect", "original_claim", "original_quote", "original_source")
    for pre, rows in by_prefix.items():
        lines = [f"# Evidence index {pre} — id | verdict | how checked | prospect | type | confidence | date | claim | notes",
                 "SAFE = may go to a prospect. PENDING = one real check away from safe (V6 tries it). internal = never.",
                 "Full records are in evidence.jsonl. Reference ids only; merge_parts.py copies the records.", ""]
        for r in rows:
            n = r.get("notes", {})
            note = " ; ".join(f"{k}: {str(v)[:110]}" for k, v in n.items() if k not in hidden)
            state = "SAFE" if r["prospect_safe"] else "PENDING" if r.get("pending") else "internal"
            line = (f"{r['id']} | {r['verdict']} | {r['how_checked']} | {state} | {r['evidence_type']} | "
                    f"{r['confidence']} | {r['source_date']} | {r['claim']}" + (f" | {note}" if note else ""))
            lines.append(" ".join(line.split()))  # one finding, one line
        save(out / f"index-{pre}.md", "\n".join(lines) + "\n")
    for name, doc in sources.items():
        slim = {k: v for k, v in doc.items() if k not in ("findings", "verdicts", "not_checked")}
        save(out / "blocks" / f"{name}.json", json.dumps(slim, ensure_ascii=False, indent=1))
    checked = sum(counts[v] for v in VERDICTS) + counts["blocked_after_check"]
    # a removed person that no finding names. Blocking by V3's finding_refs counts as named
    unseen = [n for n in dict.fromkeys(removed_names) if n not in named and n not in blocked_ids.values()]
    stats = {
        "run_date": run.isoformat(), "run_date_from": run_from,
        "facts_total": sum(len(rows_of(d, "findings")) for d in research.values()),
        "facts_checked": checked, "confirmed": counts["confirmed"], "corrected": counts["corrected"],
        "dropped": counts["refuted"], "unverified_or_stale": counts["unverified"] + counts["stale"],
        "unverified": counts["unverified"], "stale": counts["stale"], "not_checked": counts["not_checked"],
        "people_checked": people_checked, "people_removed": people_removed,
        "people_findings_blocked": len(blocked), "people_findings_internal": len(held),
        "records": len(records),
        "prospect_safe": sum(1 for r in records if r["prospect_safe"]),
        "pending": sum(1 for r in records if r.get("pending")),
        "how_checked": {k: sum(1 for r in records if r["how_checked"] == k) for k in HOW_CHECKED},
        "verdicts": {k: sum(1 for r in records if r["verdict"] == k) for k in ("confirmed", "corrected", "unverified", "stale", "not_checked")},
        "red_team": {s: sum(1 for v in red.values() if v["severity"] == s) for s in SEVERITY},
        "red_team_odd_severity": sorted(set(odd_severity)),
        "via": {k or "unknown": sum(1 for r in records if r["via"] == k) for k in sorted({r["via"] for r in records})},
        "self_verdict_rows_ignored": self_rows, "verdict_conflicts": conflicts, "disputed": disputed,
        "dates_after_run": future_dates, "odd_ids": odd_ids,
        # what a validator wrote that reached no finding. Each one is a mark that may be missing from a record
        "unmatched_refs": unmatched, "rows_with_no_id": no_id_rows, "live_test_ids_skipped": live_ids,
        "people_odd_verdicts": odd_people, "removed_people_in_no_finding": unseen,
        "bad_values_count": len(bad_values), "bad_values": bad_values[:25],  # the full list is in the printed output
        "icp": icp, "refuted": dropped, "blocked": blocked, "kept_internal": held,
    }
    save(out / "stats.json", json.dumps(stats, ensure_ascii=False, indent=1))
    h = stats["how_checked"]
    print(f"digest: {len(records)} evidence records, {stats['prospect_safe']} prospect-safe, "
          f"{checked} fact-checked ({counts['confirmed']} confirmed, {counts['corrected']} corrected, {counts['refuted']} dropped), "
          f"{counts['not_checked']} not checked -> {out}")
    print(f"how checked: {h['page']} page, {h['two_sources']} two sources, {h['live_test']} live test, "
          f"{h['summary']} summary only, {h['not_checked']} not checked. {stats['pending']} pending. Run date {run.isoformat()}.")
    if blocked:
        print(f"blocked {len(blocked)} findings about people removed from outreach: {', '.join(b['id'] for b in blocked[:8])}")
    if held:
        print(f"kept {len(held)} findings internal. They name a person removed from outreach: {', '.join(x['id'] for x in held[:8])}")
    if self_rows:
        print(f"ignored {self_rows} verdict rows that a validator wrote about its own findings")
    if conflicts:
        print(f"validators disagree on {len(conflicts)} findings: {', '.join(conflicts[:8])}. See the notes on each record")
    if disputed:
        print(f"disputed findings: {len(disputed)}. One validator refuted each, so each stays internal: {', '.join(disputed[:8])}. "
              f"V6 lists one only when prospect text, a contact or outreach cites it. Otherwise drop it")
    if odd_ids:
        print(f"{len(odd_ids)} finding ids do not follow <PREFIX>-<number>, so no verdict can reach them: {', '.join(odd_ids[:8])}")
    if unmatched:
        print(f"{len(unmatched)} validator rows point at an id no finding has: {', '.join(u['ref'] for u in unmatched[:8])}. "
              f"Each is named above and listed in stats.unmatched_refs. Check the id, then run the digest again")
    if no_id_rows:
        print(f"{len(no_id_rows)} validator rows give no finding id and were not applied: {', '.join(no_id_rows[:5])}")
    for n in unseen:
        print(f"removed from outreach, but no finding names this person: {n}. Check the spelling against the research files")
    if bad_values:
        print(f"{len(bad_values)} values in agent files had the wrong type. Each is named above, with what was done with it")


if __name__ == "__main__":
    main()
