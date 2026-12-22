#!/usr/bin/env python3
"""Build the SDR pack from a validated dossier.

Usage: python3 engine/build.py accounts/<slug>/dossier.json [--force] [--no-pdf]

Outputs in accounts/<slug>/out/:
  sdr-brief.html / .pdf            internal, step-by-step brief for the SDR
  prospect-infographic.html / .pdf  outside-in view to send to the prospect
  outreach-kit.md                   copy-and-paste messages
  build_report.json                 dossier fingerprint, and whether validation and layout passed

Old outputs are deleted first. PDFs are written only when the layout gate passes.
A dossier under accounts/_sample is always built without brand assets.
"""
import base64
import hashlib
import itertools
import json
import math
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import validate as gates  # noqa: E402
import value_model as vm  # noqa: E402

EXP = [("access", "Access"), ("speed", "Speed"), ("resolution", "Resolution"), ("continuity", "Continuity"), ("personal", "Personal")]
AI = [("self_service_ai", "Self-service AI"), ("agent_assist", "Agent assist"), ("smart_routing", "Smart routing"),
      ("insight_quality", "Insight & quality"), ("trust_control", "Trust & control")]
EXP_LEVELS = ["Fragmented", "Functional", "Connected", "Orchestrated", "Predictive"]
GLOSSARY = [("ICP", "how well the account fits us, out of 100"), ("Tier A", "go now"), ("Buying centre", "a department with a say in the purchase"),
            ("Incumbent", "the tool or vendor they use today"), ("Break point", "a moment where the customer journey goes wrong"),
            ("Outside-in", "built from public information only"), ("Multi-thread", "talk to more than one person"),
            ("AE", "the account executive who owns the deal"), ("CRM", "our own customer database"),
            ("Decision window", "our estimate of when they may review a tool"),
            ("Paper path", "a customer's steps, as public pages describe them")]
MIN_COVERAGE = 0.35       # below this share of visible scores, the portal shows "Early read", not a number
PROSPECT_COVERAGE = 0.60  # the prospect page prints an index only above this share, and only on prospect-safe cells
AI_LEVELS = ["No AI", "Rule-based", "Assisted", "Generative", "Agentic", "Autonomous"]
CHANNEL_TYPE_LABEL = {"voice": "Voice", "chat": "Chat", "messaging": "Messaging", "email": "Email / form", "social": "Social",
                      "self_service": "Self-service", "in_person": "In person"}
ROLE_ORDER = {"economic buyer": 0, "champion": 1, "technical evaluator": 2, "user leader": 3, "influencer": 4, "blocker": 5}

# The ten questions every channel card answers. (id, short label, the full question)
QUESTIONS = [
    ("get_in", "Getting in", "How does a customer get into this channel?"),
    ("first_contact", "First contact", "What meets them first?"),
    ("identity_step", "Identity check", "Where and how are they asked to prove who they are?"),
    ("time_to_answer", "Time to answer", "How long to a useful answer?"),
    ("finishes_here", "Finishes here", "Which common requests can be finished in this channel?"),
    ("sent_elsewhere", "Sent elsewhere", "Which requests are sent to another channel?"),
    ("reach_person", "Reach a person", "How does a customer reach a person from here?"),
    ("context_carries", "Context carries", "Does what they already said carry over?"),
    ("afterwards", "Afterwards", "What do they get afterwards?"),
    ("public_failures", "Public failures", "What goes wrong here in public view?"),
]
Q_BASIS = {"observed": "Observed", "disclosed": "Disclosed", "customer_reported": "Reported", "inferred": "Inferred", "unknown": "Not known"}
Q_BASIS_GLOSS = [("Observed", "seen on a public page or in a live test"), ("Disclosed", "the brand said it"), ("Reported", "customers said it in public"),
                 ("Inferred", "our reading, not proof"), ("Not known", "the row says how to find out")]  # keep short: this legend must stay on one line
CELL_BASIS = {"observed": "observed", "disclosed": "disclosed", "inferred": "inferred"}

# The incumbent scorecard. (criterion id, short label, what it means)
CRITERIA = [
    ("one_desk", "One desk", "voice, digital and social in one agent desk"),
    ("ai_self_service", "AI self-service", "AI that finishes customer requests"),
    ("agent_assist", "Agent assist", "AI that helps the agent during a contact"),
    ("quality_analytics", "Quality and insight", "quality and insight on every conversation"),
    ("social_messaging", "Social and messaging", "service on social and messaging channels"),
    ("ai_governance", "AI governance", "testing and control of AI"),
    ("speed_to_change", "Speed to change", "change without code"),
]
VERDICT = {"sprinklr_ahead": ("+", "ahead", "Sprinklr ahead"), "level": ("=", "level", "Level"),
           "incumbent_ahead": ("–", "behind", "Their tool ahead"), "unknown": ("?", "unk", "Not known")}
PLAY = {"displace": ("Displace", "aim to replace it"), "sit_beside": ("Sit beside", "work alongside it"),
        "nurture": ("Nurture", "stay close, no pitch yet"), "leave_alone": ("Leave alone", "not our fight")}
PLAY_RANK = {"displace": 0, "sit_beside": 1, "nurture": 2, "leave_alone": 9}
SAY = {"may_name": "You may name it", "ask_only": "Ask. Do not name it", "never_raise": "Never raise it"}
GRADES = [("A", "the brand or the vendor said so, dated, in the last 24 months"), ("B", "a credible third party said so, dated"),
          ("C", "job adverts, staff profiles or a technology database"), ("D", "one weak or old signal")]
SINCE_KIND = {"signed": "Signed", "went_live": "Live since", "first_seen": "First seen"}
WINDOW_BASIS = {"stated_term": "Stated term", "vendor_end_of_support": "End of support"}
EVIDENCE_RANK = {"first_hand": 0, "disclosed": 1, "third_party": 2, "inferred": 3}
EVIDENCE_LABEL = {"first_hand": "first hand", "disclosed": "disclosed", "third_party": "third party", "inferred": "inferred"}
HOW_CHECKED = [("page", "Page read", "A validator opened the source page"), ("two_sources", "Two sources", "Confirmed by a second, separate source"),
               ("live_test", "Live test", "Seen by the SDR as a customer"), ("summary", "Summary only", "Only a search summary was seen. Internal use"),
               ("not_checked", "Not checked", "No validator looked. Internal use")]
HOW_LABEL = {k: label for k, label, _ in HOW_CHECKED}
LINK_STRENGTH = {"direct": ("works", "Direct"), "plausible": ("friction", "Plausible"), "none_found": ("unknown", "None found")}
SDR_USE = {"say": ("Say", "you may say this link"), "ask": ("Ask", "ask about it, do not state it"), "know_only": ("Know only", "background, do not raise it")}
READ = {"page": "page read", "uploaded": "uploaded document", "summary": "summary only"}
# How well a row is checked, weakest first, in the words the board page prints.
HOW_WEAKEST = ("not_checked", "summary", "two_sources", "page", "live_test")
HOW_PLAIN = {"not_checked": "not checked", "summary": "summary only", "two_sources": "two sources", "page": "page read", "live_test": "live test"}
# A paper-path step keeps its own tag only when someone opened the page or ran the test. Otherwise the tag says how it was read.
PATH_BASIS = {"help_page": "Help page", "customer_reported": "Customers say", "live_test": "Live test"}
PATH_HOW = {"summary": "Summary", "not_checked": "Not checked", "two_sources": "Two sources"}
PATH_GLOSS = {"Help page": "the brand's own guide", "Customers say": "public reviews or posts", "Live test": "seen by an SDR as a customer",
              "Summary": "a search summary, page not opened", "Not checked": "no validator checked it", "Two sources": "two sources agree, page not opened"}
HARD_STOP_STATE = {"clear": ("good-ink", "✓ Clear"), "triggered": ("crit-ink", "✕ Triggered"), "not_checked": ("warn-ink", "You check")}
PAGE_MARK = re.compile(r'<[a-z]+\b[^<>]*\bdata-ref="([a-z]+)"')  # a mark in the brief template: page 2 prints the page it lands on
DAY_ONE_ATTACH = re.compile(r"\battach\w*|\benclos\w*|\binfographic\b", re.I)  # a Day 1 message that says the infographic comes with it
NOT_ATTACHED = re.compile(r"\b(?:not|no|nothing|never|without)\b|n['’]t\b", re.I)  # "I have not attached anything" attaches nothing
# What a second colleague gets. Page 2, the outreach pages and the kit all print these words.
COLLEAGUE_RULE = ("A second colleague in the same sequence gets their own opener and the ask only. "
                  "One in another sequence gets that sequence's messages.")
CHANNEL_WORD = {"email": "email", "linkedin": "LinkedIn", "call": "call", "event": "event"}
WHO_CAN_RUN = {"anyone_anywhere": "Anyone, anywhere", "in_country": "Someone in the country", "real_customer": "Real customers only"}
SIGNAL_KIND = {"regulator": "Regulator", "ombudsman": "Ombudsman", "news": "News", "status_page": "Status page"}
PLACEHOLDER_VENDORS = {"", "not public", "unknown", "none", "not disclosed", "undisclosed", "not known", "n/a", "na", "tbc"}
ASSISTED_LABEL = re.compile(r"\bassisted contacts\b", re.I)  # the cover fact that must match the value model's own total
CARD_BUDGET = 548  # px a channel card may take when two share a page. 563px is the real room
PAIR_WIDTH = 1162  # px two channel cards share on one page
CHIP_PX = {"observed": 64, "disclosed": 67, "customer_reported": 63, "inferred": 66, "unknown": 76}  # width of each basis chip on a channel card
CARD_SPLITS = ((50, 50), (54, 46), (46, 54), (58, 42), (42, 58))  # how two cards may share the width, in percent. Even first
# Width of each character in em, measured in Inter, the fallback font. Proxima Nova, the brand font, is narrower, so estimates stay safe.
CHAR_EM = {ch: em for em, group in (
    (0.24, "ijl"), (0.27, " ,.:;I’‘'"), (0.30, "!·t"), (0.33, "f|\\`"), (0.39, "/()[]r{}"), (0.47, "“”\"_^"), (0.53, "s?–"),
    (0.56, "kxzvy"), (0.58, "JLceé"), (0.60, "FhnuEo"), (0.61, "abdgpq"), (0.65, "#Z$&PRS0123456789*+-<=>BT~"), (0.68, "KXY"),
    (0.71, "AVD"), (0.75, "CHUGNOQ"), (0.82, "w"), (0.88, "m…"), (0.90, "M"), (0.98, "@%"), (1.01, "W—")) for ch in group}
WRAP_SAFETY = 1.015  # text is taken to be this much wider than measured, so a line count is never too low
DETAIL_BUDGET = 564  # px a detail card on the incumbent detail page may take. 578px is the real room
WIDE_COLUMN = 558  # px width of each column of a full-page channel card
HALF_HEAD = 40  # px more that a card's head takes when the card starts in half a page: its figures sit under its name
WIDE_BUDGET = 462  # px each column of a full-page channel card may take. 478px is the real room
CHANNEL_TABLE_ROOM = 462  # px the rows of the channels table may take on one page. 487px is the real room under a two-line note
BOARD_ROOM = 490  # px the board rows, and the priorities strip under them, may take on one page. 495px is the real room
PATH_ROOM = 528  # px the paper paths on one page may take. 535px is the real room
PATH_SCALES = (1.35, 1.25, 1.15, 1.07, 1.0)  # paper paths print in larger type when the page has room
PEOPLE_ROOM = 532  # px the buying centres, and the second-wave table under them, may take on one page. 546px is the real room
DISCOVERY_ROOM = 528  # px the discovery questions, and the tool questions under them, may take on one page. 546px is the real room
WHY_ROOM = 572  # px a column of the why-now page may take. 580px is the real room
WHY_SCALES = (1.4, 1.3, 1.2, 1.1, 1.0)  # the second why-now page prints in larger type when it has room
ENTRY_ROOM = 540  # px the Entry points table may take. 557px is the real room
ENTRY_SCALES = (1.3, 1.25, 1.2, 1.15, 1.1, 1.05, 1.0)  # the Entry points table prints in larger type when the page has room
CONTACT_ROOM = 568  # px the contact cards may take on one page. 580px is the real room
CONTACT_SCALES = (1.4, 1.3, 1.2, 1.1, 1.0, 0.96, 0.92)  # contact cards print larger when the page has room, a little smaller to save a page
OUTREACH_ROOM = 492  # px the messages of a sequence, and the opener table under them, may take. 508px is the real room under a three-line note
OUTREACH_SCALES = (1.3, 1.2, 1.1, 1.0)  # message cards print in larger type when their page has room
OUTREACH_NOTE_LINE = 19  # px each line of the note under an outreach headline takes from that room
VOC_ROOM = 528  # px the ratings, and the themes or the side column under them, may take on the customer page. 546px is the real room
VALIDATION_ROOM = 554  # px the gates, the warnings and the model table may take on the validation page. 558px is the real room
SIDE_ROOM = 560  # px a side column may take on a page with a one-line headline. 569px is the real room
# Validation page: which kind of job ran on which model, in plain words. No agent codes on the page.
MODEL_TIERS = (("opus", "Strongest model"), ("inherit", "The run's own model"), ("sonnet", "Mid model"), ("haiku", "Small model"))
JOB_KINDS = {"R": "Research", "C": "Channel deep-dives", "V": "Checks", "D": "Joining facts to their checks", "S": "Writing",
             "B": "Page build", "Q": "Quality checks", "F": "Final edit"}
JOB_TOPICS = {"R1": "company and board", "R2": "people", "R3a": "tools", "R3b": "tools", "R3c": "tools", "R3j": "incumbent scorecard",
              "R4": "volumes", "R5": "customer voice", "R6": "paper paths", "R7": "AI", "R8": "why now", "R9": "hooks",
              "V1": "company facts", "V2": "tools and AI", "V3": "people", "V4": "fit score", "V5": "red team", "V6": "catch-up",
              "S1a": "account and people", "S1b": "experience", "S1c": "outreach",
              "Q1": "completeness", "Q2": "plain English", "Q3": "prospect read"}
AGENT_CODE = re.compile(r"\b[RCVDSBQF]\d{1,2}[a-z]?(?!\w|-?\s*\d)-?")  # V1, R3j, the S1c of S1c-outreach. Not "Q3 2026", not evidence R3-03
OUTPUT_FILES = ("sdr-brief.html", "sdr-brief.pdf", "prospect-infographic.html", "prospect-infographic.pdf", "outreach-kit.md", "build_report.json")


def chunks(seq, n):
    seq = list(seq)
    return [seq[i:i + n] for i in range(0, len(seq), n)] or [[]]


def lines(text, per_line):
    """Rough count of printed lines for a text at a given number of characters per line."""
    return max(1, math.ceil(len(str(text or "")) / per_line))


def text_px(text, size, bold=False):
    """Estimated width in px of one line of text at a font size."""
    return sum(CHAR_EM.get(ch, 0.62) for ch in str(text)) * size * (1.05 if bold else 1.0) * WRAP_SAFETY


