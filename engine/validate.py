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
# Between two words: any run of spaces, line breaks, no-break spaces, hyphens or dashes.
SEP = r"[\s\u00a0\u2010-\u2015-]+"
# Words the prospect must never read. An estimated decision window is internal only.
# Every form counts: "renew", "renews", "renewing", "up for renewal", "expiry", "expiring", "term ends", "end of contract",
# "your agreement ends in 2027", "the contract runs out", "the licence lapses", "goes out of support".
TIMED_THING = r"(?:contract|agreement|licen[cs]e|subscription|(?<!long[\s-])(?<!short[\s-])(?<!near[\s-])(?<!mid[\s-])term)"
ENDS = rf"(?:ends?|ended|ending|runs?{SEP}out|ran{SEP}out|running{SEP}out|lapses?|lapsed|lapsing|is{SEP}up|comes?{SEP}up)"
TIMING_WORDS = [
    ("contract end", rf"\bcontract{SEP}(?:(?:is|was|will|has|would|may|might){SEP})?end(?:s|ed|ing)?\b"
                     rf"|\b{TIMED_THING}{SEP}(?:\w+{SEP}){{0,2}}?{ENDS}\b"),
    ("end of contract", rf"\bend{SEP}of{SEP}(?:(?:the|your|its|this|that|their|our|a|an|current|existing|present){SEP}){{0,3}}"
                        rf"(?:contract|term|agreement|licen[cs]e|subscription)\b"),
    ("term ends", rf"\bterm{SEP}end(?:s|ed|ing)\b"),
    # renew, renews, renewal, renewing. "renewed" too, but not "a renewed focus". Never "renewable".
    ("renewal", r"\brenew(?:s|al|als|ing)?\b|\brenewed\b(?!\s+(?:focus|push|commitment|emphasis|interest|effort|energy|attention"
                r"|investment|drive|strategy|vision|purpose|confidence|optimism|ambition|sense)\b)"),
    # "support ends in 2027", "the support ends date". Not opening hours: "phone support ends at 8pm", "ends on weekends".
    ("end of support", rf"\bend{SEP}of{SEP}support\b|\bout{SEP}of{SEP}support\b"
                       rf"|\bsupport{SEP}(?:\w+{SEP}){{0,2}}?(?:ends?|ended|ending|runs?{SEP}out|lapses?|lapsed)\b"
                       rf"(?!{SEP}(?:at{SEP}(?:\d|noon|midnight|night)|on{SEP}(?:week|sat|sun|mon|tue|wed|thu|fri|public|bank|holiday)|when\b|once\b))"),
    ("end of life", rf"\bend{SEP}of{SEP}life\b|\beol\b"),
    ("expires", r"\bexpir(?:y|e|es|ed|ing|ation|ations)\b"),
]
# The same words about something a CUSTOMER holds are service facts, not contract timing: "card renewal takes two calls",
# "an expired card", "renewing a policy", "passport expiry reminders", "at the end of the term deposit".
CUSTOMER_PRODUCT = (r"(?:cards?|polic(?:y|ies)|plans?|passports?|deposits?|memberships?|visas?|permits?|loans?|mortgages?|insurance"
                    r"|tickets?|passes|sims?|warrant(?:y|ies)|prescriptions?|registrations?|vouchers?|points|miles)")
PRODUCT_BEFORE = re.compile(rf"\b{CUSTOMER_PRODUCT}['’]?s?{SEP}$", re.IGNORECASE)
NOT_A_CUSTOMER_PRODUCT = re.compile(r"\b(?:support|maintenance|licen[cs]e|software|platform|vendor|hosting|cloud|service)\W+\w+['’]?s?\W*$",
                                    re.IGNORECASE)  # "your support plan expires" is still contract timing
PRODUCT_AFTER = re.compile(rf"^{SEP}(?:(?:a|an|the|their|his|her|of|for|on){SEP}){{0,2}}{CUSTOMER_PRODUCT}\b", re.IGNORECASE)
TIMING_HELP = "If this is about a customer's card or policy, reword it (replacement card, extend a policy)"


def timing_words(text):
    """The contract-timing words a text uses, as labels. A word about a customer's own card, policy or plan is not one."""
    found = []
    for label, pattern in TIMING_WORDS:
        for m in re.finditer(pattern, text, re.IGNORECASE):
            before = text[:m.start()]
            if (PRODUCT_BEFORE.search(before) and not NOT_A_CUSTOMER_PRODUCT.search(before)) or PRODUCT_AFTER.match(text[m.end():]):
                continue
            found.append(label)
            break
    return found


# A decision window may rest only on a stated term or a vendor end-of-support date. These words show a guessed term.
TERMISH = r"(?:terms?|contracts?|agreements?|deals?|licen[cs]es?|subscriptions?|years?|yrs?|months?)"
# Always a guess: assumed, typical, usual, customary, guess, presumably. A guess when said of a term: probably, likely, normal,
# default, common, estimate ("likely 3 years", "three to five years is common"). "Review likely from 2027-Q4" is not one.
MAYBE = r"(?:probabl\w*|likely|normal\w*|default\w*|common\w*|estimat\w*)"
ASSUMED_TERM = re.compile(rf"\bassum\w*|\btypical\w*|\busual\w*|\bcustomar\w*|\bguess\w*|\bpresum\w*"
                          rf"|\bstandard{SEP}(?:[\w-]+{SEP}){{0,3}}?terms?\b"
                          rf"|\b{MAYBE}{SEP}(?:[\w-]+{SEP}){{0,3}}?{TERMISH}\b|\b{TERMISH}{SEP}(?:[\w-]+{SEP}){{0,3}}?{MAYBE}\b"
                          rf"|\bindustry{SEP}norm\w*|\bmost{SEP}contracts\b", re.IGNORECASE)
TERM_TOPIC = re.compile(r"\b(?:terms?|contracts?|agreements?|deals?|licen[cs]es?|subscriptions?|years?|months?)\b", re.IGNORECASE)
# What a source must say before a window can be dated from it.
MONTH = r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*"
COUNT = r"(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten)"
SPAN = rf"{COUNT}{SEP}(?:year|yr|month)s?"
DEAL = r"(?:contract|agreement|term|deal|licen[cs]e|subscription|extension|engagement|partnership)s?"
# A term is stated only when a length or an end date is said OF the deal. "Used it for six years" and "in the last 12 months"
# state no term. "A five-year contract", "agreement for three years", "contract runs until March 2028", "extended to 2028" do.
TERM_STATED = re.compile(
    rf"\b{SPAN}\W+(?:\w+\W+){{0,1}}?{DEAL}\b"
    rf"|\b{DEAL}\W+(?:\w+\W+){{0,4}}?(?:for|of|over|lasting|runs?|running|spans?){SEP}(?:[\w-]+{SEP}){{0,2}}?{SPAN}\b"
    rf"|\b{DEAL}\W+(?:\w+\W+){{0,4}}?(?:until|till|through|to|ends?|ending|expir\w+)\W+(?:\w+\W+){{0,3}}?(?:19|20)\d{{2}}\b"
    rf"|\b(?:signed|extended|renewed|awarded|contracted)\W+(?:\w+\W+){{0,6}}?(?:for|until|till|through){SEP}(?:[\w-]+{SEP}){{0,3}}?"
    rf"(?:{SPAN}|(?:19|20)\d{{2}})\b", re.IGNORECASE)
