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
WHO_CAN_RUN = {"anyone_anywhere": "Anyone, anywhere", "in_country": "Someone in the country", "real_customer": "Real customers only"}
SIGNAL_KIND = {"regulator": "Regulator", "ombudsman": "Ombudsman", "news": "News", "status_page": "Status page"}
PLACEHOLDER_VENDORS = {"", "not public", "unknown", "none", "not disclosed", "undisclosed", "not known", "n/a", "na", "tbc"}
CARD_BUDGET = 540  # px a half-page channel card may take. The estimate can be about 12px low, and 555px is the real room
DETAIL_BUDGET = 564  # px a detail card on the incumbent detail page may take. 578px is the real room
WIDE_BUDGET = 462  # px each column of a full-page channel card may take. 478px is the real room
OUTPUT_FILES = ("sdr-brief.html", "sdr-brief.pdf", "prospect-infographic.html", "prospect-infographic.pdf", "outreach-kit.md", "build_report.json")


def chunks(seq, n):
    seq = list(seq)
    return [seq[i:i + n] for i in range(0, len(seq), n)] or [[]]


def lines(text, per_line):
    """Rough count of printed lines for a text at a given number of characters per line."""
    return max(1, math.ceil(len(str(text or "")) / per_line))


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
                          "note": v.get("note", ""), "source": v.get("source", ""), "known": cls != "unk"})
        play = inc.get("play")
        review = inc.get("review_signal") or None
        row = {
            **inc, "n": n, "tool": tool, "basis_tag": basis if (tool["known"] or tool["candidate"]) else None,
            "grade": inc.get("evidence_grade") if (tool["known"] or tool["candidate"]) else None,
            "since_text": f"{SINCE_KIND.get(since.get('kind'), 'Since')} {since['date']}" if since.get("date") else "",
            "last_seen_text": inc.get("last_seen") or (basis or {}).get("newest") or "",
            "has_marks": bool(inc.get("vs_sprinklr")), "marks": marks,
            "has_window": "decision_window" in inc, "window_known": known_window,
            "window_text": f"{win.get('from')} to {win.get('to')}" if known_window and win.get("from") != win.get("to") else win.get("from") if known_window else "Unknown. Ask.",
            "window_basis": WINDOW_BASIS.get(win.get("basis"), ""), "window_confidence": win.get("confidence", ""),
            "window_note": "" if known_window else (f"In use since at least {since_year}." if since_year else ""),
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
    return {"rows": rows, "pages": pages, "timeline": timeline, "details": details, "detail_pages": detail_pages, "v2": v2,
            "criteria": CRITERIA, "grades": GRADES, "verdicts": [VERDICT[k] for k in ("sprinklr_ahead", "level", "incumbent_ahead", "unknown")],
            "plays": [PLAY[k] for k in ("displace", "sit_beside", "nurture", "leave_alone")]}


def channel_cards(channels, ev):
    """One card per channel: the ten questions, the AI found there, top complaints and the maturity notes."""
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

        # estimated height of each part, in px, at the card's text size. A little high on purpose.
        parts = {"q": 0, "ai": 30, "comp": 0, "sc": 0}
        if questions:
            parts["q"] = 16 + sum(lines((q["answer"] or ("Not known yet. To see it: " + q["how_to_see"])) + " " + " ".join(q["refs"]), 74) * 12.6 + 5.5 for q in questions)
        col = []
        for key in ("exp", "ai"):
            col.append(sum(lines(f"{c['label']}. {c['note']} {c['basis']}", 43) * 12.6 + 3 for c in cells[key]) + (lines("Not visible: " + ", ".join(hidden[key]), 43) * 12.6 + 3 if hidden[key] else 0))
        parts["sc"] = 17 + max(col)
        boxes = []
        for a in inventory:
            texts = [(a.get("where_it_appears") or ""), "The brand says it completes: " + "; ".join(a.get("says_it_completes") or []),
                     "Hands off when: " + (a.get("hands_off_when") or "")]
            texts += [f"Disclosed: {m.get('name')}: {m.get('value')} ({m.get('date')}). {m.get('definition')}" for m in a.get("disclosed_metrics") or []]
            texts += ["Customers: For: " + " Against: ".join(str(a["reaction"].get(k) or "") for k in ("for", "against")) + str(a["reaction"].get("sample_note") or "")]
            texts += [f"Not known: {u.get('question')} To see it: {u.get('how_to_see')}" for u in a.get("unknowns") or []]
            head = lines(f"{a.get('name')} Customer-facing  {a['built_label']} · {a.get('platform') or ''} · since {a.get('launched') or ''}", 92) * 14
            boxes.append(34 + head + sum(lines(t, 98) * 12.8 + 1.5 for t in texts if t))
        if boxes:
            parts["ai"] = 14 + sum(boxes)
        if card["complaints"]:
            parts["comp"] = lines("TOP COMPLAINTS " + " · ".join(f"{c.get('theme', '')} R0-00" for c in card["complaints"]), 100) * 12.6 + 2
        gaps = 7 * sum(1 for v in parts.values() if v)
        card["height"] = round(32 + sum(parts.values()) + gaps)
        # on a page of its own the card has two columns: questions left, AI right, scores in the shorter one
        left, right = parts["q"], parts["ai"] + parts["comp"] + (10 if parts["comp"] else 0)
        card["scores_left"] = left <= right
        card["wide_height"] = round(max(left + (parts["sc"] + 10 if card["scores_left"] else 0), right + (0 if card["scores_left"] else parts["sc"] + 10)))
        card["ai_height"] = round(14 + max(sum(boxes[0::2]), sum(boxes[1::2]))) if boxes else 0
        card["roomy"] = card["wide_height"] * 1.32 <= WIDE_BUDGET  # room for larger type when the card has a page of its own
        cards.append(card)

    # two cards per page when both fit. A long card gets a page of its own, and a very long one gets two.
    light = [c for c in cards if c["height"] <= CARD_BUDGET]
    pages = []
    for i in range(0, len(light), 2):
        pair = light[i:i + 2]
        pages.append({"cards": pair, "wide": len(pair) == 1, "part": "all"})
    for c in cards:
        if c["height"] <= CARD_BUDGET:
            continue
        if c["wide_height"] <= WIDE_BUDGET or not c["inventory"]:
            pages.append({"cards": [c], "wide": True, "part": "all"})
        else:
            pages += [{"cards": [c], "wide": True, "part": "first"}, {"cards": [c], "wide": True, "part": "ai"}]
    order = {c["id"]: n for n, c in enumerate(cards)}
    pages.sort(key=lambda p: (order[p["cards"][0]["id"]], p["part"] == "ai"))
    return pages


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

    contacts = sorted(dossier["contacts"], key=lambda c: (c["priority"], ROLE_ORDER.get(c["deal_role"], 9)))
    for c in contacts:
        c["initials"] = initials(c.get("name"))
    centres = []
    for bc in dossier["buying_centres"]:
        centres.append({**bc, "people": [c for c in contacts if c["centre"] == bc["centre"]]})
    stray = [c for c in contacts if c["centre"] not in {b["centre"] for b in dossier["buying_centres"]}]
    if stray:
        centres.append({"centre": "Other", "what_they_own": "", "our_angle": "", "people": stray})

    stages = []
    for st in dossier["journey"]["stages"]:
        bps = sorted(st["break_points"], key=lambda b: -b["severity"])
        stages.append({**st, "break_points": [{**b, "channel": chan_name(b["channel_id"]),
                                                "caps": [caps[c]["name"] for c in b["capability_ids"] if c in caps]} for b in bps]})
    all_bps = [b for st in stages for b in st["break_points"]]
    stage_name = {st["n"]: st["name"] for st in stages}

    gaps = sorted(dossier["gap_map"], key=lambda g: g["priority"])
    for g in gaps:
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
    # ---- contact cards: six to a page, or three taller ones when any card on the page is long
    def contact_height(c):
        h = 8 + 36 + (12 if len(f"{c.get('title', '')} · {c.get('location') or ''}") > 62 else 0) + 27
        h += sum(lines(x, 66) * 13.4 for x in (c.get("care_about") or [])[:3]) + lines("HOOK  " + str(c.get("hook") or ""), 66) * 13.4
        h += 28 + lines(c.get("opener"), 54) * 15.2
        h += lines(f"Best channel: {c.get('best_channel') or ''} · Avoid: " + " ".join(c.get("avoid") or []), 70) * 12.8 + 30
        return h
    first_wave, contact_pages = [c for c in contacts if c["priority"] == 1], []
    while first_wave:
        take = 6 if all(contact_height(c) <= 266 for c in first_wave[:6]) else 3  # each of the two rows is 273px high
        contact_pages.append({"cards": first_wave[:take], "rows": 2 if take == 6 else 1})
        first_wave = first_wave[take:]

    # ---- why-now page: when either column is too tall, dates, priorities and hard stops move to a second page
    upcoming = dossier.get("upcoming_dates") or []
    prios_here = [] if "board_agenda" in dossier else dossier["snapshot"]["strategic_priorities"]
    left = 46 + sum(max(lines(t.get("what"), 37), lines(t.get("so_what"), 43), lines(t.get("type"), 15) + (0.85 if t.get("board_row") else 0)) * 14.8 + 13
                    for t in dossier["why_now"])
    if upcoming:
        left += 56 + sum(max(lines(u.get("event"), 56), lines(u.get("use"), 58)) * 14.8 + 9 for u in upcoming)
    if prios_here:
        per_row = min(len(prios_here), 3)
        left += 34 + sum(max(lines(p_.get("priority"), 40 * 3 / per_row) * 13.6 + lines(p_.get("so_what"), 46 * 3 / per_row) * 12.4 for p_ in row) + 27
                         for row in chunks(prios_here, per_row))
    right = 26 + sum(11 + lines(l.get("reason"), 48) * 12.4 + 9 for l in dossier["icp"]["scorecard"])
    right += 36 + sum(lines(f"{h.get('stop')}. {h.get('note')}", 62) * 13.2 + 2 for h in dossier["icp"]["hard_stops"])
    why_split = left > 572 or right > 572  # 580px is the real room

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

    # ---- board agenda map
    board = None
    if "board_agenda" in dossier:
        used_in = {}
        for ep in dossier["entry_points"]:
            if ep.get("board_row"):
                used_in.setdefault(ep["board_row"], []).append(f"way in {ep.get('rank', '')}".strip())
        for n, g in enumerate(gaps, 1):
            if g.get("board_row"):
                used_in.setdefault(g["board_row"], []).append(f"gap {n}")
        for t in dossier["why_now"]:
            if t.get("board_row"):
                used_in.setdefault(t["board_row"], []).append(f"trigger {t.get('date', '')}".strip())
        gap_no = {str(g.get("gap", "")).strip().lower(): n for n, g in enumerate(gaps, 1)}
        rows = []
        for n, b in enumerate(dossier.get("board_agenda") or [], 1):
            use = b.get("sdr_use", "know_only")
            downgraded = use == "say" and b.get("read") not in ("page", "uploaded")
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
                   "seen_in": seen_in, "linked_text": loose, "read_label": READ.get(b.get("read"), "")}
            metric = b.get("board_metric") or {}
            row["height"] = 13 + max(
                lines(b.get("board_problem"), 24) * 15,
                lines(metric.get("name"), 30) * 12.4 + 16 + lines(metric.get("period"), 30) * 12.4,
                lines(b.get("service_link"), 46) * 15 + (lines("Seen in: " + " · ".join(seen_in), 56) * 12.4 + 3 if seen_in else 0)
                + (lines("We saw: " + " ".join(loose), 56) * 12.4 if loose else 0),
                lines(b.get("sprinklr_angle"), 32) * 15, lines(b.get("owner"), 18) * 15,
                22 + lines("Source: summary only. " + ", ".join((b.get("evidence") or [])[:3]) + " +1", 19) * 12.4)
            rows.append(row)
        prios = dossier["snapshot"]["strategic_priorities"]
        per_line = max(16, round((1176 - 10 * (len(prios) - 1)) / max(len(prios), 1) - 22) / 5.5)
        prio_height = 30 + max([lines(p_.get("priority"), per_line) * 13.4 + lines(p_.get("so_what"), per_line * 1.12) * 12.4 for p_ in prios] + [0]) + 22
        # rows per page by estimated height. The priorities strip goes on the last page, or on a page of its own.
        room = 478
        pages = [{"rows": pg, "priorities": False} for pg in paginate(rows, lambda r: r["height"], room)] or [{"rows": [], "priorities": False}]
        if prios:
            if sum(r["height"] for r in pages[-1]["rows"]) + prio_height > room:  # share the rows out, so no page holds the strip alone
                pages = [{"rows": pg, "priorities": False} for pg in paginate(rows, lambda r: r["height"], room - prio_height)]
            pages[-1]["priorities"] = True
        board = {"rows": rows, "pages": pages, "by_n": {r["n"]: r for r in rows}, "uses": [SDR_USE[k] for k in ("say", "ask", "know_only")]}

    # ---- what customers say
    voc = None
    if dossier.get("voice_of_customer") is not None:
        raw = dossier["voice_of_customer"]
        themes = sorted(raw.get("themes") or [], key=lambda t: (-(t.get("severity") or 0), {"common": 0, "recurring": 1, "occasional": 2}.get(t.get("frequency"), 3)))
        voc = {**raw,
               "themes": [{**t, "channel": chan_name(t.get("channel_id")), "stage_name": stage_name.get(t.get("stage"), "")} for t in themes],
               "ratings": [{**r, "count_fmt": f"{r['review_count']:,}" if isinstance(r.get("review_count"), (int, float)) else ""} for r in raw.get("ratings") or []],
               "signals": [{**s, "kind": SIGNAL_KIND.get(s.get("source_kind"), "")} for s in sorted(raw.get("signals") or [], key=lambda s: str(s.get("date")), reverse=True)],
               "strengths": raw.get("strengths") or [], "not_searched": raw.get("not_searched") or []}

    # ---- paper paths
    paths = []
    for p in (dossier.get("journey") or {}).get("paths") or []:
        steps = [{**s, "channel": chan_name(s.get("channel_id")),
                  "basis_label": {"help_page": "Help page", "customer_reported": "Customers say", "live_test": "Live test"}.get(s.get("basis"), "")}
                 for s in sorted(p.get("steps") or [], key=lambda s: s.get("n") or 0)]
        paths.append({**p, "steps": steps})

    def path_height(p):
        per_row = 5 if len(p["steps"]) > 6 else max(len(p["steps"]), 1)
        chars = max(18, round(150 / (per_row + 1)))
        tallest = max([lines(s.get("what_customer_does"), chars) + lines(s.get("what_brand_asks"), chars) for s in p["steps"]] + [lines(p.get("leaves_public_view_at"), chars), 2])
        return math.ceil(len(p["steps"]) / 6 or 1) * (tallest * 12.5 + 48) + 14

    # ---- validation page
    how = gates.how_checked_counts(dossier)
    how_total = sum(how.values()) or 1
    how_rows = [{"key": k, "label": label, "gloss": gloss, "n": how.get(k, 0), "pct": round(100 * how.get(k, 0) / how_total)} for k, label, gloss in HOW_CHECKED]
    model_groups = {}
    for agent, setting in (dossier["meta"].get("models") or {}).items():
        model_groups.setdefault(str(setting), []).append(str(agent).split("-")[0])
    model_rows = sorted(model_groups.items(), key=lambda kv: (-len(kv[1]), kv[0]))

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
        "value": value, "lever_rows": lever_rows, "unit_rows": unit_rows, "credibility_note": val["credibility_note"],
        "currency_note": val.get("currency_note", ""), "unit_scale": unit_scale,
        "loaded_cost": f"US${val['loaded_cost_per_agent_usd']:,.0f}",
        "contacts": contacts, "p1": [c for c in contacts if c["priority"] == 1], "centres": centres,
        "contact_pages": contact_pages, "why_split": why_split, "prios_here": prios_here,
        "stages": stages, "stage_name": stage_name, "all_bps": all_bps, "gaps": gaps,
        "sequence_pages": dossier["outreach"]["sequences"],
        "later_pages": [pg for pg in chunks([c for c in contacts if c["priority"] > 1], 8) if pg],
        "glossary": [g for g in GLOSSARY if g[0].lower() not in {str(x.get("term", "")).lower() for x in dossier.get("glossary") or []}
                     and not (g[0] == "Decision window" and not any("decision_window" in i for i in dossier.get("incumbents") or []))
                     and not (g[0] == "Paper path" and not (dossier.get("journey") or {}).get("paths"))],
        "evidence_pages": chunks(dossier["evidence"], 22), "coverage": cov, "prospect": prospect,
        "scorecard": scorecard(dossier, ev, caps, run_date), "card_pages": card_pages, "q_basis_gloss": Q_BASIS_GLOSS,
        "unknown_rows": unknown_rows[:unknown_cap], "unknown_more": max(0, len(unknown_rows) - unknown_cap),
        "board": board, "voc": voc, "path_pages": paginate(paths, path_height, 500),
        "how_rows": how_rows, "how_total": sum(how.values()), "model_rows": model_rows, "connectors": dossier["meta"].get("connectors") or [],
        "reverify_by": dossier["meta"].get("reverify_by"), "tests": tests, "upcoming_dates": dossier.get("upcoming_dates") or [],
        "pv": pv, "pv_sources": pv_sources, "obs_by_stage": obs_by_stage,
        "facts": facts,
        "analyst_safe": [a for a in facts.get("analyst_recognition", []) if "NOT" not in a["what"] and "not included" not in a["what"]][:3],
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
    out = [f"# Outreach kit — {d['meta']['account']}", "",
           f"_Built {d['meta']['run_date']} by Account Radar. Internal. Do the five pre-send checks first._", "",
           f"**Positioning:** {d['outreach']['positioning']}", "", "## First lines by contact", "",
           "| Contact | Role | Hook | Opener |", "|---|---|---|---|"]
    for c in ctx["p1"]:
        out.append(f"| {c['name']}, {c['title']} | {c['deal_role']} | {c['hook']} | {c['opener']} |")
    for seq in d["outreach"]["sequences"]:
        out += ["", f"## Sequence — {seq['persona']}", "", f"For: {', '.join(seq['for_contacts']) or 'this persona'}", ""]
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
    out = path.parent / "out"
    clean_outputs(out)
    out.mkdir(exist_ok=True)
    raw = path.read_bytes()  # read once: the fingerprint and the build must come from the same bytes
    build_report = {"dossier_sha256": hashlib.sha256(raw).hexdigest(), "validation_passed": False, "layout_passed": None,
                    "built_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "outputs": []}

    def write_report():
        (out / "build_report.json").write_text(json.dumps(build_report, indent=1) + "\n")

    try:
        dossier = json.loads(raw)
    except json.JSONDecodeError as e:
        write_report()
        print(f"Build refused: the dossier is not valid JSON ({e}). Old outputs were deleted. Nothing was built.")
        sys.exit(1)
    errors, warnings, stats = gates.validate(dossier)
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
    ctx = build_context(dossier, theme)
    ctx["report"] = report
    ctx["warn_rows"], ctx["warn_more"] = warning_rows(warnings)
    ctx["css"] = env.get_template("base.css").render(theme=theme, font_faces=font_faces(theme))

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