def wrap_lines(chunks, width, size):
    """How many lines a run of text takes in a box `width` px wide. Words are placed one by one, as a browser does.

    chunks is a string, or a list of (text, style). Styles: "b" bold, "nowrap" one unbreakable piece of small print,
    "pill" a label in a pill, "name" a name in larger bold type.
    """
    if isinstance(chunks, str):
        chunks = [(chunks, "")]
    words = []
    for text, style in chunks:
        text = str(text or "").strip()
        if not text:
            continue
        if style == "nowrap":
            words.append(text_px(text, size * 0.93))
        elif style == "pill":
            words.append(text_px(text, 9.5, True) + 18)
        elif style == "name":
            words += [text_px(w, size * 1.19, True) for w in text.split()]
        else:
            words += [text_px(w, size, style == "b") for w in text.split()]
    space = text_px(" ", size)
    count, used = (1 if words else 0), 0.0
    for w in words:
        if used and used + space + w > width:
            count += 1
            used = 0.0
        if w > width:  # one word wider than the box breaks inside itself
            count += int(w // width)
            w = w % width
        used += (space if used else 0) + w
    return count


def paginate(items, weight, budget):
    """Split rows into pages by estimated height. Pages are balanced, so no page is left with one or two stray rows."""
    items = list(items)
    if not items:
        return []
    w = [weight(i) for i in items]
    pages, cur = 1, 0
    for x in w:
        if cur and cur + x > budget:
            pages, cur = pages + 1, 0
        cur += x
    target = sum(w) / pages
    out, page, cur = [], [], 0
    for item, x in zip(items, w):
        left = pages - len(out)
        if page and (cur + x > budget or (left > 1 and cur + x / 2 > target)):
            out.append(page)
            page, cur = [], 0
        page.append(item)
        cur += x
    out.append(page)
    return out


def paginate_tail(items, weight, budget, tail=0):
    """Split rows into as few pages as hold them. The last page also holds a block of `tail` px.

    Among the splits that fit, the fullest page is kept as light as it can be, and an earlier page takes the extra row.
    So five rows that do not fit one page split 3 + 2, never 2 + 3. For short lists only: it tries every split.
    """
    items = list(items)
    n = len(items)
    if not n:
        return []
    w = [weight(i) for i in items]
    for k in range(1, n + 1):
        best = None
        for cuts in itertools.combinations(range(1, n), k - 1):
            bounds = [0, *cuts, n]
            loads = [sum(w[a:b]) for a, b in zip(bounds, bounds[1:])]
            loads[-1] += tail
            if max(loads) > budget:
                continue
            key = (max(loads), [a - b for a, b in zip(bounds, bounds[1:])])
            if best is None or key < best[0]:
                best = (key, bounds)
        if best:
            return [items[a:b] for a, b in zip(best[1], best[1][1:])]
    return [[i] for i in items]  # a row taller than a page: one to a page, and the layout gate names it


def channel_phrase(channels):
    """The one way this brief counts channels: '7 service channels, plus the help centre and search'.

    A row marked exclude_from_index is not a sized channel, so it is named after the count, never inside it.
    Two or more such rows are named in a note under the headline, to keep the headline short.
    """
    main = [c for c in channels if not c.get("exclude_from_index")]
    extra = [str(c.get("name") or "").strip() for c in channels if c.get("exclude_from_index")]
    text = f"{len(main)} service channel{'' if len(main) == 1 else 's'}"
    if len(extra) == 1 and extra[0]:
        first = extra[0].split()[0]
        name = extra[0] if first.isupper() and len(first) > 1 else extra[0][0].lower() + extra[0][1:]
        text += f", plus {'' if name.lower().startswith('the ') else 'the '}{name}"
    return {"text": text, "n": len(main), "extra": extra}


def channel_row_height(ch):
    """Estimated px height of one row of the channels table. Columns: 247, 190, 317 and 422 px wide, less 8px of padding."""
    under = " · ".join(str(x) for x in (ch.get("type_label"), ch.get("market"), ch.get("hours")) if x)
    return 14 + max(15.2 + min(wrap_lines(under, 239, 9.5), 2) * 13.3, 15.2 + 13.3,
                    wrap_lines(ch.get("strengths"), 309, 10.8) * 15.2, wrap_lines(ch.get("headline_gap"), 413, 10.8) * 15.2)


# What a priority 2 or 3 contact waits for. They are never in a wave of first messages.
LATER_RULES = {2: "After a first reply, or in week two", 3: "Know the name. Do not contact cold"}


def send_plans(sequences, contacts):
    """One send plan for the whole account, shared out to its sequences.

    Returns (one plan per sequence, who goes on day 1, {name: ("wave", working days to wait) or ("later", priority)}).

    Day 1 is one priority-1 person per team, counted across every sequence: two colleagues in two sequences are still
    two colleagues. Each later priority-1 colleague in that team waits 3 more working days. A priority 2 or 3 contact is
    never in a wave. They carry their own rule. A name that is not a contact is treated as priority 1 in a team of its own.
    A plan is {"waves": [{"wait": working days after day 1, "names": [...], "ask_only": bool}], "later": [{"rule": ..., "names": [...]}]}.
    ask_only = a colleague in the same team gets this same sequence earlier. That person must never get the same body,
    so they get their own opener and the ask only. A person who waits for a colleague in another sequence gets the messages.
    """
    by_name = {c["name"]: c for c in contacts}
    placed, in_team = {}, {}
    for seq in sequences:
        for name in seq.get("for_contacts") or []:
            if name in placed:
                continue  # one person, one place in the plan, whichever sequence lists them first
            c = by_name.get(name)
            priority = c["priority"] if c else 1
            if priority != 1:
                placed[name] = ("later", priority)
                continue
            team = c["centre"] if c else f"no team: {name}"
            placed[name] = ("wave", 3 * in_team.get(team, 0))
            in_team[team] = in_team.get(team, 0) + 1
    plans = []
    for seq in sequences:
        waves, later = {}, {}
        names_here = list(dict.fromkeys(seq.get("for_contacts") or []))

        def team(name):
            return by_name[name]["centre"] if name in by_name else f"no team: {name}"
        for name in names_here:
            kind, value = placed[name]
            if kind != "wave":
                later.setdefault(value, []).append(name)
                continue
            same_body = any(placed[o][0] == "wave" and placed[o][1] < value and team(o) == team(name) for o in names_here if o != name)
            waves.setdefault((value, same_body), []).append(name)
        plans.append({"waves": [{"wait": w, "names": names, "ask_only": same_body} for (w, same_body), names in sorted(waves.items())],
                      "later": [{"rule": LATER_RULES.get(p, LATER_RULES[3]), "names": names} for p, names in sorted(later.items())]})
    return plans, [n for n, (kind, value) in placed.items() if kind == "wave" and value == 0], placed


def send_when(place):
    """When one contact gets a first message, in words. place is what send_plans gave that person."""
    if not place:
        return "Not in a sequence"
    kind, value = place
    if kind == "later":
        return LATER_RULES.get(value, LATER_RULES[3])
    return "Day 1" if not value else f"{value} working days later"


def weakest_how(refs, ev):
    """The weakest how_checked label among the records a row cites. None when it cites no record we hold."""
    found = [str(ev[r].get("how_checked") or "not_checked") for r in refs or [] if r in ev]
    return min(found, key=lambda h: HOW_WEAKEST.index(h) if h in HOW_WEAKEST else 0) if found else None


def hard_stop_rows(rows):
    """Each hard stop with the state the page prints. A row with no status was not checked: it never prints as clear."""
    out = []
    for h in rows or []:
        state = "triggered" if h.get("triggered") or h.get("status") == "triggered" else h.get("status") if h.get("status") in HARD_STOP_STATE else "not_checked"
        out.append({**h, "state": state, "ink": HARD_STOP_STATE[state][0], "state_label": HARD_STOP_STATE[state][1]})
    return out


def hard_stop_count(rows):
    """'4 clear · 1 for you to check · 0 triggered'. Never 'checked' for a stop nobody checked."""
    n = {k: sum(1 for h in rows if h["state"] == k) for k in HARD_STOP_STATE}
    return f"{n['clear']} clear · {n['not_checked']} for you to check · {n['triggered']} triggered"


def verify_tag(c):
    """The warning a contact carries: the role is not confirmed, or public sources give two titles."""
    role, title = c.get("role_status") != "current", bool(c.get("title_conflict"))
    return "Verify role and title" if role and title else "Verify role" if role else "Verify title" if title else ""


def say_name(inc):
    """The tool name an SDR may say for a 'may name' row: 'Vendor, Product'. An in-house build is named by its product."""
    tool = tool_name(inc)
    if not tool["known"] or inc.get("say_rule") != "may_name":
        return ""
    vendor, product = tool["name"], str(inc.get("product") or "").strip()
    if vendor.lower().replace(" ", "-") in ("in-house", "inhouse"):
        return product
    return f"{vendor}, {product}" if product and vendor.lower() not in product.lower() else product or vendor


def ask_condition(inc):
    """When a tool question may be asked: the row's own ask_when, or a pitch_when that starts with 'Only'."""
    when = str(inc.get("ask_when") or "").strip()
    pitch = str(inc.get("pitch_when") or "").strip()
    return when or (pitch if re.match(r"only\b", pitch, re.I) else "")


def strength_rows(dossier, ev):
    """Maturity strengths, the ones an SDR may say first. A strength may be said only when every record it cites is prospect-safe."""
    rows = []
    for item in (dossier.get("maturity") or {}).get("strengths") or []:
        text, refs = (item.get("text"), item.get("evidence") or []) if isinstance(item, dict) else (item, [])
        rows.append({"text": str(text or ""), "say": bool(refs) and all(r in ev and ev[r].get("prospect_safe") is True for r in refs)})
    return sorted(rows, key=lambda r: not r["say"])


def citable_analyst_facts(facts):
    """Analyst facts an SDR may cite. Never one the facts file lists as unverified, or one that says its report was not read."""
    def key(text):
        head = re.split(r"\s+-\s+|:\s+Sprinklr\b", re.sub(r"^(?:Adjacent \([^)]*\)|Historical):\s*", "", str(text or "")))[0]
        return re.sub(r"[^a-z0-9]+", " ", re.sub(r"\([^)]*\)", "", head).lower()).strip()
    unverified = [re.sub(r"[^a-z0-9]+", " ", str(u).lower()).strip() for u in facts.get("unverified") or []]
    doubtful = re.compile(r"\bnot read\b|\bnot confirmed\b|\bunverified\b|\bcould not be confirmed\b|\bas reported by\b", re.I)
    out = []
    for a in facts.get("analyst_recognition", []):
        what = str(a.get("what") or "")
        if "NOT" in what or "not included" in what or doubtful.search(what):
            continue
        k = key(what)
        if k and any(u.startswith(k) for u in unverified):
            continue
        out.append(a)
    return out


def says_attached(body):
    """True when a message says the infographic comes with it. A sentence that says no, not or nothing does not count."""
    text = str(body or "")
    for hit in DAY_ONE_ATTACH.finditer(text):
        before = re.split(r"[.!?\n]", text[:hit.start()])[-1]
        after = re.split(r"[.!?\n]", text[hit.end():])[0]
        if not NOT_ATTACHED.search(before + hit.group(0) + after):
            return True
    return False


def page_refs(html):
    """Where page 2 sends the reader. {mark: 'page 35' or 'pages 31 to 34'} for every data-ref mark in the built brief.

    A mark sits on what the SDR must read before a send: the live tests, the messages, the open checks, the do-not-say
    list and the hard stops. Pages are counted as the brief prints them, so a number on page 2 is never out of date.
    """
    span = {}
    for n, page in enumerate(re.split(r'(?=<section class="page)', html)[1:], 1):
        for mark in PAGE_MARK.findall(page):
            span[mark] = (span.get(mark, (n, n))[0], n)
    return {mark: f"page {first}" if first == last else f"pages {first} to {last}" for mark, (first, last) in span.items()}


def play_steps(dossier):
    """The words of play steps 2, 4 and 5, read from the live tests and the sequences. So page 2 never disagrees with the kit."""
    tests = dossier.get("mystery_shop") or []
    anyone = [str(t.get("id") or n) for n, t in enumerate(tests, 1) if t.get("who_can_run") == "anyone_anywhere"]
    # About 5 minutes a test. The live-tests page and step 2 print this one count and this one time.
    can_run = len(anyone) if anyone else 0 if any(t.get("who_can_run") for t in tests) else min(len(tests), 3)
    minutes = min(5 * can_run, 30)
    if anyone:
        shown = anyone[:5]
        names = (", ".join(shown[:-1]) + " and " + shown[-1] if len(shown) > 1 else shown[0]) + (f" and {len(anyone) - 5} more" if len(anyone) > 5 else "")
        test = f"Run the {len(anyone)} live test{'' if len(anyone) == 1 else 's'} anyone can run from anywhere: {names}. Never mention Sprinklr. Note what happens."
    elif any(t.get("who_can_run") for t in tests):
        test = "No live test here can be run from anywhere. The script says who can run each one. Never mention Sprinklr."
    else:
        test = f"Run {min(len(tests), 3)} live tests from the script as an ordinary customer. Never mention Sprinklr. Note what happens."
    sequences = (dossier.get("outreach") or {}).get("sequences") or []
    firsts = [min(seq["steps"], key=lambda st: st.get("day") or 0) for seq in sequences if seq.get("steps")]
    if firsts and all(says_attached(st.get("body")) for st in firsts):
        send = "Message one person per team first, on their best channel. Start with their opener. Attach the infographic."
    else:
        send = "Message one person per team first. Open with their opener. Send the Day 1 message. Share the infographic when the sequence says so."
    order = []
    if sequences and sequences[0].get("steps"):
        steps = sorted(sequences[0]["steps"], key=lambda st: st.get("day") or 0)[1:]
        mid = [st for st in steps if (st.get("day") or 0) <= 7] or steps
        for st in mid:
            word = CHANNEL_WORD.get(st.get("channel"), str(st.get("channel") or ""))
            if word and (not order or order[-1] != word):
                order.append(word)
    follow = ("Follow the sequence: " + ", then ".join(order[:3]) + ". ") if order else "Follow the sequence. "
    if anyone:
        kicker = f"Do it yourself · {can_run} test{'' if can_run == 1 else 's'} anyone can run · about {minutes} minutes"
    elif can_run:
        kicker = f"Do it yourself · about {minutes} minutes"
    else:
        kicker = "No test here runs from anywhere · ask who can run each one"
    return {"test": test, "send": send, "follow": follow + COLLEAGUE_RULE, "test_count": can_run, "test_minutes": minutes,
            "test_when": f"Day 0 · {minutes} min" if minutes else "Day 0 · ask who can", "test_kicker": kicker,
            "prep_minutes": 15 + minutes + 5}


def model_rows(models):
    """Which kind of job ran on which model, in plain words: at most one row per model tier, and no agent codes."""
    tiers = {}
    for agent, setting in (models or {}).items():
        model = str(setting).split("/")[0].strip().lower()
        tier = next((label for key, label in MODEL_TIERS if key in model), "Another model")
        code = str(agent).split("-")[0]
        kind = JOB_KINDS.get(code[:1].upper(), "Other jobs")
        topics = tiers.setdefault(tier, {}).setdefault(kind, [])
        topic = JOB_TOPICS.get(code)
        if topic and topic not in topics:
            topics.append(topic)
    order = [label for _, label in MODEL_TIERS] + ["Another model"]
    kinds = list(JOB_KINDS.values()) + ["Other jobs"]
    rows = []
    for tier in order:
        if tier in tiers:
            jobs = [k + (": " + ", ".join(tiers[tier][k]) if tiers[tier][k] else "") for k in kinds if k in tiers[tier]]
            rows.append({"model": tier, "jobs": ". ".join(jobs) + "."})
    return rows


def without_agent_codes(text):
    """'V1 and V2 fact-check agents' -> 'Fact-check agents'. Agent codes mean nothing to the reader of the brief."""
    out = AGENT_CODE.sub("", str(text or ""))
    out = re.sub(r"\s+(and|or|,)\s+(?=(and|or|,)\s)", " ", " " + out + " ")
    out = re.sub(r"^\s*(?:(?:and|or)\b|[,;:·&])\s*", "", re.sub(r"\s{2,}", " ", out).strip())
    out = re.sub(r"\s+([,.;:])", r"\1", out).strip(" ,;:·&")
    return (out[:1].upper() + out[1:]) if out else "Agents"


def do_not_say_boxes(rows, brand, analysts=()):
    """Two boxes of at most six lines: what never to say about them, and about us.

    The writer lists the lines about the account first, then the lines about us. Code finds where the list turns.
    A line is about us when it names the brand, an analyst firm, or says we, us or our.
    """
    rows = [str(x) for x in rows or []]
    names = "|".join(re.escape(w) for w in [brand, *analysts] if w)
    marker = re.compile(rf"\b(?:we|our|ours)\b|(?-i:\bus\b){'|\\b(?:' + names + ')\\b' if names else ''}", re.I)
    ours = [bool(marker.search(r)) for r in rows]
    n = len(rows)
    best = None
    for them_first in (True, False):
        for k in range(n + 1):  # the first k lines are one group, the rest are the other
            head, tail = (k, n - k)
            if max(head, tail) > 6 and n <= 12:
                continue
            wrong = sum(ours[:k]) + (tail - sum(ours[k:])) if them_first else (head - sum(ours[:k])) + sum(ours[k:])
            key = (wrong, not them_first, abs(head - tail))
            if best is None or key < best[0]:
                best = (key, rows[:k] if them_first else rows[k:], rows[k:] if them_first else rows[:k])
    them, us = best[1], best[2]
    boxes = [{"title": "About them", "rows": them[:6], "more": max(0, len(them) - 6)},
             {"title": "About us" if any(marker.search(r) for r in us) else "Also", "rows": us[:6], "more": max(0, len(us) - 6)}]
    return [b for b in boxes if b["rows"]]


def framing_text(text, score_shown):
    """The 'how to read this' line of the prospect page. A sentence about scores is kept only when a score is printed."""
    text = str(text or "").strip()
    if score_shown:
        return text
    kept = [s for s in re.split(r"(?<=[.!?])\s+", text) if not re.search(r"\b(scores?|index(es)?|rating)\b", s, re.I)]
    return " ".join(kept) or text


OBS_SCALES = (1.3, 1.2, 1.1, 1.0)  # the stage cards of the prospect page print in larger type when no scale strip takes the room
OBS_ROOM = 372  # px the tallest stage column may take when the page has no scale strip. 400px is the real room under a three-line note


def obs_scale(obs_by_stage, score_shown):
    """How much larger the stage cards of the prospect page print. 1.0 whenever a score, and so the scale strip, is shown."""
    if score_shown:
        return 1.0

    def column(items, k):
        return sum(4 + 22 + 15 + wrap_lines([(o.get("title"), "b")], 136, 13 * k) * 13 * k * 1.2 + 4
                   + wrap_lines(o.get("text"), 136, 11.6 * k) * 11.6 * k * 1.42 + 6 for o in items)
    return next((k for k in OBS_SCALES if all(column(items, k) <= OBS_ROOM for items in obs_by_stage.values())), 1.0)


def initials(name):
    parts = [p for p in re.split(r"[\s\-]+", str(name or "")) if p and p[0].isalpha()]
    if not parts:
        return "?"
    return (parts[0][0] + (parts[-1][0] if len(parts) > 1 else "")).upper()


def cell(score):
    """CSS classes and text for one heatmap cell."""
    if not score or score.get("score") is None:
        return {"cls": "c na", "txt": "?", "title": "Not visible from outside. Confirm in discovery."}
    s = score["score"]
    lvl = max(0, min(5, round(s)))
    cls = f"c l{lvl}" + (" inf" if score.get("basis") == "inferred" else "")
    txt = f"{s:g}"
    return {"cls": cls, "txt": txt, "title": score.get("note", "")}


def strongest_basis(refs, ev):
    """The basis tag for a row: the strongest evidence type among its linked records. Checked records win over unchecked ones."""
    recs = [ev[r] for r in refs or [] if r in ev]
    if not recs:
        return None
    checked = [e for e in recs if e.get("verdict") in ("confirmed", "corrected")]
    best = min(checked or recs, key=lambda e: EVIDENCE_RANK.get(e.get("evidence_type"), 9))
    return {"type": best.get("evidence_type", "inferred"), "label": EVIDENCE_LABEL.get(best.get("evidence_type"), "inferred"),
            "checked": bool(checked), "newest": max((str(e.get("source_date") or "") for e in recs), default="")}


def quarter_index(text):
    """'2027-Q3' -> a running quarter number. None when the text is not a quarter."""
    m = re.match(r"^(\d{4})-Q([1-4])$", str(text or "").strip())
    return int(m.group(1)) * 4 + int(m.group(2)) - 1 if m else None


def quarter_label(i):
    return f"{i // 4}-Q{i % 4 + 1}"


def tool_name(inc):
    """What to print as the tool. A guess is always printed as 'Possibly X'. An unknown vendor prints no name."""
    vendor = str(inc.get("vendor") or "").strip()
    known = vendor.lower() not in PLACEHOLDER_VENDORS
    cand = str(inc.get("candidate_vendor") or "").strip()
    if known:
        return {"name": vendor, "known": True, "candidate": False}
    if cand:
        return {"name": cand if cand.lower().startswith("possibly") else f"Possibly {cand}", "known": False, "candidate": True}
    return {"name": "Not public", "known": False, "candidate": False}


def table_height(rows, cells, head=20, pad=13):
    """Estimated px height of a table. cells(row) gives [(text or runs, width in px, font size)] for one row."""
    return head + sum(max(wrap_lines(text, width, size) * size * 1.4 for text, width, size in cells(r)) + pad for r in rows)


def centres_height(centres):
    """Estimated px height of the buying-centre columns: the tallest column."""
    width = (1176 - 10 * (len(centres) - 1)) / max(len(centres), 1) - 20
    tallest = 0
    for c in centres:
        h = wrap_lines([(c.get("centre"), "b")], width, 11.5) * 13.8 + 16
        h += wrap_lines([("OWNS_", "b"), (c.get("what_they_own"), "")], width, 9.5) * 12.9 + 3
        h += wrap_lines([("ANGLE_", "b"), (c.get("our_angle"), "")], width, 9.5) * 12.9 + 14 + 6
        for person in c["people"][:5]:
            role = str(person.get("deal_role") or "").upper() + ("" if person.get("role_status") == "current" else " · VERIFY ROLE")
            h += wrap_lines([(person.get("name"), "b")], width - 16, 10.5) * 13.2 + wrap_lines(person.get("title"), width - 16, 10) * 12.6
            h += wrap_lines([(role, "b")], width - 16, 9) * 10.7 + 14
        h += 14 if len(c["people"]) > 5 or not c["people"] else 0
        tallest = max(tallest, h)
    return tallest


def later_height(people):
    """Estimated px height of the second-wave table, with its heading and its rule."""
    def row(c):
        under = str(c.get("centre") or "") + ("" if c.get("role_status") == "current" else " · verify role")
        return max(wrap_lines([(c.get("name"), "b"), ("LinkedIn ↗" if c.get("linkedin_url") else "", "")], 250, 10.8) * 15.2 + wrap_lines(c.get("title"), 250, 9.5) * 13.3,
                   wrap_lines(c.get("deal_role"), 168, 10.8) * 15.2 + wrap_lines(under, 168, 9.5) * 13.3,
                   wrap_lines(c.get("hook"), 272, 10.8) * 15.2, wrap_lines(c.get("opener"), 270, 10.8) * 15.2,
                   wrap_lines(c.get("best_channel"), 143, 9.5) * 13.3) + 13
    return 38 + 20 + sum(row(c) for c in people)


def discovery_height(questions):
    """Estimated px height of the discovery questions, two to a row."""
    width = (1176 - 26) / 2 - 34

    def one(q):
        return (wrap_lines([(q.get("question"), "b")], width, 12.5) * 16.3 + 2 + 10
                + wrap_lines([(f"{q.get('why_ask')} ·", ""), (f"Ask: {q['for']}" if q.get("for") else "", "b")], width, 10.5) * 14.7)
    heights = [one(q) for q in questions]
    rows = [max(heights[i:i + 2]) for i in range(0, len(heights), 2)]
    return sum(rows) + 12 * max(len(rows) - 1, 0)


def tool_questions_height(rows):
    """Estimated px height of the tool questions table, with its heading."""
    def row(r):
        return max(
            wrap_lines([(r["layer"], "b")], 222, 10.8) * 15.2 + (wrap_lines(r.get("business_unit"), 222, 9.5) * 13.3 if r.get("business_unit") else 0),
            wrap_lines(r["say_label"], 142, 10.8) * 15.2 + (wrap_lines([("Say:", ""), (r["say_name"], "b")], 142, 9.5) * 13.3 if r.get("say_name") else 0),
            wrap_lines([(r["ask_line"], "b"), (f"Also question {r['same_as']}" if r["same_as"] else "", "nowrap")], 770, 10.8) * 15.2
            + (wrap_lines(r.get("ask_when"), 770, 9.5) * 13.3 if r.get("ask_when") else 0)) + 9
    return 14 + 38 + 20 + sum(row(r) for r in rows)


def message_height(step, width):
    """Estimated px height of one message card that is `width` px wide."""
    inner = width - 28
    h = 24 + 21 + 5 + (wrap_lines([(f"Subject: {step['subject']}", "b")], inner, 11.5) * 16.7 + 5 if step.get("subject") else 0)
    return h + sum(max(wrap_lines(line, inner, 11), 1) * 15.95 for line in str(step.get("body") or "").split("\n"))


def sequence_cols(steps):
    """How many message cards sit side by side on an outreach page."""
    return 3 if len(steps) > 4 else max(len(steps), 2)


def sequence_height(steps, cols=None, scale=1.0):
    """Estimated px height of the message cards of one sequence, as the outreach page lays them out.

    scale is the zoom of the cards: a card keeps its width on the page, so its text wraps as in a card 1/scale as wide.
    """
    cols = cols or sequence_cols(steps)
    width = (1176 - 12 * (cols - 1)) / cols
    heights = [message_height(st, width / scale) * scale for st in steps]
    rows = [max(heights[i:i + cols]) for i in range(0, len(heights), cols)]
    return sum(rows) + 12 * max(len(rows) - 1, 0)


def opener_table_height(people):
    """Estimated px height of the table of who gets a sequence, with its heading."""
    return 12 + 20 + sum(max(
        wrap_lines(c["when"], 190, 10.8) * 15.2 + (wrap_lines(c.get("gets"), 190, 9.5) * 13.3 if c.get("gets") else 0),
        wrap_lines([(c["name"], "b"), (c.get("title"), "")], 330, 10.8) * 15.2,
        wrap_lines(c.get("opener"), 620, 10.8) * 15.2 + (13.3 if c.get("note_chars") else 0)) + 9 for c in people)


def sequence_pages_for(steps, people, note=None):
    """The pages of one sequence. The table of who gets it, when, and their opener is never dropped.

    One page when the messages and the table fit. If not, the rows of message cards are split by height, a page for
    each row when needed, and the table goes under the last row. When it does not fit there, the first page keeps
    it. A single row of three or four long messages is laid out again as two rows, so the table is never left alone
    on a page while the cards can still be split. In a sequence of two or more pages, a page with room left prints
    its cards in larger type.
    A first page whose note takes fewer than three lines has that much more room. A continuation page has a one-line note.
    """
    table = opener_table_height(people) if people else 0
    note_lines = min(max(wrap_lines([(text, "b" if bold else "") for text, bold in note], 940, 13), 1), 3) if note else 3
    first_room = OUTREACH_ROOM + OUTREACH_NOTE_LINE * (3 - note_lines)
    next_room = OUTREACH_ROOM + OUTREACH_NOTE_LINE * 2

    def split(cols):
        """Pages of whole rows of cards, and the page that also holds the table: its index, or None for a page of its own."""
        pages, used = [[]], 0
        for row in chunks(steps, cols) if steps else []:
            h = sequence_height(row, cols)
            if pages[-1] and used + 12 + h > (first_room if len(pages) == 1 else next_room):
                pages.append([])
                used = 0
            used += (12 if pages[-1] else 0) + h
            pages[-1].append(row)
        if not people:
            return pages, None

        def holds(rows, first):
            return sequence_height([st for row in rows for st in row], cols) + table <= (first_room if first else next_room)
        if holds(pages[-1], len(pages) == 1):
            return pages, len(pages) - 1
        if len(pages[-1]) > 1 and holds(pages[-1][-1:], False):  # the last row moves on, and takes the table with it
            pages[-1:] = [pages[-1][:-1], pages[-1][-1:]]
            return pages, len(pages) - 1
        if len(pages) > 1 and holds(pages[0], True):
            return pages, 0
        return pages, None

    cols = sequence_cols(steps)
    pages, with_table = split(cols)
    if people and with_table is None and 3 <= len(steps) <= 4:  # one long row: two rows of two leave room for the table
        again, there = split(2)
        if there is not None:
            cols, pages, with_table = 2, again, there
    out = []
    for n, rows in enumerate(pages):
        here = [st for row in rows for st in row]
        if not here:
            continue
        room = (first_room if n == 0 else next_room) - (table if with_table == n else 0)
        wide = max(len(here), 2) if len(rows) == 1 else cols  # a lone short row uses the width of the page
        # a sequence that fits one page keeps the normal type, so every one-page sequence looks the same
        scale = next((k for k in OUTREACH_SCALES if sequence_height(here, wide, k) <= room), 1.0) if len(pages) > 1 else 1.0
        out.append({"steps": here, "people": people if with_table == n else [], "cols": wide, "scale": scale})
    if people and with_table is None:
        out.append({"steps": [], "people": people, "cols": cols, "scale": 1.0})
    return out or [{"steps": [], "people": people, "cols": cols, "scale": 1.0}]


def triggers_height(triggers, board_rows=()):
    """Estimated px height of the triggers heading and table, in the 734px left column of the why-now page."""
    def row(t):
        kind = wrap_lines(t.get("type"), 88, 10.8) * 15.4 + (13.3 if t.get("board_row") in board_rows else 0)
        return max(kind, wrap_lines(t.get("what"), 216, 10.8) * 15.4, wrap_lines(t.get("so_what"), 242, 10.8) * 15.4, 20.3) + 13.5
    return 26.2 + 20.5 + sum(row(t) for t in triggers)


def dates_height(upcoming, width=734):
    """Estimated px height of the 'Dates coming up' heading and table, with the 10px above the heading."""
    if not upcoming:
        return 0
    return 36.2 + 20.5 + sum(max(wrap_lines(u.get("event"), 0.44 * width - 8, 10.8), wrap_lines(u.get("use"), 0.56 * width - 88, 10.8), 1) * 15.4 + 9.5
                             for u in upcoming)


def priorities_height(prios, width=734, per_row=3):
    """Estimated px height of the 'What leadership says it wants' heading and cards, with the 10px above the heading."""
    if not prios:
        return 0
    per_row = min(len(prios), per_row)
    inner = (width - 10 * (per_row - 1)) / per_row - 22
    cards = [wrap_lines([(p_.get("priority"), "b")], inner, 10.5) * 13.2 + 3 + wrap_lines(p_.get("so_what"), inner, 9.5) * 13.3 + 18 for p_ in prios]
    rows = [max(cards[i:i + per_row]) for i in range(0, len(cards), per_row)]
    return 36.2 + sum(rows) + 8 * (len(rows) - 1)


def icp_height(scorecard):
    """Estimated px height of the ICP scorecard heading and table, in the 420px right column of the why-now page."""
    return 26.2 + sum(max(wrap_lines([(l.get("line"), "b")], 120, 10.8) * 15.4, 10 + wrap_lines(l.get("reason"), 242, 9.5) * 13.3) + 9.5 for l in scorecard)


def hard_stops_height(hard_stops, count, width=420, tight=False):
    """Estimated px height of the hard-stops box, with the space above it. tight = the denser box that saves a page."""
    inner = width - 24
    label = f"HARD STOPS · {count}".upper()
    head = math.ceil((text_px(label, 9.5, True) + 0.86 * len(label)) / inner) * 16.8
    line, gap = (12.2, 1) if tight else (13.2, 2)
    rows = sum(gap + wrap_lines([(f"{str(h.get('stop') or '').rstrip('.')}.", "b"), (h.get("note"), "")], inner - 60, 9.5) * line for h in hard_stops)
    return (6 + 12 if tight else 8 + 16) + head + rows


def why_now_plan(triggers, upcoming, prios, scorecard, hard_stops, count, board_rows=()):
    """Where the blocks of the why-now page go.

    One page when both columns fit: the dates and the priorities under the triggers, the hard stops under the ICP
    scorecard. When only the hard stops are too tall by a few lines, their box prints tight. When a second page is
    needed, page one is filled first: the dates stay when they fit, then the priorities, and the hard stops stay when
    their column has the room. The second page holds the rest, one block under the other, in larger type when it has room.
    A second page that would be under half full takes one block more from page one.
    Returns {"first": blocks on page one, "second": blocks on page two, "tight": bool, "scale": page-two scale, "per_row": cards a row there}.
    """
    left = triggers_height(triggers, board_rows)
    right = icp_height(scorecard)
    stops = next((t for t in (False, True) if right + hard_stops_height(hard_stops, count, tight=t) <= WHY_ROOM), None)
    first = []
    if upcoming and left + dates_height(upcoming) <= WHY_ROOM:
        first.append("dates")
    if prios and (not upcoming or "dates" in first) and left + dates_height(upcoming) + priorities_height(prios) <= WHY_ROOM:
        first.append("prios")
    if stops is not None:
        first.append("stops")
    second = [b for b, there in (("dates", upcoming), ("prios", prios), ("stops", True)) if there and b not in first]
    per_row = 4 if len(prios) == 4 else 3  # four cards share one row of the full-width second page

    def stacked(k):
        width = 1176 / k
        return k * ((dates_height(upcoming, width) if "dates" in second else 0)
                    + (priorities_height(prios, width, per_row) if "prios" in second else 0)
                    + (hard_stops_height(hard_stops, count, width) if "stops" in second else 0))
    # A second page under half full, even in its largest type, takes one block more: the hard stops, else the priorities.
    if second and stacked(WHY_SCALES[0]) < WHY_ROOM / 2:
        more = "stops" if "stops" in first else "prios" if "prios" in first else None
        if more:
            first.remove(more)
            second = [b for b in ("dates", "prios", "stops") if b in second or b == more]
    scale = next((k for k in WHY_SCALES if stacked(k) <= WHY_ROOM), 1.0) if second else 1.0
    # a line on page one says what moved, when the triggers leave room for it
    pointer = bool([b for b in second if b != "stops"]) and left + 22 <= WHY_ROOM
    return {"first": first, "second": second, "tight": bool(stops), "scale": scale, "per_row": per_row, "pointer": pointer}


def gap_table_height(gaps, board_rows=(), scale=1.0):
    """Estimated px height of the Entry points table at a type scale. The table is zoomed, so it is laid out 1/scale as wide.

    board_rows = the board agenda rows that exist: a gap that names one prints a line more. A scale at which a
    column would be narrower than its heading or its widest capability name is no use: the browser would widen
    that column and squeeze the others. It counts as not fitting.
    """
    table = 1176 / scale
    gap_w, caps_w, proof_w = 0.26 * table - 8, 0.21 * table - 8, 0.22 * table - 8
    outcome_w = table - 28 - 112 - 0.69 * table - 8
    if scale != 1:
        def heading(label):
            return text_px(label.upper(), 9.5, True) + 1.33 * len(label)
        pills = [text_px(c, 9.5, True) + 18 for g in gaps for c in (g.get("caps") or [])[:3]]
        if (max(pills, default=0) > caps_w or heading("Sprinklr capability") > caps_w or heading("Outcome for them") > outcome_w
                or heading("Proof you can cite") > proof_w):
            return float("inf")

    def row(g):
        where = wrap_lines(g.get("channel"), 104, 9.5) + wrap_lines(f"Stage {g.get('stage')}" + (f" · {g['stage_name']}" if g.get("stage_name") else ""), 104, 9.5)
        where += 1 if g.get("board_row") in board_rows else 0
        used, pill_rows = 0.0, 1 if g.get("caps") else 0
        for c in (g.get("caps") or [])[:3]:
            w = text_px(c, 9.5, True) + 18 + 3
            if used and used + w > caps_w:
                pill_rows, used = pill_rows + 1, 0.0
            used += w
        more = 15.2 if len(g.get("caps") or []) > 3 else 0  # "+2 more" may take a line of its own
        return max(34.3, wrap_lines([(g.get("gap"), "b")], gap_w, 10.8) * 15.2, where * 13.3, pill_rows * 22.5 + more,
                   wrap_lines(g.get("outcome"), outcome_w, 10.8) * 15.2, wrap_lines(g.get("proof"), proof_w, 9.5) * 13.3) + 13.5
    return (20.5 + sum(row(g) for g in gaps)) * scale


def contact_beside(c, width):
    """px left for the name and the title of a contact card: beside the initials and the send tag."""
    tag = text_px(c["when"], 9.5, True) + 18 + 9 if c.get("when") else 0
    return width - 28 - 39 - tag  # 28 = 13px of padding and a 1px border on each side


def contact_title_lines(c, width):
    """Lines the title of a contact card needs. The page shows two: a third is cut, and the layout gate fails."""
    title = f"{c.get('title') or ''} · {c['location']}" if c.get("location") else c.get("title")
    return wrap_lines(title, contact_beside(c, width), 9.5)


def contact_height(c, width):
    """Estimated px height of one contact card `width` px wide, sized to its content. Each part is measured as the browser lays it out."""
    inner, beside = width - 28, contact_beside(c, width)
    name = wrap_lines([(c.get("name"), "b")] + ([("LinkedIn ↗", "b")] if c.get("linkedin_url") else []), beside, 12.5) * 14.4
    head = max(30, name + min(contact_title_lines(c, width), 2) * 13.3)
    used, pill_rows = 0.0, 1
    for label in [str(c.get("deal_role") or "").capitalize(), c.get("centre"), c.get("verify")]:
        if not label:
            continue
        w = text_px(label, 9.5, True) + 18
        if used and used + 4 + w > inner:
            pill_rows, used = pill_rows + 1, 0.0
        used += w + (4 if used else 0)
    care = sum(wrap_lines(x, inner - 11, 9.5) * 13.3 + 3 for x in (c.get("care_about") or [])[:3])
    hook = wrap_lines([("HOOK__", "b"), (c.get("hook"), "")], inner, 9.5) * 13.3
    opener = 10 + 14.7 * (1 + wrap_lines(c.get("opener"), inner - 21, 10.5))
    best = wrap_lines([("Best channel:", "b"), (c.get("best_channel"), "")]
                      + ([("·", ""), ("Avoid:", "b"), (" ".join(c.get("avoid") or []), "")] if c.get("avoid") else []), inner, 9.5) * 13.3
    return 24 + head + 19.3 + 21 * (pill_rows - 1) + care + hook + opener + best + 30  # 24 = padding and border, 30 = five gaps


def contact_grid(cards, scale=1.0):
    """(columns, estimated px height) of one page of contact cards at a type scale. Each row is as tall as its tallest card.

    The whole grid is zoomed, so at a larger scale each card is laid out narrower, and its text wraps sooner.
    """
    cols = 2 if len(cards) in (1, 2, 4) else 3
    width = (1176 / scale - 12 * (cols - 1)) / cols
    if scale > 1 and any(contact_title_lines(c, width) > 2 for c in cards):
        return cols, float("inf")  # larger type would cut a title that fits at the normal size
    heights = [contact_height(c, width) for c in cards]
    rows = [max(heights[i:i + cols]) for i in range(0, len(heights), cols)]
    return cols, (sum(rows) + 12 * (len(rows) - 1)) * scale


def contact_pages_for(cards):
    """The pages of the priority-1 contact cards: as few pages as hold them, with the cards shared out evenly.

    Up to six cards share a page, in two rows sized to their content. Three cards and five or six sit three to a
    row, two and four sit two to a row. A page with room left prints in larger type. Type goes a little smaller
    only when that keeps every card on one page fewer.
    """
    cards = list(cards)
    if not cards:
        return []
    count = math.ceil(len(cards) / 6)
    while True:
        base, extra = divmod(len(cards), count)
        sizes = [base + (1 if n < extra else 0) for n in range(count)]
        groups = [cards[sum(sizes[:n]):sum(sizes[:n + 1])] for n in range(count)]
        scales = [next((k for k in CONTACT_SCALES if contact_grid(g, k)[1] <= CONTACT_ROOM), None) for g in groups]
        if all(scales) or count >= len(cards):
            break
        count += 1
    return [{"cards": g, "cols": contact_grid(g)[0], "scale": k or CONTACT_SCALES[-1], "rows": math.ceil(len(g) / contact_grid(g)[0])}
            for g, k in zip(groups, scales)]


def send_note(seq):
    """The line under an outreach headline: who starts when, and what each person gets. A list of (text, bold) runs."""
    runs, plan = [], seq["plan"]
    def say(text, names=None, after="."):
        runs.append((text, False))
        if names:
            runs.extend([(", ".join(names), True), (after + " ", False)])
    if not plan and not seq["later"]:
        say(f"For anyone in this persona. Message one person per team first. A second colleague waits 3 working days. {COLLEAGUE_RULE} ")
    if plan and plan[0]["wait"]:
        say("Nobody here goes first. ")
    for wave in plan:
        if not wave["wait"]:
            say("Day 1, with the messages below: ", wave["names"])
        elif wave.get("ask_only"):
            say(f"{wave['wait']} working days after the first message to their team, with their own opener and the ask only: ", wave["names"])
        else:
            say(f"{wave['wait']} working days after a colleague in another sequence, with the messages below: ", wave["names"])
    for rule in seq["later"]:
        say(f"{rule['rule']}: ", rule["names"])
    say("Day numbers count from the day you first message that person. Open with the person's own opener.")
    return runs


def voc_layout(voc):
    """Fit the customer page. Returns (themes on each page, signals shown, strengths shown).

    The ratings sit above two columns. The side column prints as many signals and praise lines as fit, and counts the rest.
    Themes that do not fit under the ratings go on to a second page, at full width. Nothing is ever cut in the middle.
    """
    room = VOC_ROOM - (68 if voc["ratings"] else 0) - (16 if len(voc["ratings"]) > 5 else 0)

    def side(n_sig, n_str):
        h = 0
        if n_sig:
            h += 38 + sum(max(wrap_lines([(s.get("kind"), "pill"), (s.get("what"), "")], 226, 10), 1) * 14 + 9 for s in voc["signals"][:n_sig])
            h += (14 if len(voc["signals"]) > n_sig else 0) + 10
        if n_str:
            h += 38 + sum(wrap_lines(x.get("text"), 300, 10.5) * 14.7 + 3 for x in voc["strengths"][:n_str])
            h += (14 if len(voc["strengths"]) > n_str else 0) + 10
        return h + 38 + wrap_lines(" · ".join(voc["not_searched"]) or "Nothing was listed as left out.", 310, 10.5) * 14.7
    n_sig, n_str = min(len(voc["signals"]), 5), min(len(voc["strengths"]), 4)
    while side(n_sig, n_str) > room and (n_sig > 1 or n_str > 1):  # praise goes first, then the oldest signal. One of each always prints
        if n_str > 1 and (n_str >= n_sig or n_sig <= 1):
            n_str -= 1
        else:
            n_sig -= 1

    def theme_height(wide):
        def one(t):
            where = wrap_lines(t.get("channel"), (200 if wide else 131), 9.5) + (wrap_lines(f"Stage {t.get('stage')} · {t.get('stage_name')}", (200 if wide else 131), 9.5) if t.get("stage") else 0)
            seen = 1 + (1 if t.get("date_range") else 0)
            return max(wrap_lines([(t.get("theme"), "b")], (239 if wide else 164), 10.8) * 15.2, where * 13.3,
                       wrap_lines(t.get("paraphrase"), (485 if wide else 217), 10.8) * 15.2, seen * 13.3) + 13
        return one
    themes, first, used = list(voc["themes"]), [], 46
    while themes and (not first or used + theme_height(False)(themes[0]) <= room):  # the first page always takes one theme
        used += theme_height(False)(themes[0])
        first.append(themes.pop(0))
    return [first] + (paginate(themes, theme_height(True), VOC_ROOM - 46) if themes else []), n_sig, n_str


def source_label(source, caps):
    """What a 'versus Sprinklr' verdict rests on, as the page prints it. A capability id becomes that capability's name."""
    source = str(source or "").strip()
    return f"Sprinklr capability: {caps[source]['name']}" if source in caps else source


def score_text(x):
    """A score as every page prints it: one decimal, and no '.0'. 92.5 stays 92.5 on the cover, the scorecard and the gate note."""
    try:
        return f"{round(float(x), 1):g}"
    except (TypeError, ValueError):
        return str(x)


def scorecard(dossier, ev, caps, run_date):
    """Rows, pages, the timeline strip and the detail cards for the incumbent scorecard."""
    rows = []
    for n, inc in enumerate(dossier.get("incumbents") or [], 1):
        tool = tool_name(inc)
        basis = strongest_basis(inc.get("evidence"), ev)
        since = inc.get("since") or {}
        win = inc.get("decision_window") or {}
        q_from, q_to = quarter_index(win.get("from")), quarter_index(win.get("to"))
        known_window = win.get("basis") in WINDOW_BASIS and q_from is not None and q_to is not None and q_to >= q_from
        since_year = str(since.get("date") or "")[:4]
        verdicts = {v.get("criterion"): v for v in inc.get("vs_sprinklr") or [] if isinstance(v, dict)}
        marks = []
        for cid, label, _ in CRITERIA:
            v = verdicts.get(cid) or {}
            sym, cls, word = VERDICT.get(v.get("verdict"), VERDICT["unknown"])
            marks.append({"n": len(marks) + 1, "label": label, "sym": sym, "cls": cls, "word": word,
                          "note": v.get("note", ""), "source": source_label(v.get("source"), caps), "known": cls != "unk"})
        play = inc.get("play")
        review = inc.get("review_signal") or None
        row = {
            **inc, "n": n, "tool": tool, "basis_tag": basis if (tool["known"] or tool["candidate"]) else None,
            "grade": inc.get("evidence_grade") if (tool["known"] or tool["candidate"]) else None,
            "since_text": f"{SINCE_KIND.get(since.get('kind'), 'Since')} {since['date']}" if since.get("date") else "",
            # Only the row's own dates print. The newest date among its sources is not a sighting of the tool
            "last_seen_text": str(inc.get("last_seen") or ""), "no_date": not since.get("date") and not inc.get("last_seen"),
            "has_marks": bool(inc.get("vs_sprinklr")), "marks": marks,
            "has_window": "decision_window" in inc, "window_known": known_window,
            "window_text": f"{win.get('from')} to {win.get('to')}" if known_window and win.get("from") != win.get("to") else win.get("from") if known_window
            else "Unknown. Do not raise." if inc.get("say_rule") == "never_raise" else "Unknown. Ask.",
            "window_basis": WINDOW_BASIS.get(win.get("basis"), ""), "window_confidence": win.get("confidence", ""),
            # "In use" is a fact, so it prints only for a named tool with grade A or B. A weaker row says what was seen, and no more
            "window_note": "" if known_window or not since_year else (
                f"In use since at least {since_year}." if tool["known"] and inc.get("evidence_grade") in ("A", "B")
                else f"First seen {since_year}, not confirmed."),
            "window_arithmetic": win.get("arithmetic", ""), "q_from": q_from, "q_to": q_to,
            "play_label": PLAY.get(play, ("", ""))[0], "play_gloss": PLAY.get(play, ("", ""))[1], "say_label": SAY.get(inc.get("say_rule"), ""),
            "pitch_caps": [caps[c]["name"] for c in inc.get("pitch_what") or [] if c in caps],
            "review": review,
        }
        rows.append(row)
    v2 = any(r["has_marks"] or r.get("play") or r["has_window"] or r.get("evidence_grade") for r in rows)

    # timeline strip: one bar per known window, by quarter, starting at the quarter of the run
    timeline = None
    bars = [r for r in rows if r["window_known"]]
    if bars:
        now = run_date.year * 4 + (run_date.month - 1) // 3
        start = min([now] + [r["q_from"] for r in bars])
        end = max([now + 3] + [r["q_to"] for r in bars])
        end = min(end, start + 19)  # at most five years on one strip
        quarters = [{"label": f"Q{i % 4 + 1}", "now": i == now} for i in range(start, end + 1)]
        years = []
        for i in range(start, end + 1):
            if years and years[-1]["year"] == i // 4:
                years[-1]["span"] += 1
            else:
                years.append({"year": i // 4, "span": 1})
        tl_rows = []
        for r in bars:
            a, b = max(r["q_from"], start), min(r["q_to"], end)
            if a > end:
                continue
            tl_rows.append({"layer": r["layer"], "tool": r["tool"]["name"], "col_from": a - start + 1, "col_to": b - start + 2,
                            "text": r["window_text"], "confidence": r["window_confidence"], "clipped": r["q_to"] > end})
        timeline = {"quarters": quarters, "years": years, "rows": tl_rows, "n": len(quarters)}

    # pages: estimate each row's height in px, and keep room for the key and the strip. One page whenever it fits.
    def row_height(r):
        layer = lines(r["layer"], 30) * 13.9 + (lines(r["business_unit"], 34) * 12.4 if r.get("business_unit") else 0)
        tag = r["basis_tag"] or {}
        under = " · ".join(x for x in (r.get("product"), (tag.get("label") or "") + ("" if tag.get("checked", True) else ", not checked")) if x)
        tool = lines(r["tool"]["name"] + " AA", 28) * 13.9 + (lines(under, 34) * 12.4 if under else 0)
        window = 13.9 + (lines(f"{r['window_basis']} · {r['window_confidence']} confidence", 36) * 12.4 if r["window_known"] else lines(r["window_note"], 36) * 12.4 if r["window_note"] else 0)
        play = max(32 if r["play_label"] else 0, lines(r.get("so_what"), 44 if r["play_label"] else 62) * 12.4)
        return max(layer, tool, window, play, 27) + 9
    strip = (62 + 16 * len(timeline["rows"])) if timeline else 0
    if v2:
        # only the last page carries the timeline strip, so first try pages that use the full height
        pages = paginate(rows, row_height, 446)
        if pages and sum(row_height(r) for r in pages[-1]) + strip > 446:
            pages = paginate(rows, row_height, 446 - strip)
    else:
        pages = chunks(rows, 9)

    # detail cards: the three rows with the best play
    cands = [r for r in rows if r.get("play") and r["play"] != "leave_alone" and r.get("say_rule") != "never_raise"
             and (r["review"] or r.get("ask_line") or r.get("pitch_when"))]
    cands.sort(key=lambda r: (PLAY_RANK.get(r["play"], 5), "ABCD".find(r.get("evidence_grade") or "D"), not r["window_known"], r["n"]))
    details = sorted(cands[:3], key=lambda r: r["n"])

    def detail_height(r, k=1.0):
        """Estimated px height of a detail card. k = how much wider the card is than a one-third card."""
        h = 12 + 13 + 21 + (lines(" · ".join(x for x in (r.get("product"), r.get("business_unit")) if x), 62 * k) * 12.4) + 26
        if r.get("ask_line"):
            h += 8 + 26 + lines(r["ask_line"], 54 * k) * 14.6
        if r.get("pitch_when") or r.get("pitch_caps"):
            h += 8 + (lines("PITCH WHEN  " + r["pitch_when"], 60 * k) * 14.6 if r.get("pitch_when") else 0)
            h += lines("PITCH WHAT  " + " · ".join(r.get("pitch_caps") or []), 60 * k) * 14.6 + 2 if r.get("pitch_caps") else 0
        h += 8 + 14.6 + lines(f"{r['window_basis']} · {r['window_confidence']} confidence. {r.get('window_arithmetic') or ''}", 68 * k) * 12.4
        if r["has_marks"]:
            known = [mk for mk in r["marks"] if mk["known"]]
            h += 8 + 14.6 + sum(lines(f"{mk['label']} · {mk['word']}. {mk['note']} {mk.get('source') or ''}", 56 * k) * 14.6 + 4 for mk in known)
            if len(known) < len(r["marks"]):
                h += lines("Not known: " + ", ".join(mk["label"] for mk in r["marks"] if not mk["known"]), 52 * k) * 14.6 + 4
        if r["review"]:
            rv = r["review"]
            h += 8 + 28 + lines(f"{rv.get('rating')} rating from {rv.get('review_count')} reviews · {rv.get('site')} · {rv.get('as_of')}. They complain: " + "; ".join(rv.get("complaints") or []), 58 * k) * 14.6
        return round(h)
    for r in details:
        r["detail_height"] = detail_height(r)
    if details and max(r["detail_height"] for r in details) > DETAIL_BUDGET:
        detail_pages = [{"cards": c, "cols": 2} for c in chunks(details, 2)]  # wider cards, two to a page
    else:
        detail_pages = [{"cards": details, "cols": len(details)}] if details else []
    # every row's ask line, in scorecard order. They print on the discovery page, so no row's question is left out
    ask_rows = [r for r in rows if r.get("ask_line") and r.get("say_rule") != "never_raise"]
    for r in ask_rows:
        r["say_name"], r["ask_when"] = say_name(r), ask_condition(r)
    return {"rows": rows, "pages": pages, "timeline": timeline, "details": details, "detail_pages": detail_pages, "v2": v2, "ask_rows": ask_rows,
            "criteria": CRITERIA, "grades": GRADES, "verdicts": [VERDICT[k] for k in ("sprinklr_ahead", "level", "incumbent_ahead", "unknown")],
            "plays": [PLAY[k] for k in ("displace", "sit_beside", "nurture", "leave_alone")]}


def card_measure(card, width=PAIR_WIDTH / 2, roomy=False):
    """Estimated px height of each part of a channel card that is `width` px wide. Never low, and seldom more than a line high.

    Every text is wrapped word by word in the room its part has, at the card's type size. roomy = the larger type of a sparse card.
    """
    size = 11 if roomy else 9.7
    inner, line = width - 28, size * (1.42 if roomy else 1.32)
    q_pad, cell_gap, label_w, chip_w = (9.1, 5, 100, 70) if roomy else (5.5, 3, 84, 62)
    stats = max(text_px(f"{card.get('vol_fmt', '')} contacts a year · {(card.get('volume') or {}).get('basis', '')}" if card.get("volume") else "Not sized", size, True),
                text_px("10 of 10 questions answered · 100% of index weight", size, True))
    under = " · ".join(str(x) for x in (card.get("type_label"), card.get("market"), card.get("hours"), ", ".join(card.get("languages") or []),
                                        "Login needed" if card.get("login_required") is not None else "") if x)
    name_room = max(inner - stats - 12, 60)
    head = max(wrap_lines([(card.get("name"), "b")], name_room, 14) * 16.1 + wrap_lines(under, name_room, size) * line, 2 * line) + 7
    q_room = inner - label_w - max([chip_w] + [CHIP_PX.get(q["basis"], 76) for q in card["questions"]]) - 7
    q_rows = [wrap_lines([(q["answer"] or ("Not known yet. To see it: " + q["how_to_see"]), ""), (", ".join(q["refs"]) + (" +9" if q["more_refs"] else ""), "nowrap")],
                         q_room, size) * line + q_pad for q in card["questions"]]
    cell_room = (inner - 16) / 2 - 30
    col = []
    for key in ("exp", "ai"):
        col.append(sum(max(wrap_lines([(c["label"] + ".", "b"), (c["note"], ""), (c["basis"], "nowrap")], cell_room, size) * line, 15) + cell_gap for c in card["cells"][key])
                   + (max(wrap_lines("Not visible: " + ", ".join(card["hidden"][key]) + ".", cell_room, size) * line, 15) + cell_gap if card["hidden"][key] else 0))
    boxes, box_room = [], inner - 18
    for a in card["inventory"]:
        rows = [[("Where:", "b"), (a.get("where_it_appears"), "")] if a.get("where_it_appears") else None,
                [("The brand says it completes:", "b"), ("; ".join(a.get("says_it_completes") or []) + ".", "")] if a.get("says_it_completes") else None,
                [("Hands off when:", "b"), (a.get("hands_off_when"), "")] if a.get("hands_off_when") else None]
        rows += [[("Disclosed:", "b"), (f"{m.get('name')}: {m.get('value')} ({m.get('date')}). {m.get('definition') or ''}", "")] for m in a.get("disclosed_metrics") or []]
        if a["reaction"].get("for") or a["reaction"].get("against"):
            rows.append([("Customers: For: Against:", "b"), (" ".join(str(a["reaction"].get(k) or "") for k in ("for", "against", "sample_note")), "")])
        rows += [[("Not known:", ""), (f"{u.get('question')} To see it: {u.get('how_to_see') or ''}", "")] for u in a.get("unknowns") or []]
        title = [(a.get("name"), "name"), (a.get("kind_label") or "", "pill"),
                 (" · ".join(x for x in (a["built_label"], a.get("platform") or "", f"since {a['launched']}" if a.get("launched") else "") if x), "")]
        boxes.append(12 + 20 + (wrap_lines(title, box_room, size) - 1) * line + sum(wrap_lines(r, box_room, size) * line + 1.5 for r in rows if r)
                     + (13.4 if a.get("refs") else 0))
    comp = wrap_lines([("TOP COMPLAINTS ", "b")] + [x for c in card["complaints"] for x in ((str(c.get("theme", "")), ""), (", ".join((c.get("evidence") or [])[:2]) + " ·", "nowrap"))],
                      inner, size) * line if card["complaints"] else 0
    return {"head": head, "q_rows": q_rows, "boxes": boxes, "comp": comp, "sc": 16 + max(col)}


def segment_height(seg, m):
    """Estimated px height of one block of a channel card: ('q', from, to), ('ai', from, to), ('comp',) or ('sc',)."""
    if seg[0] == "q":
        return 16 + sum(m["q_rows"][seg[1]:seg[2]])
    if seg[0] == "ai":
        return 13 + (sum(b + 3 for b in m["boxes"][seg[1]:seg[2]]) if m["boxes"] else 15)
    return m[seg[0]]


def column_height(segs, m, gap=10):
    return sum(segment_height(x, m) for x in segs) + gap * max(len(segs) - 1, 0)


def card_height(card, width):
    """Estimated px height of a channel card that shares a page: one column, every part under the last."""
    m = card_measure(card, width)
    segs = ([("q", 0, len(m["q_rows"]))] if m["q_rows"] else []) + [("ai", 0, len(m["boxes"]))] + ([("comp",)] if m["comp"] else []) + [("sc",)]
    return round(m["head"] + 7 + column_height(segs, m, gap=7) + 21)


def card_columns(card, budget=WIDE_BUDGET, first=None):
    """Lay one channel card out on pages of its own: two columns a page, as many pages as it needs.

    With `first`, the card starts in the free half of the page before it. Its first column then has `first` px,
    and the result is the plain list of columns, in order.

    One page when the blocks fit in two columns: questions on the left, the other blocks on either side.
    If not, the question table and the list of AI boxes may break between rows or boxes, in reading order.
    Returns (pages, roomy). Each page is two lists of blocks. roomy = the card is sparse enough for larger type.
    """
    m = card_measure(card, WIDE_COLUMN + 28)
    nq, nb = len(m["q_rows"]), len(m["boxes"])
    units = [("q", i, i + 1) for i in range(nq)] + ([("ai", i, i + 1) for i in range(nb)] or [("ai", 0, 0)])
    units += ([("comp",)] if m["comp"] else []) + [("sc",)]

    def merge(us):
        out = []
        for u in us:
            if out and out[-1][0] == u[0] and u[0] in ("q", "ai") and out[-1][2] == u[1]:
                out[-1] = (u[0], out[-1][1], u[2])
            else:
                out.append(u)
        return out

    def fill(first_budget):
        cols, cur = [], []
        for u in units:
            if cur and column_height(merge(cur + [u]), m) > (budget if cols else first_budget):
                cols.append(merge(cur))
                cur = []
            cur.append(u)
        return cols + [merge(cur)]
    if first is not None:
        return fill(first)

    # one page, every block whole: the split that leaves the two columns most alike
    whole = merge(units)
    fixed, free = (whole[:1], whole[1:]) if whole[0][0] == "q" else ([], whole)
    best = None
    for mask in range(1, 2 ** len(free)):
        left = fixed + [x for i, x in enumerate(free) if not mask >> i & 1]
        right = [x for i, x in enumerate(free) if mask >> i & 1]
        if left and right:
            tall = max(column_height(left, m), column_height(right, m))
            if best is None or tall < best[0]:
                best = (tall, left, right)
    if best and best[0] <= budget:
        big = card_measure(card, WIDE_COLUMN + 28, roomy=True)
        return [[best[1], best[2]]], max(column_height(col, big, gap=14) for col in best[1:]) <= budget - 8
    # one page, with the question table or the AI list broken between the columns
    best = None
    for cut in range(1, len(units)):
        left, right = merge(units[:cut]), merge(units[cut:])
        tall = max(column_height(left, m), column_height(right, m))
        if tall <= budget and (best is None or tall < best[0]):
            best = (tall, left, right)
    if best:
        return [[best[1], best[2]]], False
    # more than one page: fill each column in turn
    cols = fill(budget)
    if len(cols) % 2:
        cols.append([])
    return [cols[i:i + 2] for i in range(0, len(cols), 2)], False


def channel_cards(channels, ev):
    """One card per channel: the ten questions, the AI found there, top complaints and the maturity notes.

    Two cards share a page wherever two fit, with the width split to suit them. A card that fits with no other gets pages of its own.
    """
    cards = []
    for ch in channels:
        if not (ch.get("questions") or ch.get("ai_inventory") or ch.get("top_complaints")):
            continue
        by_id = {q.get("id"): q for q in ch.get("questions") or [] if isinstance(q, dict)}
        questions = []
        if by_id:
            for qid, label, full in QUESTIONS:
                q = by_id.get(qid) or {}
                answer = str(q.get("answer") or "").strip()
                basis = q.get("basis", "unknown") if answer else "unknown"
                refs = [r for r in q.get("evidence") or []]
                questions.append({"id": qid, "label": label, "full": full, "answer": answer, "basis": basis, "basis_label": Q_BASIS.get(basis, basis),
                                  "how_to_see": q.get("how_to_see") or ("" if answer else "Not researched. Ask in discovery."),
                                  "refs": refs[:2], "more_refs": max(0, len(refs) - 2)})
        cells, hidden = {"exp": [], "ai": []}, {"exp": [], "ai": []}
        for key, block, dims in (("exp", "experience", EXP), ("ai", "ai", AI)):
            for k, label in dims:
                s = (ch.get(block) or {}).get(k) or {}
                if s.get("score") is None:
                    hidden[key].append(label)
                    continue
                c = cell(s)
                cells[key].append({"label": label, "cls": c["cls"], "txt": c["txt"], "note": s.get("note", ""),
                                   "basis": CELL_BASIS.get(s.get("basis"), ""), "refs": (s.get("evidence") or [])[:2]})
        inventory = []
        for a in ch.get("ai_inventory") or []:
            react = a.get("customer_reaction") or {}
            built = {"built": "built in-house", "bought": "bought", "mixed": "part built, part bought", "unknown": "build or buy not known"}.get(a.get("built_or_bought"), "")
            inventory.append({**a, "kind_label": {"customer_facing": "Customer-facing", "staff_side": "Staff-side"}.get(a.get("kind"), ""),
                              "built_label": built, "reaction": react, "refs": (a.get("evidence") or [])[:4],
                              "more_refs": max(0, len(a.get("evidence") or []) - 4)})
        card = {**ch, "questions": questions, "answered": sum(1 for q in questions if q["answer"]), "cells": cells, "hidden": hidden,
                "inventory": inventory, "complaints": ch.get("top_complaints") or [], "has_ai_field": "ai_inventory" in ch}
        card["height"] = card_height(card, PAIR_WIDTH / 2)
        cards.append(card)

    def split_for(i, j):
        """How cards i and j can share a page, as a pair of percentages. None when they cannot."""
        for x, y in CARD_SPLITS:
            if card_height(cards[i], PAIR_WIDTH * x / 100) <= CARD_BUDGET and card_height(cards[j], PAIR_WIDTH * y / 100) <= CARD_BUDGET:
                return (x, y)
        return None

    # the fewest pages: pair as many cards as will pair, and prefer neighbours
    lone = [i for i in range(len(cards)) if card_height(cards[i], PAIR_WIDTH * 0.58) > CARD_BUDGET]
    fits, memo = {}, {}

    def best(left):
        if not left:
            return (0, 0, ())
        if left not in memo:
            i, rest = left[0], left[1:]
            n, far, plan = best(rest)
            options = [(n + 1, far, ((i,),) + plan)]
            for j in rest:
                if (i, j) not in fits:
                    fits[(i, j)] = split_for(i, j)
                if fits[(i, j)]:
                    n, far, plan = best(tuple(x for x in rest if x != j))
                    options.append((n + 1, far + j - i, ((i, j),) + plan))
            memo[left] = min(options)
        return memo[left]

    # A card that needs more than one page may end on a single column. That column then shares its page with the first column
    # of the next long card, so no page is left half empty. `spare` is that waiting column.
    pages, spare = [], None

    def wide(card, cols, part, parts, roomy=False):
        return {"cards": [card], "wide": True, "cols": cols, "roomy": roomy, "part": part, "parts": parts}

    def flush():
        nonlocal spare
        if spare:
            pages.append(wide(spare["card"], [spare["cols"][0], []], spare["part"], spare["parts"]))
        spare = None
    for group in sorted(best(tuple(i for i in range(len(cards)) if i not in lone))[2] + tuple((i,) for i in lone)):
        if len(group) == 2:
            flush()
            pages.append({"cards": [cards[group[0]], cards[group[1]]], "wide": False, "split": fits[group], "part": 1, "parts": 1})
            continue
        card = cards[group[0]]
        parts, roomy = card_columns(card)
        cols = [c for pg in parts for c in pg if c]
        if spare and len(parts) > 1:
            cols = card_columns(card, first=WIDE_BUDGET - HALF_HEAD)  # its first column sits under a taller head, in half the width
            n_parts = 1 + math.ceil((len(cols) - 1) / 2)
            start = {"card": card, "wide": True, "half": True, "roomy": False, "cols": [cols[0]], "part": 1, "parts": n_parts}
            pages.append({**wide(card, [cols[0]], 1, n_parts), "mixed": True, "halves": [spare, start]})
            spare, rest = None, cols[1:]
        elif len(parts) > 1:
            flush()
            n_parts, rest = len(parts), cols
            pages.append(wide(card, rest[:2], 1, n_parts))
            rest = rest[2:]
        else:
            flush()
            pages.append(wide(card, parts[0], 1, 1, roomy))
            continue
        for k in range(0, len(rest), 2):
            part = pages[-1]["part"] + 1 if pages[-1]["cards"][0] is card else 2
            if len(rest[k:k + 2]) == 1:
                spare = {"card": card, "wide": True, "half": True, "roomy": False, "cols": rest[k:k + 1], "part": part, "parts": n_parts}
            else:
                pages.append(wide(card, rest[k:k + 2], part, n_parts))
    flush()
    return pages


def path_height(p, scale=1.0):
    """Estimated px height of one paper path. scale = how much larger the step text is than its smallest size."""
    cols = max(min(len(p["steps"]) + 1, 6), 2)
    room = (984 - 6 * (cols - 1)) / cols - 18
    size = 9.8 * scale
    line = size * 1.34

    def box(rows, channel, tag):
        body = sum(wrap_lines(r, room, size) * line for r in rows) + 2 * (len(rows) - 1)
        return 14 + max(17, wrap_lines([(channel, "b")], room - 23, 9.5) * 12.8) + 4 + body + (4 + line * tag if tag else 0)

    def tag_lines(s):
        """The tag and its evidence ids share one line when they fit. A long tag in a narrow box pushes the ids to a second line."""
        tag = text_px(str(s.get("basis_label") or "").upper(), 9, True) * 1.12 + 13 if s.get("basis_label") else 0
        refs = text_px(", ".join((s.get("evidence") or [])[:2]), 9) + 4 if s.get("evidence") else 0
        return 2 if tag and refs and tag + refs > room else 1
    boxes = [box([[("Customer:", "b"), (s.get("what_customer_does"), "")]] + ([[("Brand asks:", "b"), (s["what_brand_asks"], "")]] if s.get("what_brand_asks") else []),
                 s["channel"], tag_lines(s)) for s in p["steps"]]
    boxes.append(box([p.get("leaves_public_view_at") or "Not recorded."], "Public view ends", 0) + 2)
    grid = sum(max(row) for row in chunks(boxes, cols)) + 6 * (math.ceil(len(boxes) / cols) - 1)
    side = 12.8 + 3 + wrap_lines([(p.get("scenario"), "b")], 178, 12.5) * 15.7 + 4 + 12.8
    return max(grid, side) + 20


def prospect_score(dossier, idx, ev, key, dims, flag):
    """May the prospect page print this index? Only when asked for, well covered, and resting on prospect-safe evidence."""
    block = "experience" if key == "experience" else "ai"
    rows = {r["id"]: r for r in idx["channels"]}
    seen = total = 0
    safe = True
    for ch in dossier["channels"]:
        r = rows[ch["id"]]
        if r["excluded"]:
            continue
        total += len(dims)
        for k, _ in dims:
            s = (ch.get(block) or {}).get(k) or {}
            if s.get("score") is None:
                continue
            seen += 1
            if r[f"partial_{key}"]:
                continue  # this cell does not feed the overall number
            refs = s.get("evidence") or []
            if s.get("basis") == "inferred" or not refs or not all(ev.get(x, {}).get("prospect_safe") for x in refs):
                safe = False
    covered = seen / total if total else 0
    show = bool(dossier["prospect_view"].get(flag)) and idx[key] is not None and covered >= PROSPECT_COVERAGE and safe
    return {"show": show, "seen": seen, "total": total, "covered": covered, "safe": safe}


def coverage(dossier):
    """How many of the score cells are visible from outside. Shared with portal_summary.py."""
    def seen(block, dims):
        return sum(1 for ch in dossier["channels"] for k, _ in dims if ((ch.get(block) or {}).get(k) or {}).get("score") is not None)
    n = len(dossier["channels"])
    cov = {"exp_seen": seen("experience", EXP), "exp_total": n * len(EXP), "ai_seen": seen("ai", AI), "ai_total": n * len(AI)}
    cov["exp_ok"] = cov["exp_total"] > 0 and cov["exp_seen"] / cov["exp_total"] >= MIN_COVERAGE
    cov["ai_ok"] = cov["ai_total"] > 0 and cov["ai_seen"] / cov["ai_total"] >= MIN_COVERAGE
    return cov


def build_context(dossier, theme):
    facts = json.loads((ROOT / "framework" / "data" / "sprinklr-service-facts.json").read_text())
    caps = {c["id"]: {**c, "name": c["name"].split(" (")[0]} for c in facts["capabilities"]}  # short names for pills
    ev = {e["id"]: e for e in dossier["evidence"]}
    idx = gates.indexes(dossier)
    by_id = {c["id"]: c for c in idx["channels"]}
    val = vm.compute(dossier)
    sc = val["scenarios"]
    try:
        run_date = datetime.strptime(dossier["meta"]["run_date"], "%Y-%m-%d").date()
    except (ValueError, KeyError):
        run_date = datetime.now(timezone.utc).date()

    channels = []
    max_vol = max([(c.get("volume") or {}).get("base") or 0 for c in dossier["channels"]] + [1])
    for ch in dossier["channels"]:
        ci = by_id[ch["id"]]
        v = ch.get("volume") or {}
        channels.append({
            **ch,
            "type_label": CHANNEL_TYPE_LABEL.get(ch["type"], ch["type"]),
            "exp_cells": [cell((ch.get("experience") or {}).get(k)) for k, _ in EXP],
            "ai_cells": [cell((ch.get("ai") or {}).get(k)) for k, _ in AI],
            "exp_index": None if ci["experience"] is None else round(ci["experience"]),
            "ai_index": None if ci["ai"] is None else round(ci["ai"]),
            "exp_partial": ci["partial_experience"], "ai_partial": ci["partial_ai"],
            "in_index": not ci["excluded"], "index_note": ci["excluded_reason"], "weight_pct": round(100 * ci.get("weight_share", 0)),
            "vol_fmt": vm.count(v["base"]) if v.get("base") else "n/a",
            "vol_range": f"{vm.count(v['low'])}–{vm.count(v['high'])}" if v.get("base") else "",
            "vol_pct": round(100 * (v.get("base") or 0) / max_vol),
        })
    chan = {c["id"]: c for c in channels}

    def chan_name(cid):
        return chan[cid]["name"] if cid in chan else str(cid or "")

    e_i, a_i = idx["experience"] or 0, idx["ai"] or 0
    e_lvl, a_lvl = gates.exp_level(e_i), gates.ai_level(a_i)
    lever_rows = []
    top = max(sc["high"]["levers"].values()) or 1
    for k, label in val["lever_labels"].items():
        meta = val["lever_meta"][k]
        lever_rows.append({
            "label": label, "applies": meta["applies"], "reference": meta["reference"],
            "low": vm.money(sc["low"]["levers"][k]), "base": vm.money(sc["base"]["levers"][k]), "high": vm.money(sc["high"]["levers"][k]),
            "low_pct": round(100 * sc["low"]["levers"][k] / top), "base_pct": round(100 * sc["base"]["levers"][k] / top),
            "high_pct": round(100 * sc["high"]["levers"][k] / top),
            "rates": " / ".join(f"{sc[s_]['rates'][k]:.0%}" for s_ in vm.SCENARIOS),  # the rates used, overrides included
        })
    d = val["defaults"]
    overridden = set(val.get("unit_cost_overridden") or [])
    unit_rows = [{"label": CHANNEL_TYPE_LABEL.get(k, "AI-resolved contact"), "value": f"US${val['unit_costs'][k]:.2f}",
                  "basis": "set for this account" if k in overridden else "benchmark" if v["basis"] == "benchmark" else "assumption",
                  "source": v["source"]}
                 for k, v in d["cost_per_contact_usd"].items()]
    factor = val.get("unit_cost_factor", 1.0)
    unit_scale = f"US figures x {factor:.2f} for local agent cost, an assumption" if factor < 1 else ""
    value = {
        s: {"total": vm.money(sc[s]["total"]), "cost": vm.money(sc[s]["cost_to_serve"]), "contacts": vm.count(sc[s]["assisted_contacts"]),
            "agents": vm.count(sc[s]["agents_fte"]), "pct": f"{sc[s]['pct_of_cost']:.0%}", "ai_contacts": vm.count(sc[s]["ai_resolved_contacts"])}
        for s in vm.SCENARIOS
    }
    # The cover prints our estimate of assisted contacts from the same sum as every other page, so the two can never disagree.
    cover_facts = [{**f, "value": f"About {value['base']['contacts']}"}
                   if f.get("basis") == "estimate" and ASSISTED_LABEL.search(str(f.get("label") or "")) and re.search(r"\d", str(f.get("value") or ""))
                   else f for f in dossier["snapshot"]["facts"]]
    given, implied = sc["base"].get("agents_fte") or 0, sc["base"].get("agents_implied") or 0
    agents_implied = vm.count(implied) if given and implied and not (2 / 3 <= given / implied <= 1.5) else ""  # shown only when the two are far apart

    contacts = sorted(dossier["contacts"], key=lambda c: (c["priority"], ROLE_ORDER.get(c["deal_role"], 9)))
    for c in contacts:
        c["initials"] = initials(c.get("name"))
    centres = []
    for bc in dossier["buying_centres"]:
        centres.append({**bc, "people": [c for c in contacts if c["centre"] == bc["centre"]]})
    stray = [c for c in contacts if c["centre"] not in {b["centre"] for b in dossier["buying_centres"]}]
    if stray:
        centres.append({"centre": "Other", "what_they_own": "", "our_angle": "", "people": stray})

    # ---- outreach: one person per team first. A colleague in the same team waits 3 working days. In the same sequence
    # they get their own opener and the ask only. In another sequence they get that sequence's messages.
    # The plan is made once, for every sequence together. Page 2, the outreach pages and the kit all read this one plan.
    plans, first_names, send_place = send_plans(dossier["outreach"]["sequences"], contacts)
    sequences = [{**seq, "plan": plan["waves"], "later": plan["later"]} for seq, plan in zip(dossier["outreach"]["sequences"], plans)]
    # With no sequence that names its contacts there is no plan to count: fall back to one message per team with a priority-1 person.
    first_messages = len(first_names) if send_place else len({c["centre"] for c in contacts if c["priority"] == 1})
    # The kit lists an opener for everyone who gets a message: every priority-1 contact, and anyone else a sequence names.
    opener_rows = [{**c, "when": send_when(send_place.get(c["name"]))} for c in contacts if c["priority"] == 1 or c["name"] in send_place]
    # Each sequence lists who gets it, when, and their own opener: under the messages, or on a continuation page. Never dropped.
    # The body is written for the first people of a sequence. A colleague who waits gets their own opener and the ask only.
    by_name = {c["name"]: c for c in opener_rows}
    # Where a sequence starts on LinkedIn, the table prints how long each person's opener plus the Day 1 note is.
    note_chars = {(n["persona"], n["name"]): n for n in gates.linkedin_first_notes(dossier)}
    for seq in sequences:
        people = [by_name[n] for n in dict.fromkeys(seq.get("for_contacts") or []) if n in by_name]
        people.sort(key=lambda c: (send_place[c["name"]][0] != "wave", send_place[c["name"]][1]))
        waits = {n for wave in seq["plan"] if wave.get("ask_only") for n in wave["names"]}
        seq["people"] = [{**c, "gets": "Their opener and the ask only" if c["name"] in waits else "These messages",
                          "note_chars": (note_chars.get((seq["persona"], c["name"])) or {}).get("chars"),
                          "note_day": (note_chars.get((seq["persona"], c["name"])) or {}).get("day")} for c in people]
        seq["note"] = send_note(seq)
        seq["pages"] = sequence_pages_for(seq["steps"], seq["people"], seq["note"])
    # Every contact card says when that person gets a first message, and carries the warning the buying-centres page defines.
    for c in contacts:
        place = send_place.get(c["name"])
        c["when"] = send_when(place) if send_place and c["priority"] == 1 else ""
        c["day_one"] = bool(place) and place == ("wave", 0)
        c["verify"] = verify_tag(c)

    # ---- second wave: four people or fewer sit under the buying centres when both fit. Otherwise they keep pages of their own.
    later = [c for c in contacts if c["priority"] > 1]
    later_here = later if 0 < len(later) <= 4 and centres_height(centres) + 14 + later_height(later) <= PEOPLE_ROOM else []

    stages = []
    for st in dossier["journey"]["stages"]:
        bps = sorted(st["break_points"], key=lambda b: -b["severity"])
        stages.append({**st, "break_points": [{**b, "channel": chan_name(b["channel_id"]),
                                                "caps": [caps[c]["name"] for c in b["capability_ids"] if c in caps]} for b in bps]})
    all_bps = [b for st in stages for b in st["break_points"]]
    stage_name = {st["n"]: st["name"] for st in stages}
    stage_verdict = {st["n"]: st.get("verdict") for st in stages}

    gaps = sorted(dossier["gap_map"], key=lambda g: g["priority"])
    for no, g in enumerate(gaps, 1):
        g["no"] = no  # the number in the # column of the Entry points page. Every other page says "gap <no>"
        g["channel"] = chan_name(g["channel_id"])
        g["stage_name"] = stage_name.get(g.get("stage"), "")
        g["caps"] = [caps[c]["name"] for c in g["capability_ids"] if c in caps]
    for ep in dossier["entry_points"]:
        ep["caps"] = [caps[c]["name"] for c in ep["capability_ids"] if c in caps]
    pv = dossier["prospect_view"]
    for o in pv["opportunities"]:
        o["caps"] = [caps[c] for c in o["capability_ids"] if c in caps]
    pv_sources = []
    for block in (pv["strengths"], pv["observations"]):
        for item in block:
            for r in item["evidence"]:
                if r in ev and ev[r].get("source_url") not in {x.get("source_url") for x in pv_sources}:
                    pv_sources.append(ev[r])
    obs_by_stage = {}
    for o in pv["observations"]:
        obs_by_stage.setdefault(o["stage"], []).append(o)

    cov = coverage(dossier)
    # ---- contact cards
    # Day 1 people first, then those who wait, in the order they are messaged. So the first cards are the first messages.
    def send_order(c):
        place = send_place.get(c["name"])
        return (0, place[1]) if place and place[0] == "wave" else (1, 0)
    contact_pages = contact_pages_for(sorted((c for c in contacts if c["priority"] == 1), key=send_order))

    # ---- board agenda map
    board = None
    if "board_agenda" in dossier:
        used_in = {}
        for ep in dossier["entry_points"]:
            if ep.get("board_row"):
                used_in.setdefault(ep["board_row"], []).append(f"way in {ep.get('rank', '')}".strip())
        for g in gaps:
            if g.get("board_row"):
                used_in.setdefault(g["board_row"], []).append(f"gap {g['no']}")
        for t in dossier["why_now"]:
            if t.get("board_row"):
                used_in.setdefault(t["board_row"], []).append(f"trigger {t.get('date', '')}".strip())
        gap_no = {str(g.get("gap", "")).strip().lower(): g["no"] for g in gaps}
        rows = []
        for n, b in enumerate(dossier.get("board_agenda") or [], 1):
            use = b.get("sdr_use", "know_only")
            how = weakest_how(b.get("evidence"), ev)  # the weakest check among the records the row cites
            downgraded = use == "say" and (b.get("read") not in ("page", "uploaded") or how in ("summary", "not_checked"))
            if downgraded:
                use = "ask"  # a link we only saw in a summary is asked about, never stated
            seen_in, loose = [], []
            for x in b.get("linked") or []:
                if x in chan:
                    seen_in.append(chan[x]["name"])
                elif str(x).strip().lower() in gap_no:
                    seen_in.append(f"gap {gap_no[str(x).strip().lower()]}")
                else:
                    loose.append(str(x))
            seen_in += [u for u in used_in.get(n, []) if u not in seen_in]
            row = {**b, "n": n, "use": use, "use_label": SDR_USE.get(use, (use, ""))[0], "downgraded": downgraded,
                   "strength": LINK_STRENGTH.get(b.get("link_strength"), ("unknown", "Not rated")),
                   "seen_in": seen_in, "linked_text": loose,
                   "know": [str(x).strip() for x in (b.get("know_only") or []) if str(x).strip()][:2],  # background lines, never raised
                   "read_label": HOW_PLAIN.get(how) or READ.get(b.get("read"), ""),
                   "why_ask": "No validator checked the source, so ask." if how == "not_checked" else "We read a summary only, so ask."}
            metric = b.get("board_metric") or {}
            note = (f"Was “say”. {row['why_ask']}" if downgraded else f"Source: {row['read_label']}." if row["read_label"] else "")
            note += (" " + ", ".join((b.get("evidence") or [])[:3]) + (" +1" if len(b.get("evidence") or []) > 3 else "")) if b.get("evidence") else ""
            # each cell wrapped word by word in its column: 176, 175, 282, 88, 129, 193 and 104 px wide, less 8px of padding
            row["height"] = 14 + max(
                wrap_lines([(b.get("board_problem"), "b")], 168, 10.8) * 15.2,
                (wrap_lines(metric.get("name"), 167, 9.5) * 13.3 + wrap_lines([(metric.get("value"), "b")], 167, 13) * 15.6
                 + wrap_lines(metric.get("period"), 167, 9.5) * 13.3) if metric else 0,
                wrap_lines(b.get("service_link"), 274, 10.8) * 15.2
                + (wrap_lines([("Seen in:", "b"), (" · ".join(seen_in), "")], 274, 9.5) * 13.3 + 3 if seen_in else 0)
                + (wrap_lines([("We saw:", "b"), (" ".join(loose), "")], 274, 9.5) * 13.3 if loose else 0)
                + sum(wrap_lines([("Know only:", "b"), (x, "")], 274, 9.5) * 13.3 for x in row["know"]),
                wrap_lines(b.get("sprinklr_angle"), 185, 10.8) * 15.2, wrap_lines(b.get("owner"), 121, 10.8) * 15.2,
                19.3 + 3 + wrap_lines(note, 96, 9.5) * 13.3)
            rows.append(row)
        prios = dossier["snapshot"]["strategic_priorities"]
        prio_room = (1176 - 10 * (len(prios) - 1)) / max(len(prios), 1) - 22
        prio_height = 28 + 18 + max([wrap_lines([(p_.get("priority"), "b")], prio_room, 10.5) * 13.2 + 3 + wrap_lines(p_.get("so_what"), prio_room, 9.5) * 13.3
                                     for p_ in prios] + [0])
        # Rows per page by estimated height: all on one page when they fit. If not, the first page takes the extra row
        # (five rows split 3 + 2) and the priorities strip goes under the rows of the last page.
        tail = prio_height + 10 if prios else 0
        split = paginate_tail(rows, lambda r: r["height"], BOARD_ROOM, tail)
        # When the rows miss one page by less than the strip's own padding, the strip prints tight: a label, not a heading, and thin cards.
        tight = bool(prios) and len(split) > 1 and len(paginate_tail(rows, lambda r: r["height"], BOARD_ROOM, tail - 24)) == 1
        if tight:
            split = paginate_tail(rows, lambda r: r["height"], BOARD_ROOM, tail - 24)
        pages = [{"rows": pg, "priorities": False, "tight": tight} for pg in split] or [{"rows": [], "priorities": False, "tight": False}]
        if prios:
            pages[-1]["priorities"] = True
        board = {"rows": rows, "pages": pages, "by_n": {r["n"]: r for r in rows}, "uses": [SDR_USE[k] for k in ("say", "ask", "know_only")]}

    # ---- why-now page: one page when both columns fit. If not, page one is filled first and the rest goes to a second page
    upcoming = dossier.get("upcoming_dates") or []
    all_prios = dossier["snapshot"]["strategic_priorities"]
    hard_stops = hard_stop_rows(dossier["icp"]["hard_stops"])
    stop_count = hard_stop_count(hard_stops)

    def why_with(prios):
        return why_now_plan(dossier["why_now"], upcoming, prios, dossier["icp"]["scorecard"], hard_stops, stop_count,
                            set(board["by_n"]) if board else ())
    prios_here = [] if board else all_prios
    why = why_with(prios_here)
    # The priorities strip sits under the board rows. When only the strip pushes the board on to one more page, it moves
    # here instead, if it costs this page nothing: under the triggers, or on the second page that this page already needs.
    if board and all_prios and len(board["pages"]) > 1:
        rows_only = paginate_tail(board["rows"], lambda r: r["height"], BOARD_ROOM, 0)
        moved = why_with(all_prios)
        if len(rows_only) < len(board["pages"]) and bool(moved["second"]) == bool(why["second"]):
            board["pages"] = [{"rows": pg, "priorities": False, "tight": False} for pg in rows_only]
            prios_here, why = all_prios, moved
    why_split = bool(why["second"])
    names = [{"dates": "dates", "prios": "priorities", "stops": "hard stops"}[b] for b in why["second"]]
    # the headline of the second page, from what it holds: "Dates, priorities" + "and hard stops", or "Hard stops" alone
    why_lead = ", ".join(names[:-1]).capitalize()
    why.update(last=names[-1] if names else "", moved=" and ".join(n for n in names if n != "hard stops").capitalize())

    # everything the channel cards mark "not known", in one list for the open-questions page
    card_pages = channel_cards(channels, ev)
    unknown_rows, seen_cards = [], set()
    for pg in card_pages:
        for c in pg["cards"]:
            if c["id"] in seen_cards:
                continue
            seen_cards.add(c["id"])
            unknown_rows += [{"channel": c["name"], "label": q["full"], "how": q["how_to_see"]} for q in c["questions"] if not q["answer"]]
    unknown_cap = 14 if len(dossier.get("open_questions") or []) <= 6 else 8
    prospect = {"exp": prospect_score(dossier, idx, ev, "experience", EXP, "show_experience_score"),
                "ai": prospect_score(dossier, idx, ev, "ai", AI, "show_ai_score")}
    depth = gates.depth(dossier)
    has_depth = any(ch.get("questions") for ch in dossier["channels"])
    early_read = bool(has_depth and depth["early_read"])

    logo = None
    if theme.get("logo_path"):
        p = (ROOT / theme["logo_path"])
        if p.exists():
            mime = "image/svg+xml" if p.suffix == ".svg" else f"image/{p.suffix.lstrip('.')}"
            logo = f"data:{mime};base64,{base64.b64encode(p.read_bytes()).decode()}"

    # ---- what customers say
    voc = None
    if dossier.get("voice_of_customer") is not None:
        raw = dossier["voice_of_customer"]
        themes = sorted(raw.get("themes") or [], key=lambda t: (-(t.get("severity") or 0), {"common": 0, "recurring": 1, "occasional": 2}.get(t.get("frequency"), 3)))
        voc = {**raw,
               # A stage the journey page shows as "Not visible" is not printed beside a theme: the two pages would disagree
               "themes": [{**t, "channel": chan_name(t.get("channel_id")), "stage_name": stage_name.get(t.get("stage"), ""),
                           "stage": t.get("stage") if stage_verdict.get(t.get("stage"), "known") != "unknown" else None,
                           "sources_label": "" if not isinstance(t.get("source_count"), (int, float)) or isinstance(t.get("source_count"), bool)
                           else f"{t['source_count']:g} source{'' if t['source_count'] == 1 else 's'}"} for t in themes],
               "ratings": [{**r, "count_fmt": f"{r['review_count']:,}" if isinstance(r.get("review_count"), (int, float)) else ""} for r in raw.get("ratings") or []],
               "signals": [{**s, "kind": SIGNAL_KIND.get(s.get("source_kind"), "")} for s in sorted(raw.get("signals") or [], key=lambda s: str(s.get("date")), reverse=True)],
               "strengths": raw.get("strengths") or [], "not_searched": raw.get("not_searched") or []}
        voc["theme_pages"], voc["n_signals"], voc["n_strengths"] = voc_layout(voc)

    # ---- journey: the sub-heading says how the journey evidence was read. "Walked" only when a person ran a live test
    journey_hows = [str(ev[r].get("how_checked") or "not_checked") for st in (dossier.get("journey") or {}).get("stages") or []
                    for row in (st.get("break_points") or []) + (st.get("bright_spots") or []) for r in row.get("evidence") or [] if r in ev]
    opened = [h for h in journey_hows if h in ("page", "live_test")]
    if journey_hows and len(opened) == len(journey_hows):
        journey_basis = "Walked as a customer and read on public pages" if "live_test" in opened else "Read on public pages"
    elif opened:
        journey_basis = "Read from public pages and search summaries"
    elif journey_hows:
        journey_basis = "Read from search summaries"
    else:
        journey_basis = "Read from public sources"

    # ---- paper paths
    paths = []
    for p in (dossier.get("journey") or {}).get("paths") or []:
        steps = []
        for s in sorted(p.get("steps") or [], key=lambda s: s.get("n") or 0):
            how = weakest_how(s.get("evidence"), ev)
            # "Help page" means someone opened it. A step read from a search summary, or never checked, says so instead
            label = PATH_HOW.get(how) or PATH_BASIS.get(s.get("basis"), "")
            steps.append({**s, "channel": chan_name(s.get("channel_id")), "how": how, "basis_label": label, "opened": how not in PATH_HOW})
        paths.append({**p, "steps": steps})
    path_steps = [s for p in paths for s in p["steps"]]
    unopened = [s for s in path_steps if not s["opened"]]
    if path_steps and len(unopened) == len(path_steps):
        path_note = "Read from search summaries. Not opened. No step is invented. Each path stops where public view ends."
    elif unopened:
        path_note = "Steps tagged Summary or Not checked were not opened. No step is invented. Each path stops where public view ends."
    else:
        path_note = "Read from help pages, customer reports and live tests. No step is invented. Each path stops where public view ends."
    path_legend = [(label, PATH_GLOSS[label]) for label in PATH_GLOSS if any(s["basis_label"] == label for s in path_steps)]

    # a scenario with no path is named under the paths, so the reader knows it was not traced
    paths_missing = [x for x in dossier["journey"].get("scenarios") or [] if x not in {p.get("scenario") for p in paths}] if paths else []
    path_room = PATH_ROOM - (16 * math.ceil(len(paths_missing) / 2) + 6 if paths_missing else 0)
    if sum(len(label) + len(gloss) + 4 for label, gloss in path_legend) > 120:
        path_room -= 17  # a long key under the paths takes a second line
    path_pages = []
    for pg in paginate(paths, path_height, path_room):
        scale = next((k for k in PATH_SCALES if sum(path_height(p, k) for p in pg) <= path_room), 1.0)
        path_pages.append({"paths": pg, "scale": scale, "size": f"{9.8 * scale:.1f}"})
    for n, p in enumerate(paths, 1):
        p["no"] = n

    # ---- validation page
    how = gates.how_checked_counts(dossier)
    how_total = sum(how.values()) or 1
    how_rows = [{"key": k, "label": label, "gloss": gloss, "n": how.get(k, 0), "pct": round(100 * how.get(k, 0) / how_total)} for k, label, gloss in HOW_CHECKED]
    models = model_rows(dossier["meta"].get("models"))
    gate_rows = [{**g, "by": without_agent_codes(g.get("by"))} for g in dossier["meta"]["validation"].get("gates") or []]
    g7_run = any(re.match(r"\s*G7\b", str(g.get("gate") or ""), re.I) for g in gate_rows)  # when it is missing, the page says so

    # ---- discovery page: every scorecard row's ask line prints under the questions when both fit. Otherwise on a page of its own.
    score = scorecard(dossier, ev, caps, run_date)
    asked = {re.sub(r"\W+", " ", str(q.get("question") or "").lower()).strip(): n for n, q in enumerate(dossier["discovery_questions"], 1)}
    for r in score["ask_rows"]:
        r["same_as"] = asked.get(re.sub(r"\W+", " ", r["ask_line"].lower()).strip())
    tool_q_here = bool(score["ask_rows"]) and discovery_height(dossier["discovery_questions"]) + tool_questions_height(score["ask_rows"]) <= DISCOVERY_ROOM

    # ---- objections page: two do-not-say boxes of at most six lines. They sit beside the objections when both columns fit
    analysts = sorted({m for a in facts.get("analyst_recognition", [])
                       for m in re.findall(r"\b([A-Z][A-Za-z]+) (?:Wave|Magic Quadrant|MarketScape|Research)\b", str(a.get("what") or ""))})
    dns = do_not_say_boxes(dossier.get("do_not_say"), theme.get("brand_name"), analysts)
    dns_side = sum(50 + sum(lines(x, 64) * 14.8 + 3 for x in b["rows"]) + (14 if b["more"] else 0) for b in dns) + 10 * max(len(dns) - 1, 0)
    analyst_safe = citable_analyst_facts(facts)[:3]
    obj_left = 26 + 20 + sum(max(lines(f"“{o.get('objection')}”", 38), lines(o.get("response"), 78)) * 15.2 + 13 for o in dossier["objections"])
    obj_left += 10 + 50 + sum(lines(f"{a['what']} ({a.get('source_date')})", 122) * 13.3 + 3 for a in analyst_safe)  # printed in full
    dns_beside = dns_side <= SIDE_ROOM and obj_left <= SIDE_ROOM

    tests = []
    for n, t in enumerate(dossier["mystery_shop"], 1):
        tests.append({**t, "ref": t.get("id") or str(n), "who": WHO_CAN_RUN.get(t.get("who_can_run"), "")})

    for e in dossier["evidence"]:
        e["how_label"] = HOW_LABEL.get(e.get("how_checked"), "Not recorded" if "how_checked" not in e else str(e.get("how_checked")))

    return {
        "d": dossier, "theme": theme, "logo": logo, "caps": caps, "ev": ev, "chan": chan, "channels": channels,
        "EXP": EXP, "AI": AI, "EXP_LEVELS": EXP_LEVELS, "AI_LEVELS": AI_LEVELS,
        "exp_index": e_i, "ai_index": a_i, "exp_level": e_lvl, "ai_level": a_lvl,
        "exp_scored": idx["experience"] is not None, "ai_scored": idx["ai"] is not None,
        "index_covers": idx["covers"], "index_not_covered": idx["not_covered"], "early_read": early_read, "depth": depth,
        "value": value, "cover_facts": cover_facts, "agents_implied": agents_implied, "lever_rows": lever_rows, "unit_rows": unit_rows, "credibility_note": val["credibility_note"],
        "currency_note": val.get("currency_note", ""), "unit_scale": unit_scale,
        "loaded_cost": f"US${val['loaded_cost_per_agent_usd']:,.0f}",
        "contacts": contacts, "p1": [c for c in contacts if c["priority"] == 1], "centres": centres,
        "contact_pages": contact_pages, "why_split": why_split, "prios_here": prios_here, "why_lead": why_lead, "why": why,
        "hard_stops": hard_stops, "hard_stop_count": hard_stop_count(hard_stops), "play": play_steps(dossier),
        "strengths": strength_rows(dossier, ev), "path_note": path_note, "path_legend": path_legend, "journey_basis": journey_basis,
        "gap_scale": next((k for k in ENTRY_SCALES if gap_table_height(gaps, set(board["by_n"]) if board else (), k) <= ENTRY_ROOM), 1.0),
        "verify_title": any(c.get("title_conflict") for c in contacts),
        "stages": stages, "stage_name": stage_name, "all_bps": all_bps, "gaps": gaps,
        "sequence_pages": sequences, "first_messages": first_messages, "first_names": first_names, "opener_rows": opener_rows,
        "later_here": later_here, "later_pages": [] if later_here else [pg for pg in chunks(later, 8) if pg],
        "tool_q_here": tool_q_here, "tool_q_where": "Discovery page" if tool_q_here else "Tool questions page",
        "glossary": [g for g in GLOSSARY if g[0].lower() not in {str(x.get("term", "")).lower() for x in dossier.get("glossary") or []}
                     and not (g[0] == "Decision window" and not any("decision_window" in i for i in dossier.get("incumbents") or []))
                     and not (g[0] == "Paper path" and not (dossier.get("journey") or {}).get("paths"))],
        "evidence_pages": chunks(dossier["evidence"], 22), "coverage": cov, "prospect": prospect,
        "scorecard": score, "card_pages": card_pages, "q_basis_gloss": Q_BASIS_GLOSS,
        "unknown_rows": unknown_rows[:unknown_cap], "unknown_more": max(0, len(unknown_rows) - unknown_cap),
        "board": board, "voc": voc, "path_pages": path_pages, "paths_missing": paths_missing,
        "how_rows": how_rows, "how_total": sum(how.values()), "model_rows": models, "gate_rows": gate_rows, "connectors": dossier["meta"].get("connectors") or [],
        "reverify_by": dossier["meta"].get("reverify_by"), "tests": tests, "upcoming_dates": dossier.get("upcoming_dates") or [],
        "pv": pv, "pv_sources": pv_sources, "obs_by_stage": obs_by_stage,
        "facts": facts,
        "g7_run": g7_run, "analyst_safe": analyst_safe, "do_not_say": dns, "dns_beside": dns_beside,
        "channel_phrase": channel_phrase(dossier["channels"]),
        "channel_table_pages": paginate(channels, channel_row_height, CHANNEL_TABLE_ROOM) or [[]],
        "score_shown": prospect["exp"]["show"] or prospect["ai"]["show"],
        "obs_scale": obs_scale(obs_by_stage, prospect["exp"]["show"] or prospect["ai"]["show"]),
        "framing": framing_text(pv.get("framing"), prospect["exp"]["show"] or prospect["ai"]["show"]),
    }


def font_faces(theme):
    """Embed licensed brand font files, if the team has placed them in the theme's font folder."""
    if not theme.get("font_dir"):
        return ""
    folder = ROOT / theme["font_dir"]
    if not folder.is_dir():
        return ""
    weights = (("thin", 100), ("extralight", 200), ("light", 300), ("regular", 400), ("medium", 500), ("semibold", 600),
               ("extrabold", 800), ("xbold", 800), ("black", 900), ("bold", 700))
    out = []
    for f in sorted(folder.iterdir()):
        ext = f.suffix.lower().lstrip(".")
        if ext not in ("otf", "ttf", "woff", "woff2"):
            continue
        name = f.stem.lower().replace("-", "").replace("_", "").replace(" ", "")
        weight = next((w for key, w in weights if key in name), 400)
        style = "italic" if "italic" in name or name.endswith("it") else "normal"
        fmt = {"otf": "opentype", "ttf": "truetype", "woff": "woff", "woff2": "woff2"}[ext]
        data = base64.b64encode(f.read_bytes()).decode()
        out.append(f'@font-face {{ font-family: "{theme["font"]}"; font-weight: {weight}; font-style: {style}; '
                   f'src: url(data:font/{ext};base64,{data}) format("{fmt}"); }}')
    return "\n".join(out)


def outreach_md(ctx):
    d = ctx["d"]
    where = ctx.get("where") or {}
    # The kit is often read alone. It names every stop the brief holds before a send, with the page.
    first = "Do the five pre-send checks on page 2 of the brief first."
    if where.get("open"):
        first += f" Then close every box on {where['open']} that touches your message."
    if where.get("dns"):
        first += f" Read 'Do not say' on {where['dns']}."
    out = [f"# Outreach kit — {d['meta']['account']}", "",
           f"_Built {d['meta']['run_date']} by Account Radar. Internal. {first}_", "",
           f"**Positioning:** {d['outreach']['positioning']}", "", "## First lines by contact", "",
           "| Contact | Role | When | Hook | Opener |", "|---|---|---|---|---|"]
    for c in ctx["opener_rows"]:
        out.append(f"| {c['name']}, {c['title']} | {c['deal_role']} | {c['when']} | {c['hook']} | {c['opener']} |")
    out += ["", "## Before you send", "",
            "- Message one person per team first.",
            f"- A second colleague in the same team waits 3 working days. {COLLEAGUE_RULE}",
            "- Day numbers in a sequence count from the day you first message that person.",
            "- Never the same message to several colleagues on one day.",
            "- Priority 2: only after a first reply, or in week two. Priority 3: do not contact cold.",
            "- No value number in any message. " + ("Only the infographic carries the low-to-base range."
                                                   if ctx["pv"].get("show_value_band") else "The infographic shows no value number for this account.")]
    for seq in ctx["sequence_pages"]:
        out += ["", f"## Sequence — {seq['persona']}", "", f"For: {', '.join(seq['for_contacts']) or 'this persona'}", ""]
        if seq["plan"] and seq["plan"][0]["wait"]:
            out.append("- Message first: nobody from this sequence. A colleague in the same team goes first, in another sequence")
        for wave in seq["plan"]:
            when = ("Message first" if not wave["wait"]
                    else f"{wave['wait']} working days after the first message to their team, their own opener and the ask only" if wave.get("ask_only")
                    else f"{wave['wait']} working days after a colleague in another sequence, with these messages")
            out.append(f"- {when}: {', '.join(wave['names'])}")
        for rule in seq["later"]:
            out.append(f"- {rule['rule']}: {', '.join(rule['names'])}")
        counted = [c for c in seq["people"] if c.get("note_chars")]
        if counted:
            out.append(f"- Opener + Day {counted[0]['note_day']} note, in characters: " + ", ".join(f"{c['name']} {c['note_chars']}" for c in counted)
                       + f". LinkedIn allows {gates.NOTE_MAX}, and {gates.NOTE_FREE} on a free account")
        out += [""] if seq["plan"] or seq["later"] or counted else []
        for st in seq["steps"]:
            out.append(f"### Day {st['day']} · {st['channel'].title().replace('Linkedin', 'LinkedIn')}" + (f" · Subject: {st['subject']}" if st.get("subject") else ""))
            out += ["", "```", st["body"], "```", ""]
    return "\n".join(out) + "\n"


def warning_rows(warnings, budget=3, per_line=140):
    """The validator warnings that fit on the validation page: about three printed lines. Returns (rows, how many are left out).

    The count of warnings is not something an editor can shorten, so the page must hold any number of them.
    The full list is always in validation_report.json.
    """
    rows, used = [], 0
    for w in warnings:
        text = w if len(w) <= 2 * per_line else w[:2 * per_line - 1].rstrip() + "…"
        need = lines(text, per_line)
        if rows and used + need > budget:
            break
        rows.append(text)
        used += need
    return rows, len(warnings) - len(rows)


def validation_fit(ctx, report, warnings):
    """Fit the right column of the validation page. Returns (warning rows, warnings left out, print the note under the models).

    The gate notes are the writer's own words and the count of warnings is not theirs to shorten. So the warnings take
    the lines that are left, three at most, and the note under the model table goes first when the page is short.
    """
    code_rows = [("Code", f"Schema, sources, freshness, scores, maths. {len(report['errors'])} errors, {len(warnings)} warnings."),
                 ("Code", "Prospect content uses only facts checked on the page, by two sources or by live test. No people, no vendor names."),
                 ("You", "Five checks on page 2, before every send.")]
    if not ctx["g7_run"]:
        code_rows.append(("QA agents", "G7 not run. No completeness, plain-English or prospect-read check is recorded for this build."))
    rows = [(g.get("by"), g.get("note")) for g in ctx["gate_rows"]] + code_rows
    gates = 26 + 20 + sum(max(wrap_lines(note, 404, 10.8) * 15.2, wrap_lines(by, 150, 10.8) * 15.2, 18.5) + 9 for by, note in rows)  # 18.5 = the result pill
    models, connectors = ctx["model_rows"], ctx["connectors"]

    def lower(note):
        table = 34 + sum(wrap_lines(r["jobs"], 414, 9.8) * 13.8 + 5 for r in models) if models else 0
        own = any(r["model"] == "The run's own model" for r in models)
        table += 3 + (2 if own else 1) * 13.3 if note and len(models) > 1 else 0
        return max(table, 36 + 20.5 * len(connectors) if connectors else 0)
    for note in (True, False):
        for budget in (3, 2, 1):
            shown, more = warning_rows(warnings, budget)
            box = 36 + sum(lines(w, 140) * 13.3 + 3 for w in shown) + (13 if more else 0) if warnings else 0
            if gates + lower(note) + box + 9 * ((1 if box else 0) + (1 if lower(note) else 0)) <= VALIDATION_ROOM:
                return shown, more, note
    return (*warning_rows(warnings, 1), False)


def is_sample(path):
    """True for any dossier under accounts/_sample. Its outputs are tracked in a public repository."""
    return (ROOT / "accounts" / "_sample").resolve() in Path(path).resolve().parents


def clean_outputs(out):
    """Delete the last build, so a failed run can never leave an old PDF behind to be delivered."""
    if not out.is_dir():
        return
    for name in OUTPUT_FILES:
        (out / name).unlink(missing_ok=True)
    for stray in out.glob("*.pdf.tmp"):
        stray.unlink(missing_ok=True)
    shutil.rmtree(out / "shots", ignore_errors=True)


def dossier_sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    flags = {a for a in sys.argv[1:] if a.startswith("--")}
    if not args:
        sys.exit(__doc__)
    path = Path(args[0]).resolve()
    try:
        raw = path.read_bytes()  # read once: the fingerprint and the build must come from the same bytes
    except OSError as e:
        print(f"Build refused: cannot read {path}: {e.strerror or e}. Nothing was built.")
        sys.exit(1)
    out = path.parent / "out"
    clean_outputs(out)
    out.mkdir(exist_ok=True)
    build_report = {"dossier_sha256": hashlib.sha256(raw).hexdigest(), "validation_passed": False, "layout_passed": None,
                    "built_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "outputs": []}

    def write_report():
        (out / "build_report.json").write_text(json.dumps(build_report, indent=1) + "\n")

    try:
        dossier = json.loads(raw.decode("utf-8"))
    except UnicodeDecodeError as e:
        write_report()
        print(f"Build refused: the dossier is not UTF-8 text ({e.reason} at byte {e.start}). Old outputs were deleted. Nothing was built.")
        sys.exit(1)
    except json.JSONDecodeError as e:
        write_report()
        print(f"Build refused: the dossier is not valid JSON ({e}). Old outputs were deleted. Nothing was built.")
        sys.exit(1)
    if not isinstance(dossier, dict):
        write_report()
        print("Build refused: the dossier must be one JSON object. Old outputs were deleted. Nothing was built.")
        sys.exit(1)
    errors, warnings, stats = gates.validate(dossier, path.parent)
    report = {"dossier": str(path), "passed": not errors, "errors": errors, "warnings": warnings, "stats": stats}
    (path.parent / "validation_report.json").write_text(json.dumps(report, indent=1))
    build_report["validation_passed"] = not errors
    if errors and "--force" not in flags:
        write_report()
        print(f"Build refused: the dossier has {len(errors)} validation errors. Run engine/validate.py to see them.")
        print("Old outputs were deleted. Nothing was built.")
        sys.exit(1)

    theme = json.loads((HERE / "theme" / "sprinklr.json").read_text())
    sample = is_sample(path)
    if os.environ.get("NO_BRAND_ASSETS") or sample:  # for packs that will be committed to a public repository
        theme["logo_path"] = theme["logo_path_dark"] = theme["font_dir"] = None
        if sample and not os.environ.get("NO_BRAND_ASSETS"):
            print("Sample dossier: built without brand assets. Its outputs are tracked in a public repository.")
    env = Environment(loader=FileSystemLoader(HERE / "templates"), autoescape=select_autoescape(["html", "j2"]),
                      trim_blocks=True, lstrip_blocks=True)
    env.filters["score"] = score_text
    ctx = build_context(dossier, theme)
    ctx["report"] = report
    ctx["warn_rows"], ctx["warn_more"], ctx["models_note"] = validation_fit(ctx, report, warnings)
    ctx["css"] = env.get_template("base.css").render(theme=theme, font_faces=font_faces(theme))

    # The brief is rendered twice. The first pass shows which page each marked block lands on. The second prints those
    # numbers on page 2. The numbers add words to page 2 only, so no block moves to another page between the passes.
    ctx["where"] = {}
    ctx["where"] = page_refs(env.get_template("brief.html.j2").render(**ctx))
    built = []
    for tpl, name in (("brief.html.j2", "sdr-brief"), ("infographic.html.j2", "prospect-infographic")):
        html = env.get_template(tpl).render(**ctx)
        (out / f"{name}.html").write_text(html)
        built.append(name)
        build_report["outputs"].append(f"{name}.html")
    (out / "outreach-kit.md").write_text(outreach_md(ctx))
    build_report["outputs"].append("outreach-kit.md")

    if "--no-pdf" in flags:
        write_report()
        print(f"Built pack in {out} (no PDF, layout gate not run)")
        return
    write_report()  # layout_passed stays null until the layout gate has run
    r = subprocess.run(["node", str(HERE / "render.mjs"), str(out), *built], text=True)
    build_report["layout_passed"] = r.returncode == 0
    if r.returncode == 0:
        build_report["outputs"] += [f"{name}.pdf" for name in built]
    write_report()
    if r.returncode:
        print("Layout gate failed. No PDF was written. Shorten the text on the pages named above, then build again.")
        sys.exit(r.returncode)
    print(f"Built pack in {out}")


if __name__ == "__main__":
    main()