# An end of support is stated only in these words. "The support team won an award" and "a maintenance window" state none.
SUPPORT_END_STATED = re.compile(
    rf"\bends?{SEP}(?:of{SEP})?(?:(?:standard|mainstream|extended|vendor|product|its|all|active|general){SEP}){{0,2}}(?:support|life|maintenance|sale)\b"
    rf"|\b(?:support|maintenance)\W+(?:\w+\W+){{0,5}}?(?:ends?|ended|ending|stops?|ceases?|withdrawn)\b"
    rf"|\bretir\w+|\bsunset\w*|\bdiscontinu\w+|\bwithdraw\w+|\beol\b", re.IGNORECASE)
YEAR = re.compile(r"\b(?:19|20)\d{2}\b")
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
IN_HOUSE = {"in-house", "in house", "inhouse"}
# A hard-stop note that says the check was never run. Such a row is not_checked, never clear.
CHECK_NOT_RUN = re.compile(
    rf"\bnot{SEP}(?:been{SEP}|be{SEP}|yet{SEP})?(?:checked|searched|verified)\b|\bnobody{SEP}(?:has{SEP}|could{SEP}|can{SEP})?(?:checked|check|verified|verify)\b|\bunchecked\b|\bunverified\b"
    rf"|\b(?:did|do|does|have|has|could|can)(?:{SEP}not|n['’]t){SEP}(?:check|search|verify|look)\b"
    rf"|\bno{SEP}(?:\w+{SEP}){{0,3}}(?:search|check|look{SEP}?up){SEP}(?:(?:was|were|has{SEP}been){SEP})?(?:run|made|done)\b", re.IGNORECASE)
# Words that say we saw the service ourselves. True only when a person ran a live test.
FIRST_HAND_CLAIM = re.compile(
    rf"\b(?:as|how|the{SEP}way){SEP}(?:a|the|your|their){SEP}customers?{SEP}sees?{SEP}(?:it|them|things)\b"
    rf"|\bwe(?:{SEP}have|{SEP}had|['’]ve|['’]d)?{SEP}(?:saw|seen|observed|tested|tried)\b"
    rf"|\bcustomer['’]?s?['’]?{SEP}eyes?\b", re.IGNORECASE)
AGENTS_WARN_X, AGENTS_FAIL_X = 3, 10  # business_case.agents_fte against the agent count the contact volume implies
NOTE_MAX, NOTE_FREE = 300, 200  # characters in a LinkedIn connection note: a paid account, a free account
SDR_NAME_ROOM = 20  # characters kept for the SDR's name when a note is measured

# People. Words in a contact name that are a title, not a name.
NAME_TITLES = {"mrs", "miss", "prof", "professor", "sir", "dame", "dato", "datuk", "datin", "tun", "shri", "smt", "phd", "mba"}
# Words that are a name and also an everyday word or a month. Code cannot tell "May I share" from "May said".
# For these the new every-word check warns. It does not fail.
EVERYDAY_WORDS = {
    "may", "will", "mark", "grace", "rose", "bill", "low", "park", "young", "long", "sun", "law", "hope", "joy", "faith",
    "art", "rich", "max", "bank", "banks", "day", "man", "king", "best", "price", "bell", "hall", "wing", "page", "gold",
    "sky", "dawn", "summer", "june", "april", "august", "chase", "hunter", "pat", "sue", "rob", "don", "guy", "jack", "bob",
    "dean", "dale", "lane", "reed", "rice", "wood", "woods", "stone", "hill", "field", "fields", "brook", "brooks", "lake",
    "west", "north", "south", "east", "short", "strong", "sharp", "smart", "wise", "good", "white", "black", "brown",
    "green", "gray", "grey", "blue", "baker", "cook", "carter", "mason", "miller", "cross", "power", "powers", "small",
    "little", "love", "peace", "major", "new", "old", "chance", "case", "check", "call", "can", "hand", "home", "key",
    "light", "main", "more", "moon", "star", "way", "win", "sunny", "happy", "lucky", "angel", "prince", "queen", "cherry",
    "apple", "ruby", "pearl", "crystal", "amber", "jade", "ivy", "lily", "daisy", "iris", "violet", "olive", "hazel", "holly",
    "robin", "jay", "drew", "sandy", "rocky", "cliff", "glen", "heath", "forest", "river", "harmony", "melody", "destiny",
    "journey", "story", "honor", "justice", "sage", "fox", "wolf", "bear", "bird", "fish", "winter", "autumn", "march",
    # a name that is also a place, a people or a faith: "in Victoria", "Christian holidays", "Hong Kong"
    "christian", "victoria", "hong", "kong", "sydney", "perth", "adelaide", "darwin", "wellington", "hamilton", "nelson",
    "georgia", "jordan", "chad", "israel", "india", "china", "kent", "devon", "florence", "paris", "milan", "lima", "austin",
    "dallas", "houston", "phoenix", "orlando", "carolina", "dakota", "virginia", "washington", "lincoln", "jackson",
    "madison", "regina", "alexandria", "santiago", "francisco", "jose", "indian", "chinese", "german", "french", "english",
    "irish", "scott", "norman", "roman", "holland", "ireland", "england", "wales", "brittany", "savannah", "sierra", "asia"}
# Two-letter words that open a sentence in plain English: "Do you have", "My team", "An example", "So we looked".
SHORT_OPENERS = {"do", "my", "an", "so", "no", "to", "in", "on", "or", "we", "he", "me", "us", "go", "be", "at", "it", "is", "as",
                 "of", "up", "by", "if", "am"}
# The greeting of a message: a greeting word, then at most four words, then a comma, a full stop, a dash or a line break.
GREETING = re.compile(r"^\s*(?:hi|hello|hey|dear|good\s+(?:morning|afternoon|evening))\b(?:[ \t]+[^\s,.!?:;]+){0,4}"
                      r"(?=[ \t]*(?:[,.!?:;\n\u2013\u2014-]|$))", re.IGNORECASE)

# Scores the prospect must never read: a rating, a review count, an index score, a value number.
MAGNITUDES = ((1e9, "b|bn|billion"), (1e6, "m|mn|million"), (1e3, "k|thousand"))
MAGNITUDE = "|".join(words for _, words in MAGNITUDES)
# A number followed by one of these is not a rating. "%" is tested apart: no word boundary follows it.
NOT_A_RATING = rf"(?:%|(?:{MAGNITUDE}|percent|per\s*cent|percentage|x|times|minutes?|mins?|hours?|hrs?|seconds?|secs?|days?|weeks?|months?|years?)\b)"
COUNTED_THINGS = r"(?:customers|callers|people|users|members|contacts|calls|chats|posts|replies|cases|requests|times|channels|stages|questions|dimensions)"
SCORE_PATTERNS = [  # the general shapes: "<number> rating", "<number> stars", "<number> reviews", "out of 5"
    ("a star rating", r"(?<![\w.,/])\d(?:[.,]\d+)?\s*-?\s*stars?\b"),
    ("a rating or a review count",
     rf"(?<![\w.,/])(?P<n>\d[\d.,]*)\s*(?:(?:{MAGNITUDE})\b)?\+?\s*(?:(?:app|store|customer|user|public|online|star|verified)\s+)*"
     r"(?P<noun>ratings?|reviews?|reviewers?)\b"),
    ("a rating", r"\b(?:rating|rated)\s+(?:(?:of|at|is|was|it)\s+)?\d+(?:\.\d+)?"),
    ("a score out of 5", rf"\bout\s+of\s+5\b(?!\s+{COUNTED_THINGS}\b)|(?<![\d.,/])[0-5](?:\.\d+)?\s*/\s*5(?![\d.,/])"),
]
# Our own index numbers count as quoted only in a sentence that talks about a score. "We read 60 posts" is a plain count.
INDEX_TOPIC = re.compile(r"\b(?:index|indexes|indices|scor(?:e|es|ed|ing)|maturity|out\s+of\s+100)\b|/\s*100\b", re.IGNORECASE)
CURRENCY_BEFORE = re.compile(r"(?:US\$|\$|[€£¥₹]|\b[A-Z]{3})\s?$")
AMOUNT_ALONE = re.compile(r"^\s*(?:$|[.,;:!?)]|(?:a|per|each|every|in|annually|yearly|dollars?|usd|saved|saving|savings|value|worth|back"
                          r"|to|and|or|on|at|by|for|is|was|could|can|may|might)\b)", re.IGNORECASE)
# Money in a message, whoever's money it is: a currency sign or code with a number, a number with a currency word,
# or a bare "2 million a year". "Four million calls a year" counts calls, not money.
NUMBER_WORD = (r"(?:a|an|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|twenty|thirty|forty|fifty|sixty|seventy"
               r"|eighty|ninety|half|several|few)")
CURRENCY_CODE = r"(?:USD|SGD|AUD|NZD|HKD|INR|JPY|EUR|GBP|CNY|RMB|MYR|IDR|THB|PHP|VND|KRW|TWD|CAD|AED|SAR|LKR|BDT|PKR)"
CURRENCY_WORD = r"(?:dollars?|rupees?|yen|euros?|pounds?|ringgit|baht|pesos?|rupiah|yuan|dirhams?|riyals?)"
BIG = rf"(?:hundred|thousand|{MAGNITUDE})"
MONEY_PATTERNS = [
    re.compile(r"(?:(?<![A-Za-z])(?:US|S|A|NZ|HK|C|R)?\$|[€£¥₹₩₱฿₫])\s?\d[\d.,]*(?:\s*(?:" + BIG + r")\b)?", re.IGNORECASE),
    re.compile(rf"\b{CURRENCY_CODE}\s?\d[\d.,]*(?:\s*(?i:{BIG})\b)?"),
    re.compile(rf"(?<![\w.,])\d[\d.,]*(?:\s*(?i:{BIG}))?\s*{CURRENCY_CODE}\b"),
    re.compile(rf"(?<![\w.,])(?:\d[\d.,]*|{NUMBER_WORD}\b)(?:[\s-]*{BIG}\b)*\s*(?:(?:US|Singapore|Australian|Hong\s+Kong|New\s+Zealand)\s+)?"
               rf"{CURRENCY_WORD}\b", re.IGNORECASE),
    re.compile(rf"(?<![\w.,])(?:\d[\d.,]*|{NUMBER_WORD}\b)[\s-]*(?:million|billion|mn|bn|m|k)\b"
               r"(?=\s+(?:(?:a|per|each|every)\s+(?:year|month|quarter|annum)|annually|yearly|in\s+(?:savings?|value|costs?|spend|revenue)"
               r"|of\s+(?:savings?|value|costs?|spend)|saved|savings?|worth|back)\b)", re.IGNORECASE),
]


def money_in(text):
    """The first money figure a message carries, as written. '' when it carries none."""
    for rx in MONEY_PATTERNS:
        m = rx.search(text or "")
        if m:
            return " ".join(m.group(0).split())
    return ""


AI_LAYER = re.compile(r"\b(?:assistants?|chat\s?bots?|voice\s?bots?|bots?|virtual\s+agents?|ai\s+agents?|conversational|self[-\s]service)\b", re.IGNORECASE)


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


def latest_run_date():
    """The latest date a run may carry: today, plus one day because APJI is hours ahead of the machine's clock."""
    return date.today() + timedelta(days=1)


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
    """A row is in-house only when its vendor field says so. The status alone never exempts a named vendor from the name checks."""
    return str(inc.get("vendor") or "").strip().lower() in IN_HOUSE


def _clean_name(value):
    """'Possibly X.' -> 'X'. A placeholder such as 'Not public' gives ''."""
    name = re.sub(r"^\s*possibly\s+", "", str(value or ""), flags=re.IGNORECASE).strip(" .")
    return "" if _is_placeholder(name) else name


def incumbent_names(inc, own_tools=False):
    """The vendor, product and candidate names a row carries. Placeholders give none.

    A row whose vendor is 'In-house' gives none either: its product is the brand's own tool, which the brand names in public.
    own_tools=True returns those names too, for checks that ask what a row is about.
    """
    if _is_in_house(inc) and not own_tools:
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
    if len(head) >= 4 and head.lower() not in GENERIC_WORDS and not _is_placeholder(head) and head not in out:
        out.append(head)
    # A channel the customer uses by name (a messaging app, a social network) is public knowledge, not a vendor leak.
    return [p for p in out if p.lower() not in channel_words]


def _named_in(name, text):
    return bool(name) and bool(_phrase_re(name).search(text))


def _evidence_text(e):
    return f"{e.get('claim') or ''} {e.get('quote') or ''}"


# ---------------------------------------------------------------- people the prospect must not read about
def _word_re(word, flags=0):
    return re.compile(rf"(?<![A-Za-z0-9]){re.escape(word)}(?![A-Za-z0-9])", flags)


def name_words(name):
    """The words of a contact name that code tests one by one: 3 or more letters, starting with a capital.

    Both halves of a double surname count. So does the family name when it is written first.
    """
    out = []
    for w in re.split(r"[\s\u00a0\u2010-\u2015.,()\"“”-]+", str(name or "")):
        if len(w) >= 3 and w[0].isupper() and w.lower() not in NAME_TITLES and w not in out:
            out.append(w)
    return out


def person_patterns(name, brand_words=()):
    """(label, pattern, soft) for one contact. soft = code cannot tell the word from the person: warn, do not fail.

    The whole name and its last word fail as before. Every other word of 3 or more letters is tested too.
    Soft: a new word that is also an everyday word ("May"), and any word that is part of the account's own name
    (a family firm whose director shares its name).
    """
    name = str(name or "").strip()
    parts = name.split()
    out = [(name, _word_re(name, re.IGNORECASE), False)] if name else []
    last = parts[-1] if len(parts) > 1 and len(parts[-1]) >= 2 else ""
    if last:
        out.append((last, _word_re(last), last.lower() in brand_words))
    for w in name_words(name):
        if w != last and w != name:
            out.append((w, _word_re(w), w.lower() in EVERYDAY_WORDS or w.lower() in brand_words))
    return out


def name_hit(label, rx, soft, text, own_words=(), place_words=()):
    """How a text uses one word of a contact's name: None (not there), (False, '') = names the person, (True, why) = may not.

    Code cannot tell these from the person, so they warn: the word then another capitalised word that is not part of the
    name ("Hong Kong"), a two-letter word that opens a sentence ("Do you have", "My team"), a word that is also in the
    account's region or in a channel name ("in Victoria").
    """
    hard, why = False, ""
    for m in rx.finditer(text):
        if soft:
            why = why or soft
            continue
        if " " in label.strip():  # the whole name is always the person
            return False, ""
        word = label.lower()
        nxt = re.match(r"[ \t\u00a0]+([A-Z][\w'’-]+)", text[m.end():])
        starts = re.search(r"(?:^\s*|[.!?:;]['\"”’)]?\s+|\n\s*)$", text[:m.start()]) is not None
        if nxt and nxt.group(1).lower() not in own_words and nxt.group(1).lower().rstrip("'’s") not in own_words:
            why = why or f"'{label} {nxt.group(1)}' may be a place or another name"
        elif len(label) == 2 and starts and word in SHORT_OPENERS:
            why = why or f"'{label}' opens a sentence and is also an everyday word"
        elif word in place_words:
            why = why or f"'{label}' is also in the account's region or a channel name"
        else:
            hard = True
    if hard:
        return False, ""
    return (True, why) if why else None


def linkedin_first_notes(dossier):
    """The first LinkedIn note of each person, as the SDR sends it: their opener, a space, the Day 1 text.

    Only a sequence whose first step is on LinkedIn has one. A person is counted in the first sequence that lists them.
    The first name is filled in, and the SDR's name takes SDR_NAME_ROOM characters. Returns [{"persona", "day", "name", "chars"}].
    """
    by_name = {str(c.get("name") or "").strip().lower(): c for c in dossier.get("contacts") or []}
    placed, out = set(), []
    for seq in (dossier.get("outreach") or {}).get("sequences") or []:
        mine = [k for k in dict.fromkeys(str(n).strip().lower() for n in seq.get("for_contacts") or []) if k not in placed]
        placed.update(mine)
        if not seq.get("steps"):
            continue
        first = min(seq["steps"], key=lambda st: st.get("day") or 0)
        if first.get("channel") != "linkedin":
            continue
        for k in mine:
            c = by_name.get(k)
            opener = str((c or {}).get("opener") or "").strip()
            if not opener:
                continue
            note = f"{opener} {str(first.get('body') or '').strip()}"
            note = re.sub(r"\{\{\s*first_name\s*\}\}", (c["name"].split() or [""])[0], note)
            note = re.sub(r"\{\{\s*sdr_name\s*\}\}", "x" * SDR_NAME_ROOM, note)
            out.append({"persona": seq.get("persona"), "day": first.get("day"), "name": c["name"], "chars": len(note)})
    return out


def without_greeting_names(body, addressed):
    """A message may greet the person it is sent to by name. Blank that name out of the greeting line only."""
    m = GREETING.match(body or "")
    if not m:
        return body or ""
    line = m.group(0)
    for name in addressed:
        for _, rx, _ in person_patterns(name):
            line = rx.sub(" ", line)
    return line + body[m.end():]


# ---------------------------------------------------------------- scores the prospect must not read
def _as_number(value):
    """4.6 for 4.6, '4.6' or '4.6/5'. None when no number can be read."""
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    m = re.match(r"\s*(\d+(?:\.\d+)?)", str(value or ""))
    return float(m.group(1)) if m else None


def _amount_forms(x):
    """Ways a large number is written: 212,000 · 212000 · 212K · 212 thousand · 4.5M · 4.5 million."""
    v, forms = float(x), []
    if v < 1000:
        return None
    # A number that could be a year (2,026) counts only when written with its separator.
    gap = r"[,.\s\u00a0]" if 1900 <= v <= 2100 else r"[,.\s\u00a0]?"
    forms.append(gap.join(f"{int(round(v)):,}".split(",")))
    for size, words in MAGNITUDES:
        if 1 <= v / size < 1000:
            short = f"{v / size:.2f}".rstrip("0").rstrip(".")
            forms.append(rf"{re.escape(short)}[\s\u00a0]*(?:{words})\b")
    return rf"(?<![\d.,])(?:{'|'.join(sorted(set(forms), key=len, reverse=True))})(?![\d])"


def score_numbers(dossier, idx, value):
    """The account's own internal numbers, as patterns: ratings, review counts, index scores, value numbers."""
    ratings, counts, index_scores, amounts = set(), set(), set(), set()
    rows = list((dossier.get("voice_of_customer") or {}).get("ratings") or [])
    rows += [inc.get("review_signal") for inc in dossier.get("incumbents", []) if isinstance(inc.get("review_signal"), dict)]
    for row in rows:
        r = _as_number(row.get("rating"))
        if r is not None and r != int(r):  # a whole number such as 4 is caught by its shape: "4 stars", "4 out of 5"
            ratings.add(f"{r:g}")
        n = row.get("review_count")
        if value_model.is_number(n) and n >= 1000:
            counts.add(int(n))
    for v in (idx.get("experience"), idx.get("ai")):  # the two overall indexes. Channel numbers are too many to tell from counts
        if v is not None:
            index_scores.add(int(round(v)))
    for s in value_model.SCENARIOS:
        sc = (value.get("scenarios") or {}).get(s) or {}
        for v in [sc.get("total"), sc.get("cost_to_serve")] + list((sc.get("levers") or {}).values()):
            if value_model.is_number(v) and v >= 1000:
                amounts.add(value_model.sig2(v))
    return {
        # "4.6" alone. Not "4.6 million", "4.6 minutes", "$4.6" or "version 4.6".
        "ratings": [(r, re.compile(rf"(?<![\d.,$])(?<!version )(?<!release )(?<!\bv)(?:{re.escape(r)})(?![\d])(?!\s*{NOT_A_RATING})",
                                   re.IGNORECASE)) for r in sorted(ratings)],
        "counts": [(f"{n:,}", re.compile(_amount_forms(n), re.IGNORECASE)) for n in sorted(counts)],
        "indexes": [(str(n), re.compile(rf"(?<![\d.,])(?:{n})(?![\d%]|[.,]\d|\s*(?:{MAGNITUDE}|percent|per\s*cent)\b)", re.IGNORECASE))
                    for n in sorted(index_scores)],
        "amounts": [(value_model.money(a), re.compile(_amount_forms(a), re.IGNORECASE)) for a in sorted(amounts)],
    }


def quoted_scores(text, numbers):
    """What kind of internal number a text quotes, and the words that show it. [] when it quotes none."""
    found = []
    for label, pattern in SCORE_PATTERNS:
        for m in re.finditer(pattern, text, re.IGNORECASE):
            groups = m.groupdict()
            # "your 2026 review" is a year, not a count of reviews
            if groups.get("n") and re.fullmatch(r"(?:19|20)\d{2}", groups["n"]) and not groups["noun"].lower().startswith("reviewer"):
                continue
            found.append((label, m.group(0)))
            break
    for shown, rx in numbers["ratings"]:
        if rx.search(text):
            found.append(("a rating", shown))
    for shown, rx in numbers["counts"]:
        m = rx.search(text)
        if m:
            found.append(("a review count", m.group(0)))
    for sentence in sentences(text):
        if INDEX_TOPIC.search(sentence):
            found += [("an index score", shown) for shown, rx in numbers["indexes"] if rx.search(sentence)]
    for shown, rx in numbers["amounts"]:
        for m in rx.finditer(text):
            # "300,000 customers" counts people. "US$300K" or "300K a year" is money.
            if CURRENCY_BEFORE.search(text[:m.start()]) or AMOUNT_ALONE.match(text[m.end():]):
                found.append(("a value number", m.group(0)))
                break
    # One line per number: drop a hit whose words sit inside another hit ("4.6" inside "4.6 rating").
    found = [(label, " ".join(words.split())) for label, words in found]
    return [(label, words) for n, (label, words) in enumerate(found)
            if not any(words in other and (words != other or m < n) for m, (_, other) in enumerate(found) if m != n)]


# ---------------------------------------------------------------- ICP hard stops, AI names
def unanswered_hard_stops(rows):
    """Give each of the five hard stops a row of its own. Return (stop, listed_somewhere) for each one left without a row."""
    texts = [str(h.get("stop") or "").lower() for h in rows]
    row_of = {}  # row number -> hard stop number

    def assign(k, seen):
        for n, text in enumerate(texts):
            if n in seen or not re.search(HARD_STOPS[k][1], text):
                continue
            seen.add(n)
            if n not in row_of or assign(row_of[n], seen):
                row_of[n] = k
                return True
        return False

    left = [k for k in range(len(HARD_STOPS)) if not assign(k, set())]
    return [(HARD_STOPS[k][0], any(re.search(HARD_STOPS[k][1], t) for t in texts)) for k in left]


def split_names(value):
    """'Navi and Navi Plus' -> ['Navi', 'Navi Plus']."""
    parts = re.split(r"\s+and\s+|\s*[,/&+]\s*", str(value or ""))
    return [n for n in (_clean_name(x) for x in parts) if n]


def ai_names_outside_inventory(dossier):
    """Customer-facing AI the dossier names in a field code can read, but that sits in no channel's ai_inventory.

    The dossier has no field that lists AI names apart from ai_inventory itself. Code can read two places:
    a scorecard row whose layer is an assistant or a bot, and a name in quotes inside a channel name.
    AI named only in a sentence is still for the writers and the QA agent to catch.
    """
    listed = " | ".join(f"{a.get('name') or ''} | {a.get('platform') or ''}"
                        for ch in dossier.get("channels", []) for a in ch.get("ai_inventory") or [] if isinstance(a, dict))
    named = []
    for inc in dossier.get("incumbents", []):
        if AI_LAYER.search(str(inc.get("layer") or "")):
            for field in ("vendor", "product", "candidate_vendor"):
                named += [(n, f"scorecard row '{str(inc.get('layer'))[:24]}'") for n in split_names(inc.get(field))]
    for ch in dossier.get("channels", []):
        if ch.get("type") == "self_service" or AI_LAYER.search(str(ch.get("name") or "")):
            for q in re.findall(r"['‘“\"]([^'’”\"]{2,30})['’”\"]", str(ch.get("name") or "")):
                named.append((q.strip(), f"channel '{ch.get('id')}'"))
    out = []
    for name, where in named:
        if name and not _named_in(name, listed) and name not in [n for n, _ in out]:
            out.append((name, where))
    return out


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
    (r"decision_window/(from|to)$", "Write a quarter, like 2027-Q3. With basis 'unknown' both are null"),
    (r"decision_window/evidence$", "A dated decision window needs the cited source that states the term or the end-of-support date"),
    (r"(^|/)(stage|n)$", "A journey stage is a whole number from 1 to 7"),
    (r"paths/\d+/steps$", "A paper path has at most five steps. Merge the small ones"),
    (r"^do_not_say$", "Keep 3 to 12 lines, the ones about this account first"),
    (r"vs_sprinklr$", "List each of the seven criteria once, in order"),
    (r"vs_sprinklr/\d+$", "A versus-Sprinklr verdict needs a source. With no source the verdict is 'unknown'"),
    (r"volume$", "Give low, base, high and basis, or null"),
    (r"agents_fte$", "Give low, base, high and basis, or null"),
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


JSON_TYPES = {"object": dict, "array": list, "string": str, "boolean": bool, "null": type(None)}


def _fits_type(value, kinds):
    """True when a value has one of the JSON types a schema branch asks for. No type asked = any value fits."""
    if kinds is None:
        return True
    for kind in kinds if isinstance(kinds, list) else [kinds]:
        if kind in ("number", "integer"):
            if isinstance(value, (int, float)) and not isinstance(value, bool) and (kind == "number" or float(value).is_integer()):
                return True
        elif isinstance(value, JSON_TYPES.get(kind, ())):
            return True
    return False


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
    if rule in ("anyOf", "oneOf") and err.context:
        # Several shapes are allowed. Say what is wrong with the shape the value was written in, not all of them.
        fits = [n for n, branch in enumerate(want) if _fits_type(got, branch.get("type") if isinstance(branch, dict) else None)]
        inner = [e for e in err.context if e.relative_schema_path and e.relative_schema_path[0] in fits] or list(err.context)
        best = jsonschema.exceptions.best_match(inner)
        field = "/".join(str(x) for x in best.relative_path)
        return (f"{field}: " if field else "") + schema_message(best)
    if rule == "required":
        missing = [k for k in want if isinstance(got, dict) and k not in got]
        return f"'{missing[0]}' is a required property" if missing else err.message[:200]
    msg = err.message
    return msg if len(msg) <= 200 else f"{msg[:50]} … {msg[-130:]}"


DIGEST_TEXT_FIELDS = ("claim", "quote", "source_title", "source_url", "source_date", "how_checked", "verdict", "evidence_type")
CONFIDENCE_RANK = {"low": 0, "medium": 1, "high": 2}


def _same_text(value):
    """How a digest value reads once the merge has written it: empty and missing are the same thing."""
    if value in ("", None):
        return ""
    return value.encode("utf-8", errors="replace").decode("utf-8") if isinstance(value, str) else value


def digest_differences(dossier, folder):
    """Evidence integrity. A record copied from the digest must still say what the digest says.

    The digest (digest/evidence.jsonl beside the dossier) is written by code from the validators' results.
    An editor may hold a record back from the prospect, or lower its confidence. Nobody may reword a claim or a
    quote, change a source, a date, a check label or the evidence type, raise the confidence, or mark a record
    safer than the digest does.
    No digest folder: nothing to compare, so no finding. Records the digest does not hold are exempt.
    """
    path = Path(folder) / "digest" / "evidence.jsonl" if folder else None
    if not path or not path.is_file():
        return []
    found, digest = [], {}
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except (OSError, ValueError) as e:
        return [f"evidence digest: digest/evidence.jsonl cannot be read ({e}). Run engine/digest.py again"]
    for n, line in enumerate(lines, 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
            digest[row["id"]] = row
        except (ValueError, KeyError, TypeError):
            found.append(f"evidence digest: digest/evidence.jsonl line {n} is not an evidence record. Run engine/digest.py again")
    for e in dossier.get("evidence") or []:
        want = digest.get(e.get("id")) if isinstance(e, dict) else None
        if not want:
            continue
        for field in DIGEST_TEXT_FIELDS:
            if _same_text(e.get(field)) != _same_text(want.get(field)):
                found.append(f"evidence {e['id']}: {field} differs from the digest. Dossier says {_short(e.get(field), 60)}, "
                             f"the digest says {_short(want.get(field), 60)}. Evidence is copied by engine/merge_parts.py, never edited by hand")
        mine, theirs = CONFIDENCE_RANK.get(e.get("confidence")), CONFIDENCE_RANK.get(want.get("confidence"), 0)
        if mine is not None and mine > theirs:
            found.append(f"evidence {e['id']}: confidence differs from the digest. The dossier says {e.get('confidence')}, "
                         f"the digest says {want.get('confidence') or 'nothing'}. Confidence may be lowered, never raised")
        if e.get("prospect_safe") is True and want.get("prospect_safe") is not True:
            found.append(f"evidence {e['id']}: prospect_safe differs from the digest. The dossier marks it safe, the digest does not. "
                         f"A record may be held back, never made safer")
    return found


def validate(dossier, folder=None):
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
    if run > latest_run_date():
        E(f"meta.run_date {run.isoformat()} is after today, {date.today().isoformat()}. A run cannot be dated in the future. "
          f"Every freshness check counts from this date, so nothing else was checked")
        return errors, warnings, {}
    ev = {}
    for e in dossier["evidence"]:
        if e["id"] in ev:
            E(f"evidence: duplicate id {e['id']}")
        ev[e["id"]] = e

    # --- G5.1b integrity: a record copied from the digest still says what the digest says
    for problem in digest_differences(dossier, folder):
        E(problem)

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
        # A page is read on the run date, or a day or two later when a run is resumed. Never after today.
        got = e.get("retrieved_on")
        if got and (parse_date(got) is None or after_run(got, max(run, date.today()))):
            E(f"evidence {i}: retrieved_on {got} is not a real date on or before today")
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
    if any("ai_inventory" in ch for ch in dossier["channels"]):
        loose = ai_names_outside_inventory(dossier)
        if loose:
            W(f"ai_inventory: {len(loose)} named AI sit in no channel's ai_inventory "
              f"({', '.join(f'{n} in {where}' for n, where in loose[:4])}). Every customer-facing AI needs an entry")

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
    by_stage = {}
    for o in dossier["prospect_view"]["observations"]:
        if not 1 <= o["stage"] <= 7:
            E(f"prospect_view observation '{o['title'][:30]}': stage {o['stage']} must be 1 to 7")
        by_stage.setdefault(o["stage"], []).append(o["title"][:30])
    for stage, titles in sorted(by_stage.items()):
        if len(titles) > 1:  # the infographic has one column per stage, with room for one card
            E(f"prospect_view.observations: stage {stage} holds {len(titles)} observations ('{titles[0]}', '{titles[1]}'). "
              f"The page has room for one per stage. Merge them, or move one to the stage it also touches")

    # --- G5.4b incumbent scorecard: grades, timing and naming
    unscored = []
    # An older dossier has no scorecard fields on any row. Only then may a row be 'confirmed' with no grade.
    older_dossier = not any(k in inc for inc in dossier["incumbents"] for k in SCORECARD_FIELDS)
    for inc in dossier["incumbents"]:
        label = f"incumbent '{inc['layer'][:32]}'"
        grade, in_house = inc.get("evidence_grade"), _is_in_house(inc)
        names = incumbent_names(inc)
        if inc["status"] == "in-house" and not in_house and names:
            W(f"{label}: status 'in-house' but the vendor is '{names[0]}'. It is checked like any other vendor. "
              f"Write vendor 'In-house' only when the brand built the tool itself")
        if any(k not in inc for k in SCORECARD_FIELDS):
            unscored.append(inc["layer"][:24])
        if names and not inc["evidence"]:
            E(f"{label}: names a tool but cites no evidence")
        elif not inc["evidence"]:
            W(f"{label}: no evidence")
        if inc["status"] == "confirmed" and grade != "A" and (grade or not older_dossier):
            E(f"{label}: status 'confirmed' needs evidence grade A, not {grade or 'none'}. Use 'likely' or 'possible'")
        if inc.get("say_rule") == "may_name" and grade not in ("A", "B"):
            E(f"{label}: say_rule 'may_name' needs evidence grade A or B, not {grade or 'none'}. Use 'ask_only'")
        cited = list(inc["evidence"]) + list((inc.get("since") or {}).get("evidence") or [])
        # A review or a vendor notice is about the TOOL. It never says who uses it, so it cannot prove use here.
        about_tool = [r for r in cited if ev.get(r, {}).get("about") == "tool"]
        cited = [r for r in cited if r not in about_tool]
        text = " ".join(_evidence_text(ev[r]) for r in cited if r in ev)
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
            if inc["status"] == "confirmed" or inc.get("say_rule") == "may_name":
                E(f"{label}: grade A needs one dated, confirmed, fresh source. Use grade C, 'possible' and 'ask_only'")
            else:
                W(f"{label}: grade A but no dated, confirmed source in its evidence")
        # A tool cannot be in use from a date that has not come, or last seen in the future.
        since_date = (inc.get("since") or {}).get("date")
        if since_date and after_run(since_date, run):
            E(f"{label}: since.date {since_date} is after the run date {run.isoformat()}")
        if inc.get("last_seen") and after_run(inc["last_seen"], run):
            E(f"{label}: last_seen {inc['last_seen']} is after the run date {run.isoformat()}")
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
                elif grade not in ("A", "B"):
                    E(f"{label}: a dated decision window needs evidence grade A or B, not {grade or 'none'}. "
                      f"A tool we are not sure of has no window. Use basis 'unknown'")
                win_refs = [r for r in dw.get("evidence") or [] if r in ev]
                guess = ASSUMED_TERM.search(dw.get("arithmetic") or "")
                guess_in = "its arithmetic"
                for r in win_refs:
                    for sentence in sentences(_evidence_text(ev[r])) if not guess else []:
                        if TERM_TOPIC.search(sentence) and ASSUMED_TERM.search(sentence):
                            guess, guess_in = ASSUMED_TERM.search(sentence), f"evidence {r}"
                            break
                if guess:
                    E(f"{label}: decision window assumes a term ('{guess.group(0)}' in {guess_in}). "
                      f"Only a stated term or a vendor end-of-support date gives a window. Use basis 'unknown'")
                elif not dw.get("arithmetic"):
                    W(f"{label}: decision window shows no arithmetic")
                # The cited source must be about this row's tool, and must say what the window is built on.
                tools = incumbent_names(inc, own_tools=True)
                phrases = [p for n in tools for p in name_phrases(n, set())]
                off = [r for r in win_refs if not any(_named_in(p, _evidence_text(ev[r])) for p in phrases)]
                if win_refs and not tools:
                    E(f"{label}: a dated decision window needs a named tool. Use basis 'unknown'")
                elif off:
                    E(f"{label}: decision window cites {', '.join(off[:3])}, which does not name '{tools[0]}'. "
                      f"Cite the source that states the term or the end-of-support date for this tool")
                elif win_refs and basis == "stated_term" and not any(TERM_STATED.search(_evidence_text(ev[r])) for r in win_refs):
                    E(f"{label}: decision window basis 'stated_term' but no cited source states a term or an end date "
                      f"({', '.join(win_refs[:3])}). The source must say it of the deal: 'a five-year contract', "
                      f"'agreement for three years', 'runs until March 2028'. Use basis 'unknown'")
                elif win_refs and basis == "vendor_end_of_support" and not any(
                        SUPPORT_END_STATED.search(_evidence_text(ev[r])) and YEAR.search(_evidence_text(ev[r])) for r in win_refs):
                    E(f"{label}: decision window basis 'vendor_end_of_support' but no cited source gives an end-of-support date "
                      f"({', '.join(win_refs[:3])}). The source must say 'end of support', 'support ends', 'retire', 'sunset' "
                      f"or 'discontinue', with a year. Use basis 'unknown'")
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
        for k, line in enumerate(row.get("know_only") or [], 1):
            if len(str(line).split()) > 22:
                long_board.append(f"row {n} know_only {k} {len(str(line).split())}/22")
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
    for stop, listed in unanswered_hard_stops(icp["hard_stops"]):
        if listed:
            E(f"icp: hard stop not listed in a row of its own: '{stop}'. All five must be answered, one row each")
        else:
            E(f"icp: hard stop not listed: '{stop}'. All five must be answered, one row each")
    no_status = 0
    for h in icp["hard_stops"]:
        status, name = h.get("status"), str(h.get("stop") or "")[:48]
        if status is None:
            no_status += 1
        elif (status == "triggered") != bool(h["triggered"]):
            E(f"icp: hard stop '{name}' has status '{status}' but triggered is {str(h['triggered']).lower()}. The two must agree")
        said = CHECK_NOT_RUN.search(str(h.get("note") or ""))
        if status == "clear" and said:
            E(f"icp: hard stop '{name}' is marked clear, but its note says '{' '.join(said.group(0).split())}'. "
              f"Clear means a check was run. Write status not_checked")
    if no_status:
        W(f"icp: {no_status} of {len(icp['hard_stops'])} hard stops carry no status, so the page prints 'You check' for them. "
          f"Write clear, triggered or not_checked")
    if any(h["triggered"] or h.get("status") == "triggered" for h in icp["hard_stops"]):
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
    # The agent estimate scales the quality lever. Keep it near what the contact volume implies.
    fte, worst = bc.get("agents_fte") or {}, None
    for s in value_model.SCENARIOS:
        given, implied = fte.get(s), sc[s].get("agents_implied") or 0
        if value_model.is_number(given) and given > 0 and implied > 0 and (worst is None or given / implied > worst[0]):
            worst = (given / implied, s, given, implied)
    if worst and worst[0] > AGENTS_WARN_X:
        ratio, s, given, implied = worst
        text = (f"business_case.agents_fte: the {s} case says {given:,.0f} agents. The contact volume implies about {implied:,.0f} "
                f"({result['contacts_per_agent_per_year']:,.0f} contacts per agent a year). That is {ratio:.1f} times as many")
        if ratio > AGENTS_FAIL_X:
            E(f"{text}. Above {AGENTS_FAIL_X} times fails. Correct it, or set agents_fte to null")
        else:
            W(f"{text}. Above {AGENTS_WARN_X} times needs a reason. Check the estimate")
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
    caption = str(bc.get("kpis_caption") or "").strip()  # the line under the measures table. The prospect reads it
    if caption:
        prospect_texts.append(("business_case.kpis_caption", caption))
    # The infographic prints a source line for each record the prospect view cites: its title, or its claim when untitled.
    printed = set()
    for _, refs in walk_evidence_refs(pv, "prospect_view"):
        for r in refs:
            if r in ev and r not in printed:
                printed.add(r)
                prospect_texts.append((f"prospect_view source {r}", ev[r].get("source_title") or ev[r].get("claim") or ""))
    outreach_texts = [("outreach.positioning", dossier["outreach"]["positioning"])]
    people_text = {}  # path -> the same text with the addressee's name taken out of the greeting line
    for seq in dossier["outreach"]["sequences"]:
        sent_to = {str(x).strip().lower() for x in seq.get("for_contacts") or []}
        addressed = [n for n in names if n.strip().lower() in sent_to] or names
        for st in seq["steps"]:
            where = f"outreach '{seq['persona']}' day {st['day']} {st['channel']}"
            if st.get("subject"):
                outreach_texts.append((f"{where} subject", st["subject"]))
            outreach_texts.append((where, st["body"]))
            people_text[where] = without_greeting_names(st["body"], addressed)
    opener_texts = [(f"contact {c['name']} opener", c["opener"]) for c in dossier["contacts"]]
    opener_owner = {f"contact {c['name']} opener": c["name"] for c in dossier["contacts"]}
    # What the SDR says out loud: the question for each tool row, and the answer to each objection.
    spoken_texts, ask_rule = [], {}
    for inc in dossier["incumbents"]:
        if str(inc.get("ask_line") or "").strip():
            path = f"incumbent '{inc['layer'][:32]}' ask_line"
            spoken_texts.append((path, inc["ask_line"]))
            ask_rule[path] = (inc.get("say_rule"), {p.lower() for n in incumbent_names(inc) for p in name_phrases(n, set())})
    for n, o in enumerate(dossier.get("objections") or [], 1):
        if str(o.get("response") or "").strip():
            spoken_texts.append((f"objection {n} response", o["response"]))

    channel_words = set()
    for ch in dossier["channels"]:
        channel_words.add(ch["name"].lower())
        channel_words.update(w.strip("'\",.()").lower() for w in ch["name"].split())
    vendor_phrases = {}  # phrase -> True when a row with say_rule 'may_name' carries it
    for inc in dossier["incumbents"]:
        for name in incumbent_names(inc):
            for phrase in name_phrases(name, channel_words):
                vendor_phrases[phrase] = vendor_phrases.get(phrase, False) or inc.get("say_rule") == "may_name"
    # Every word of every contact name: family name first, both halves of a double surname, the first name too.
    brand_words = {w.strip("'\",.()&").lower() for w in str(dossier["meta"].get("account") or "").split()}
    people_phrases = [(n, *row) for n in names for row in person_patterns(n, brand_words)]
    # Words that are also a place or a channel here: "in Victoria" is the market, not Victoria Tan.
    place_words = {w.lower() for w in re.findall(r"[^\W\d_]{2,}", str(dossier["meta"].get("region") or ""))}
    place_words |= {w for w in channel_words if w.isalpha()}
    for ch in dossier["channels"]:
        place_words |= {w.lower() for w in re.findall(r"[^\W\d_]{2,}", str(ch.get("market") or ""))}

    def own_words(name):
        return {w.lower() for w in re.findall(r"[^\W\d_][\w'’]*", str(name or ""))}
    numbers = score_numbers(dossier, indexes(dossier), result)
    seen = set()

    def once(msg, tell=E):
        if msg not in seen:
            seen.add(msg)
            tell(msg)

    message_paths = {p for p, _ in outreach_texts + opener_texts}
    spoken_paths = {p for p, _ in spoken_texts}
    for path, text in prospect_texts + outreach_texts + opener_texts + spoken_texts:
        is_prospect = path.startswith(("prospect_view", "business_case"))
        where = path if not is_prospect else path if path.startswith("prospect_view source") \
            else "prospect_view" if path.startswith("prospect_view") else "business_case.kpis"
        for phrase, may_name in vendor_phrases.items():
            if _phrase_re(phrase).search(text):
                if is_prospect:
                    once(f"{where}: names incumbent '{phrase}'. Vendor names never appear in prospect content")
                elif path in ask_rule and phrase.lower() in ask_rule[path][1]:
                    # the question about a tool may name that tool only when its own row says so
                    if ask_rule[path][0] != "may_name":
                        once(f"{where}: names '{phrase}', but this row's say_rule is '{ask_rule[path][0] or 'not set'}'. "
                             f"Ask an open question that does not name the tool")
                elif not may_name:
                    once(f"{where}: names incumbent '{phrase}'. Its say_rule is not 'may_name'")
        # An opener is said to its own contact, so it may use that name. It may not name any other contact.
        owner = opener_owner.get(path)
        mine = own_words(owner) if owner else set()
        for contact, label, rx, soft in people_phrases:
            if owner and (contact == owner or label.lower() in mine or own_words(label) <= mine):
                continue
            why_soft = ("part of the account's name" if label.lower() in brand_words else "an everyday word") if soft else ""
            hit = name_hit(label, rx, why_soft and f"'{label}' is also {why_soft}", people_text.get(path, text), own_words(contact), place_words)
            if hit is None:
                continue
            if hit[0]:
                once(f"{where}: may name a contact ({hit[1]}). Check it is not the person", W)
            elif owner:
                once(f"{where}: names another contact ({label}). An opener may name only the person it is said to")
            elif path in spoken_paths:
                once(f"{where}: names a contact ({label}). A line the SDR says to anyone must not name a person")
            else:
                once(f"{where}: names a contact ({label}). People never appear in prospect content or message text. "
                     f"A message may use a name only to greet the person it is sent to")
        for label in timing_words(text):
            once(f"{where}: says '{label}'. Contract timing is internal. Ask, never state. {TIMING_HELP}")
        if path in spoken_paths:
            continue  # a spoken line is checked for names and timing. Numbers are checked in what is sent
        hits = quoted_scores(text, numbers)
        money = money_in(text) if path in message_paths else ""
        if money and not any(money in words or words in money for _, words in hits):
            hits.append(("a money figure", money))
        if hits:
            shown = "; ".join(f"{label} ('{words[:40]}')" for label, words in hits[:3])
            once(f"{where}: quotes {shown}. Ratings, review counts, index scores, value numbers and money figures are internal. "
                 f"Say it in words, never as a number")
    for bad in ("fail", "fails", "failed", "failure", "terrible", "worst", "broken", "poor", "bad"):
        if re.search(rf"\b{bad}\b", pv_text):
            W(f"prospect_view: contains '{bad}'. Phrase gaps as opportunities")
    crisp = [("prospect_view", pv, True), ("outreach", dossier["outreach"], True),
             ("contacts", dossier["contacts"], False), ("entry_points", dossier["entry_points"], False),
             ("journey", dossier["journey"], False), ("gap_map", dossier["gap_map"], False),
             ("business_case.kpis_caption", caption, True)]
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
    # The SDR opens with the person's own opener, then sends the Day 1 text. LinkedIn cuts a connection note that is too long.
    for note in linkedin_first_notes(dossier):
        where = f"outreach '{note['persona']}' day {note['day']} linkedin, to {note['name']}"
        if note["chars"] > NOTE_MAX:
            E(f"{where}: opener plus note is {note['chars']} characters. A LinkedIn connection note allows {NOTE_MAX}. "
              f"Shorten the note or the opener")
        elif note["chars"] > NOTE_FREE:
            W(f"{where}: opener plus note is {note['chars']} characters. A free LinkedIn account allows {NOTE_FREE}")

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

    # --- first-hand sight: nobody may say we saw or tried the service unless a person ran a live test
    if not any(e.get("how_checked") == "live_test" for e in dossier["evidence"]):
        for path, text in outreach_texts + opener_texts + list(walk_strings(pv, "prospect_view")):
            # one line each: a match may span a line break in the message
            said = list(dict.fromkeys(" ".join(h.group(0).split()) for h in FIRST_HAND_CLAIM.finditer(text)))
            if said:
                where = "prospect_view" if path.startswith("prospect_view") else path
                quoted = ", ".join(f"'{x}'" for x in said)
                once(f"{where}: says {quoted}, which claims we saw the service first hand. No live test is on record. "
                     f"Say 'built from public sources' instead")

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


def stop(message):
    """One plain line, then exit 1."""
    print(message)
    sys.exit(1)


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    path = Path(sys.argv[1])
    # One plain line and exit 1 for anything that cannot be read. Never a traceback.
    try:
        dossier = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        stop(f"FAIL  cannot read {path}: no such file")
    except IsADirectoryError:
        stop(f"FAIL  cannot read {path}: it is a folder. Give the path of dossier.json")
    except UnicodeDecodeError:
        stop(f"FAIL  cannot read {path}: the file is not UTF-8 text")
    except json.JSONDecodeError as e:
        stop(f"FAIL  dossier is not valid JSON: {e}")
    except OSError as e:
        stop(f"FAIL  cannot read {path}: {e.strerror or e}")
    try:
        errors, warnings, stats = validate(dossier, path.parent)
    except Exception as e:  # a bug in a rule must still fail closed, in one line
        tb = e.__traceback__
        while tb.tb_next:
            tb = tb.tb_next
        stop(f"FAIL  the validator stopped on this dossier: {type(e).__name__}: {e} "
             f"(engine/{Path(tb.tb_frame.f_code.co_filename).name} line {tb.tb_lineno}). Nothing was checked. Report this")
    report = {"dossier": str(path), "passed": not errors, "errors": errors, "warnings": warnings, "stats": stats}
    try:
        (path.parent / "validation_report.json").write_text(json.dumps(report, indent=1))
    except OSError as e:
        print(f"warn  could not write validation_report.json: {e.strerror or e}")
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
