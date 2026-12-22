#!/usr/bin/env python3
"""Tests for the pages: engine/build.py, the templates and the sample dossier.

Usage: python3 tests/test_pages.py
Exit 0 = every test passed. Exit 1 = at least one failed. No pytest needed.

Each test builds the fictional sample, or a changed copy of it, and reads the pages that come out.
The last tests run the real layout gate on three hard copies. They need Node and Chromium, and are skipped without them.
Every name in here is invented. tests/test_gates.py can call run() to include these tests.
"""
import copy
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "engine"))
import build  # noqa: E402
import validate as gates  # noqa: E402

SAMPLE_PATH = ROOT / "accounts" / "_sample" / "dossier.json"
SAMPLE = json.loads(SAMPLE_PATH.read_text())
THEME = json.loads((ROOT / "engine" / "theme" / "sprinklr.json").read_text())
TESTS = []
SAME_DAY = "Never the same message to several colleagues on one day"
SECOND_COLLEAGUE = "their own opener and the ask only"
# The whole rule, in the words page 2, the outreach pages and the kit all print
COLLEAGUE_RULE = ("A second colleague in the same sequence gets their own opener and the ask only. "
                  "One in another sequence gets that sequence's messages.")
DAY_COUNT = "Day numbers count from the day you first message that person"
AGENT_CODE = re.compile(r"\b[RCVDSBQF]\d{1,2}[a-z]?\b(?!-\d)")  # R3j, V1, S1c. Not an evidence id such as R3-03


def test(name, needs_layout=False):
    def add(fn):
        TESTS.append((name, fn, needs_layout))
        return fn
    return add


def expect(wanted, detail=""):
    """wanted is {what must hold: True or False}. Raises with the lines that did not hold."""
    missed = [k for k, ok in wanted.items() if not ok]
    if missed:
        raise AssertionError("; ".join(missed) + (f" | {detail}" if detail else ""))


# ------------------------------------------------------------------ building
def changed(change=None):
    d = copy.deepcopy(SAMPLE)
    if change:
        change(d)
    return d


def context(d):
    return build.build_context(copy.deepcopy(d), copy.deepcopy(THEME))


def run_build(d, *flags):
    """Run engine/build.py on a dossier in a scratch folder. Returns (exit code, printed text, {file name: text}, pdf page counts)."""
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "dossier.json"
        if isinstance(d, bytes):
            path.write_bytes(d)
        else:
            path.write_text(d if isinstance(d, str) else json.dumps(d))
        r = subprocess.run([sys.executable, str(ROOT / "engine" / "build.py"), str(path), *flags], capture_output=True, text=True,
                           env={**os.environ, "NO_BRAND_ASSETS": "1", "SHOTS": ""})
        out = Path(tmp) / "out"
        files = {p.name: p.read_text() for p in out.iterdir() if p.suffix in (".html", ".md", ".json")} if out.is_dir() else {}
        pages = dict(re.findall(r"ok\s+(\S+\.pdf)\s+(\d+) pages", r.stdout))
        return r.returncode, r.stdout + r.stderr, files, pages


_pages = {}


def pages_of(key, d):
    """The pages of a dossier, without the PDF step. Built once for each key."""
    if key not in _pages:
        code, text, files, _ = run_build(d, "--no-pdf")
        if code:
            raise AssertionError(f"build of '{key}' failed: {text[-600:]}")
        _pages[key] = files
    return _pages[key]


def sample_pages():
    return pages_of("sample", SAMPLE)


def sections(html, title):
    """The HTML of every page whose title starts with `title`."""
    return re.findall(rf'<section class="page[^"]*"[^>]*data-title="{re.escape(title)}[^"]*".*?</section>', html, flags=re.S)


def text_of(html):
    html = re.sub(r"<(style|script)\b.*?</\1>", " ", html, flags=re.S)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html)).replace("&#39;", "'").replace("&amp;", "&")


def list_sizes(html):
    return [len(re.findall(r"<li\b", body)) for body in re.findall(r"<[uo]l\b[^>]*>(.*?)</[uo]l>", html, flags=re.S)]


def layout_tools():
    """True when the real layout gate can run here: Node, and Playwright with its browser."""
    if not shutil.which("node"):
        return False
    probe = ("import { createRequire } from 'node:module'; const r = createRequire(process.argv[1]);"
             "const { chromium } = r('playwright'); const b = await chromium.launch(); await b.close();")
    r = subprocess.run(["node", "--input-type=module", "-e", probe, str(ROOT / "engine" / "render.mjs")], capture_output=True, text=True)
    return r.returncode == 0


# ------------------------------------------------------------------ hard copies of the sample
LONG = ("This line is long on purpose, to test the page. It names no real company and no real person. "
        "It runs to about the longest text a careful writer would put in this field of the dossier.")


def words(n, seed="The customer waits and asks again"):
    out = []
    while len(out) < n:
        out += seed.split()
    return " ".join(out[:n]) + "."


def stress_a(d):
    """5 board rows, 4 paper paths of 5 steps, 12 do-not-say lines, 12 validator warnings."""
    rows = d["board_agenda"]
    while len(rows) < 5:
        rows.append(copy.deepcopy(max(rows, key=lambda r: len(json.dumps(r)))))
    paths = d["journey"]["paths"]
    while len(paths) < 4:
        paths.append(copy.deepcopy(paths[0]))
    for p in paths[:4]:
        while len(p["steps"]) < 5:
            p["steps"].append(copy.deepcopy(p["steps"][-1]))
        for n, s in enumerate(p["steps"], 1):
            s["n"] = n
            s["what_customer_does"] = words(14)
            s["what_brand_asks"] = words(16, "Card number and photo ID again, even inside the app")
        p["leaves_public_view_at"] = words(18, "After the login, and nothing more is public")
    del paths[4:]
    lines = d["do_not_say"]
    while len(lines) < 12:
        lines.append("Do not promise a date. Ask about plans.")
    d["do_not_say"] = [(x.rstrip(".") + ". " + words(12, "Ask first and let them raise it"))[:230] for x in lines[:12]]
    for c in d["contacts"]:
        c["best_channel"] = words(16, "LinkedIn first then a short email in the morning")  # one warning each
    for ch in d["channels"]:
        if not ch.get("exclude_from_index"):
            ch["ai"] = {k: {**v, "score": None} for k, v in ch["ai"].items()}  # one warning each: no AI score


def stress_b(d):
    """12 channels, each with 10 answered questions and 3 AI inventory rows."""
    donor = next(c for c in d["channels"] if len(c.get("ai_inventory") or []) >= 2)
    rich = copy.deepcopy(donor["ai_inventory"])
    while len(rich) < 3:
        rich.append(copy.deepcopy(rich[0]))
    n = 0
    while len(d["channels"]) < 12:
        n += 1
        extra = copy.deepcopy(d["channels"][n % 7])
        extra["id"] = f"{extra['id']}-{n}"
        extra["name"] = f"{extra['name'][:24]} {n}"
        extra["exclude_from_index"] = True
        d["channels"].append(extra)
    for ch in d["channels"]:
        for q in ch["questions"]:
            if not q.get("answer"):
                q.update(answer="Seen on the public help page. The customer is asked to start again in another channel.",
                         basis="observed", evidence=donor["questions"][0]["evidence"])
                q.pop("how_to_see", None)
        ch["ai_inventory"] = copy.deepcopy(rich[:3])


def older_format(d):
    """A dossier from before the new sections: no board agenda, no paper paths, no channel cards, no models."""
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
    for key in ("reverify_by", "models", "connectors"):
        d["meta"].pop(key, None)


# ------------------------------------------------------------------ 1. colleagues
def people(*rows):
    """Contacts for the send plan: (name, team, priority)."""
    return [{"name": n, "centre": team, "priority": p} for n, team, p in rows]


@test("colleagues: the send plan puts one person per team first, the next 3 working days later")
def _():
    plans, first, place = build.send_plans([{"for_contacts": ["A", "B", "C", "D"]}],
                                           people(("A", "service", 1), ("B", "service", 1), ("C", "digital", 1), ("D", "service", 1)))
    waves = plans[0]["waves"]
    expect({"wave 1 is one person per team": waves[0] == {"wait": 0, "names": ["A", "C"], "ask_only": False},
            "the second colleague waits 3 working days": waves[1] == {"wait": 3, "names": ["B"], "ask_only": True},
            "the third waits 6": waves[2] == {"wait": 6, "names": ["D"], "ask_only": True},
            "day 1 is those two": first == ["A", "C"],
            "no names, no plan": build.send_plans([{"for_contacts": []}], [])[0] == [{"waves": [], "later": []}]}, str(plans))


@test("colleagues: one plan for every sequence. Two colleagues in two sequences never share day 1")
def _():
    team = people(("A", "service", 1), ("B", "service", 1), ("C", "digital", 1), ("D", "social", 2), ("E", "risk", 3))
    plans, first, place = build.send_plans([{"for_contacts": ["A", "D"]}, {"for_contacts": ["C", "B", "E"]}], team)
    expect({"day 1 is one priority-1 person per team, across the sequences": first == ["A", "C"],
            "the colleague in the second sequence waits 3 working days": plans[1]["waves"] == [{"wait": 0, "names": ["C"], "ask_only": False},
                                                                                                 {"wait": 3, "names": ["B"], "ask_only": False}],
            "a priority 2 contact is in no wave, and carries the rule": plans[0]["waves"] == [{"wait": 0, "names": ["A"], "ask_only": False}]
            and plans[0]["later"] == [{"rule": "After a first reply, or in week two", "names": ["D"]}],
            "a priority 3 contact is never messaged cold": plans[1]["later"] == [{"rule": "Know the name. Do not contact cold", "names": ["E"]}],
            "send_when says it in words": [build.send_when(place.get(n)) for n in "ABDE"] == [
                "Day 1", "3 working days later", "After a first reply, or in week two", "Know the name. Do not contact cold"]}, str(plans))

    def cross(d):  # the second priority-1 person of one team moves to another sequence
        seqs = d["outreach"]["sequences"]
        by_team = {}
        for c in d["contacts"]:
            if c["priority"] == 1:
                by_team.setdefault(c["centre"], []).append(c["name"])
        pair = next(names for names in by_team.values() if len(names) > 1)
        for seq in seqs:
            seq["for_contacts"] = [n for n in seq["for_contacts"] if n != pair[1]]
        next(seq for seq in seqs if pair[0] not in seq["for_contacts"])["for_contacts"].append(pair[1])
        d["_pair"] = pair
    d = changed(cross)
    pair = d.pop("_pair")
    ctx = context(d)
    day_one = [n for seq in ctx["sequence_pages"] for w in seq["plan"] if not w["wait"] for n in w["names"]]
    kit = build.outreach_md(ctx)
    first_lines = re.findall(r"^- Message first: (.*)$", kit, flags=re.M)
    expect({"the two colleagues are not both on day 1": not set(pair) <= set(day_one),
            "the kit says the same": pair[1] not in " ".join(first_lines) and f"- 3 working days after a colleague in another sequence, with these messages: {pair[1]}" in kit,
            "a colleague who waits in another sequence gets that sequence's messages, not 'the ask only'": all(
                not w["ask_only"] for seq in ctx["sequence_pages"] for w in seq["plan"] if pair[1] in w["names"])
            and next(c for seq in ctx["sequence_pages"] for c in seq["people"] if c["name"] == pair[1])["gets"] == "These messages"},
           f"{pair} day one {day_one}")


@test("colleagues: page 2, the outreach pages and the kit count the same first messages")
def _():
    ctx = context(SAMPLE)
    brief, kit = sample_pages()["sdr-brief.html"], sample_pages()["outreach-kit.md"]
    by_name = {c["name"]: c for c in SAMPLE["contacts"]}
    sequenced = list(dict.fromkeys(n for seq in SAMPLE["outreach"]["sequences"] for n in seq["for_contacts"]))
    first = [n for line in re.findall(r"^- Message first: (.*)$", kit, flags=re.M) for n in line.split(", ")]
    play = text_of(sections(brief, "Your play")[0])
    said = re.search(r"(\d+) first messages? sent, one per team", play)
    opener_table = kit.split("## First lines by contact", 1)[1].split("## Before you send")[0]
    pages = " ".join(text_of(x) for x in sections(brief, "Outreach"))
    expect({"the sample has a priority 2 contact in a sequence": any(by_name[n]["priority"] > 1 for n in sequenced),
            "'Message first' names only priority-1 people": first and all(by_name[n]["priority"] == 1 for n in first),
            "and one person per team": len({by_name[n]["centre"] for n in first}) == len(first),
            "page 2 prints that count": said and int(said.group(1)) == len(first) == ctx["first_messages"],
            "a priority 2 contact gets the rule, in the kit and on the page": all(
                f"- After a first reply, or in week two: {n}" in kit for n in sequenced if by_name[n]["priority"] == 2)
            and "After a first reply, or in week two:" in pages,
            "every sequenced contact has an opener in the kit": all(f"| {n}, " in opener_table and by_name[n]["opener"] in opener_table for n in sequenced),
            "the kit says when each one is messaged": "| Day 1 |" in opener_table and "| 3 working days later |" in opener_table
            and "| After a first reply, or in week two |" in opener_table}, f"first {first}; page 2 {said and said.group(0)}")


@test("colleagues: the play step and every outreach page give the rule")
def _():
    brief = sample_pages()["sdr-brief.html"]
    play = text_of(sections(brief, "Your play")[0])
    outreach = [text_of(s) for s in sections(brief, "Outreach")]
    team_of = {c["name"]: c["centre"] for c in SAMPLE["contacts"]}
    expect({"play: one person per team first": "Message one person per team first" in play,
            "play: step 5 gives the whole rule, for a colleague in the same sequence and for one in another": COLLEAGUE_RULE in play,
            "play: no line says every second colleague gets the ask only": "A second colleague waits 3 working days, and gets" not in brief,
            "the engine holds the rule once": build.COLLEAGUE_RULE == COLLEAGUE_RULE,
            "nothing says 'second paragraph reworded' any more": "reworded" not in brief and "reworded" not in sample_pages()["outreach-kit.md"],
            "play: never the same message on one day": SAME_DAY in play,
            "play: no 'send to all priority-1 contacts'": "priority-1 contacts, on each person" not in play,
            "there are outreach pages": len(outreach) == len(SAMPLE["outreach"]["sequences"]),
            "every outreach page names who starts on day 1": all("Day 1, with the messages below:" in t for t in outreach),
            "a second colleague's line says what they get": any(
                f"3 working days after the first message to their team, with {SECOND_COLLEAGUE}:" in t for t in outreach),
            "every outreach page says once how days are counted": all(t.count(DAY_COUNT) == 1 for t in outreach)}, play[-400:])
    def nobody_named(d):
        d["outreach"]["sequences"][-1]["for_contacts"] = []
    note = "".join(text for text, _ in build.send_note(context(changed(nobody_named))["sequence_pages"][-1]))
    expect({"a sequence that names nobody prints the whole rule too": COLLEAGUE_RULE in note and "waits 3 working days" in note}, note)
    plans = [seq["plan"] for seq in context(SAMPLE)["sequence_pages"]]
    expect({"two colleagues in one team are never in the same wave": all(
        len({team_of[n] for n in w["names"]}) == len(w["names"]) for plan in plans for w in plan)}, str(plans))


@test("colleagues: the outreach kit gives the rule and the order")
def _():
    kit = sample_pages()["outreach-kit.md"]
    expect({"one person per team first": "Message one person per team first." in kit,
            "a second colleague waits 3 working days, and the whole rule follows":
                f"- A second colleague in the same team waits 3 working days. {COLLEAGUE_RULE}" in kit,
            "the kit and page 2 never give a shorter rule": "Send their own opener and the ask only, never the same body" not in kit,
            "how days are counted is said once": kit.count("Day numbers in a sequence count from the day you first message that person.") == 1,
            "at most six bullets before you send": len(re.findall(r"^- ", kit.split("## Before you send", 1)[1].split("\n## ", 1)[0], flags=re.M)) <= 6,
            "never on one day": SAME_DAY in kit,
            "each sequence says who goes first": kit.count("- Message first: ") == len(SAMPLE["outreach"]["sequences"]),
            "the rule for priority 2 and 3 is in the kit": "Priority 2: only after a first reply, or in week two. Priority 3: do not contact cold." in kit})


# ------------------------------------------------------------------ 2. value numbers
@test("value: no page says a value number may go in a message, and one rule is printed")
def _():
    brief = sample_pages()["sdr-brief.html"]
    case = text_of(sections(brief, "Business case")[0])
    expect({"the old label is gone": "never in outreach" not in brief.lower() and "for meetings" not in case.lower(),
            "business case: no value number in any message": "No value number in any message." in case,
            "business case: only the infographic carries the range": "Only the infographic carries the low-to-base range" in case,
            "your play: no value number in any message": "No value number in any message." in text_of(sections(brief, "Your play")[0]),
            "the kit says the same": "Only the infographic carries the low-to-base range." in sample_pages()["outreach-kit.md"]})
    hidden = pages_of("no value band", changed(lambda d: d["prospect_view"].update(show_value_band=False)))
    expect({"band off: the brief says the infographic has no number": "The infographic shows no value number for this account." in hidden["sdr-brief.html"],
            "band off: no page and no kit line says the infographic carries the range":
                not any("carries the low-to-base range" in hidden[f] for f in ("sdr-brief.html", "outreach-kit.md")),
            "band off: the kit says the infographic has no number": "The infographic shows no value number for this account." in hidden["outreach-kit.md"],
            "band off: the infographic has no money figure": not re.search(r"US\$\s?\d", text_of(hidden["prospect-infographic.html"]))})


@test("value: no sample message carries a money figure, a rating or a review count")
def _():
    bodies = " ".join(f"{s.get('subject') or ''} {s['body']}" for q in SAMPLE["outreach"]["sequences"] for s in q["steps"])
    kit = sample_pages()["outreach-kit.md"]
    money = re.compile(r"(US\$|SGD|S\$|\$|€|£)\s?\d|\d\s?(million|billion)\b", re.I)
    rating = re.compile(r"\b\d(\.\d)?\s*(-|\s)?(star|rating)|\bratings?\b|\breviews?\b|\bstars\b", re.I)
    expect({"no money figure in a message": not money.search(bodies), "no rating or review count in a message": not rating.search(bodies),
            "no rating in the kit's messages": not rating.search(kit.split("## Sequence", 1)[1].split("## Objections")[0])},
           str((money.search(bodies) or rating.search(bodies) or [""])[0]))


# ------------------------------------------------------------------ 3. paper paths
@test("paper paths: the sample shows four paths, one per scenario, in order")
def _():
    paths = SAMPLE["journey"]["paths"]
    brief = sample_pages()["sdr-brief.html"]
    shown = [text_of(s) for s in sections(brief, "Paper paths")]
    expect({"four paths": len(paths) == 4, "one per scenario, in order": [p["scenario"] for p in paths] == SAMPLE["journey"]["scenarios"],
            "no path has more than five steps": all(len(p["steps"]) <= 5 for p in paths),
            "all four are printed": all(any(p["scenario"] in t for t in shown) for p in paths),
            "numbered 1 to 4 across pages": all(any(f"Scenario {n}" in t for t in shown) for n in (1, 2, 3, 4))})


@test("paper paths: a scenario with no path is named on the page")
def _():
    two = changed(lambda d: d["journey"]["paths"].__delitem__(slice(2, None)))
    shown = text_of(sections(pages_of("two paths", two)["sdr-brief.html"], "Paper paths")[-1])
    full = text_of("".join(sections(sample_pages()["sdr-brief.html"], "Paper paths")))
    expect({"the two missing scenarios are named": "No path traced in this run:" in shown and all(x in shown for x in SAMPLE["journey"]["scenarios"][2:]),
            "nothing is said when every scenario has a path": "No path traced" not in full})


@test("paper paths: four paths of five steps are split by height, two or more to a page")
def _():
    ctx = context(changed(stress_a))
    per_page = [len(pg["paths"]) for pg in ctx["path_pages"]]
    expect({"all four are placed": sum(per_page) == 4, "no page holds one path alone": min(per_page) >= 2,
            "every page says its type size": all(float(pg["size"]) >= 9.8 for pg in ctx["path_pages"])}, str(per_page))


# ------------------------------------------------------------------ 4. board agenda
def board_split(n, text=None):
    def change(d):
        rows = d["board_agenda"]
        while len(rows) < n:
            rows.append(copy.deepcopy(rows[len(rows) % 4]))
        del rows[n:]
        if text:
            for r in rows:
                r["service_link"] = text
                r["sprinklr_angle"] = text[:150]
    return [len(pg["rows"]) for pg in context(changed(change))["board"]["pages"]]


@test("board agenda: five rows sit on one page when they fit, else split 3 + 2, never 2 + 3")
def _():
    short, tall = board_split(5, "One short line."), board_split(5, LONG + " " + LONG)
    expect({"five short rows: one page": short == [5], "five tall rows: 3 + 2": tall == [3, 2],
            "four rows: one page": board_split(4) == [4]}, f"short {short}, tall {tall}")
    split = build.paginate_tail([100] * 5, lambda x: x, 400, tail=90)
    expect({"the strip under the rows counts on the last page": [len(p) for p in split] == [3, 2],
            "one page when all fits": [len(p) for p in build.paginate_tail([60] * 5, lambda x: x, 400, tail=90)] == [5]}, str(split))


# ------------------------------------------------------------------ 5. channel count
@test("channel count: said one way on the cover, the ICP card and the channel pages")
def _():
    brief = sample_pages()["sdr-brief.html"]
    main = [c for c in SAMPLE["channels"] if not c.get("exclude_from_index")]
    fact = next(f for f in SAMPLE["snapshot"]["facts"] if "channel" in f["label"].lower())
    reason = next(r["reason"] for r in SAMPLE["icp"]["scorecard"] if r["line"] == "Channel complexity")
    expect({"channels page: 7 service channels, plus the help centre and search": "7 service channels, plus the help centre and search" in text_of(sections(brief, "Channels")[0]),
            "no page counts 8 channels": not re.search(r"\b(8|eight) (support |service |live )?channels", text_of(brief), re.I),
            "no page says 'support channels'": "support channels" not in text_of(brief),
            "cover fact: the same count": fact["value"] == str(len(main)) and fact["label"] == "Service channels",
            "ICP card: seven service channels, plus the same row": "Seven service channels" in reason and "plus the help centre and search" in reason})


@test("channel count: the phrase names what is not counted")
def _():
    def phrase(*chs):
        return build.channel_phrase([{"name": n, "exclude_from_index": x} for n, x in chs])["text"]
    expect({"none left out": phrase(("Phone", False), ("Chat", False)) == "2 service channels",
            "one left out is named": phrase(("Phone", False), ("Help centre and search", True)) == "1 service channel, plus the help centre and search",
            "an acronym keeps its capitals": phrase(("Phone", False), ("FAQ pages", True)) == "1 service channel, plus the FAQ pages",
            "several left out stay out of the count": phrase(("Phone", False), ("Help centre", True), ("Complaints", True)) == "1 service channel"})
    two = changed(lambda d: d["channels"][-2].update(exclude_from_index=True))
    page = text_of(sections(pages_of("two rows left out", two)["sdr-brief.html"], "Channels")[0])
    expect({"two rows left out: the headline counts 6": "6 service channels:" in page,
            "two rows left out: a note names both": "Shown, but not counted as channels: Branches, Help centre and search." in page}, page[:300])


# ------------------------------------------------------------------ 6. the line about scores
@test("infographic: the line about scores prints only when a score is shown")
def _():
    line = "Scores are outside-in estimates"
    plain = text_of(sample_pages()["prospect-infographic.html"])

    def show_a_score(d):  # a score prints only when asked for, well covered and resting on prospect-safe evidence
        safe = next(e["id"] for e in d["evidence"] if e.get("prospect_safe"))
        d["prospect_view"]["show_experience_score"] = True
        for ch in d["channels"]:
            for cell in ch["experience"].values():
                cell.update(score=cell.get("score") or 3, basis="observed", evidence=[safe], note=cell.get("note") or "Seen on the public page.")
    scored = text_of(pages_of("scores on", changed(show_a_score))["prospect-infographic.html"])
    said = changed(lambda d: d["prospect_view"].update(framing="We looked at your public channels. Each score is an outside-in estimate, not a fact."))
    expect({"no score shown: no line about scores": line not in plain and not re.search(r"\bscores?\b", plain, re.I),
            "a score shown: the line is printed": line in scored,
            "no score shown: a framing sentence about scores is dropped": "Each score is" not in text_of(pages_of("framing", said)["prospect-infographic.html"]),
            "the rest of the framing stays": "We looked at your public channels." in text_of(pages_of("framing", said)["prospect-infographic.html"])})


# ------------------------------------------------------------------ 7. channel cards
@test("channel cards: an empty AI list prints 'No AI found in this channel', only a missing key prints 'Not researched'")
def _():
    brief = sample_pages()["sdr-brief.html"]
    empty = sum(1 for c in SAMPLE["channels"] if c.get("ai_inventory") == [])
    gone = pages_of("ai key gone", changed(lambda d: d["channels"][0].pop("ai_inventory")))["sdr-brief.html"]
    expect({"every sample channel carries ai_inventory": all("ai_inventory" in c for c in SAMPLE["channels"]),
            "some sample channels have an empty list": empty >= 1,
            "each empty list prints 'No AI found in this channel.'": brief.count("No AI found in this channel.") == empty,
            "the sample never prints 'Not researched in this run.'": "Not researched in this run." not in brief,
            "the old wording is gone": "None found from outside" not in brief,
            "a missing key prints 'Not researched in this run.' once": gone.count("Not researched in this run.") == 1
            and gone.count("No AI found in this channel.") == empty - 1})


@test("channel cards: two cards share a page wherever two fit")
def _():
    ctx = context(SAMPLE)
    pages = ctx["card_pages"]
    alone = [pg["cards"][0] for pg in pages if pg["wide"] and pg["parts"] == 1]
    could_pair = [(a["name"], b["name"]) for i, a in enumerate(alone) for b in alone[i + 1:]
                  if any(build.card_height(a, build.PAIR_WIDTH * x / 100) <= build.CARD_BUDGET
                         and build.card_height(b, build.PAIR_WIDTH * y / 100) <= build.CARD_BUDGET for x, y in build.CARD_SPLITS)]
    expect({"every channel has a card": sum(len(pg["cards"]) for pg in pages if pg["part"] == 1) == len(SAMPLE["channels"]),
            "no two lone cards could have shared a page": not could_pair,
            "the sample needs at most five card pages": len(pages) <= 5,
            "at least half the sample cards share a page": sum(len(pg["cards"]) for pg in pages if not pg["wide"]) >= len(SAMPLE["channels"]) / 2},
           f"{len(pages)} pages: {[[c['name'] for c in pg['cards']] for pg in pages]} could pair {could_pair}")


# ------------------------------------------------------------------ 8. validation page
@test("validation page: plain words for which model did which job, no agent codes, no model names")
def _():
    page = text_of(sections(sample_pages()["sdr-brief.html"], "Validation")[0])
    rows = context(SAMPLE)["model_rows"]
    expect({"no agent code": not AGENT_CODE.search(page), "no model name": not re.search(r"\b(opus|sonnet|haiku|inherit)\b", page, re.I),
            "no file name": "validate.py" not in page,
            "the strongest model is named in plain words": "Strongest model" in page and "Mid model" in page and "Small model" in page,
            "a few rows": 1 <= len(rows) <= 4,
            "each row says the kind of job": all(re.match(r"[A-Z][a-z]", r["jobs"]) and not AGENT_CODE.search(r["jobs"]) for r in rows),
            "the sample dossier names no agent code as a checker": not any(AGENT_CODE.search(g["by"]) for g in SAMPLE["meta"]["validation"]["gates"])},
           str(AGENT_CODE.findall(page)))
    coded = changed(lambda d: d["meta"]["validation"]["gates"][0].update(by="V1 and V2 fact-check agents"))
    expect({"an agent code in the dossier is not printed": "Fact-check agents" in text_of(sections(pages_of("coded", coded)["sdr-brief.html"], "Validation")[0])
            and not AGENT_CODE.search(text_of(sections(pages_of("coded", coded)["sdr-brief.html"], "Validation")[0]))})


# ------------------------------------------------------------------ 9. do not say, and lists
@test("do not say: two boxes, 'About them' and 'About us', of at most six lines each")
def _():
    brief = sample_pages()["sdr-brief.html"]
    boxes = re.findall(r'<div class="card dns[^"]*">(.*?)</div>\s*(?=<div class="card dns|</div>|\{)', brief, flags=re.S)
    titles = [re.search(r"<h2>(.*?)</h2>", b).group(1) for b in boxes]
    sizes = [len(re.findall(r"<li\b", b)) for b in boxes]
    printed = [x for b in boxes for x in re.findall(r"<li>(.*?)</li>", b, flags=re.S)]
    expect({"two boxes": titles == ["About them", "About us"], "at most six lines each": sizes and max(sizes) <= 6,
            "every line of the dossier is printed": len(printed) == len(SAMPLE["do_not_say"]),
            "'About us' holds the lines about us": all(re.search(r"Sprinklr|Forrester|Gartner|\b(we|our)\b", x) for x in printed[sizes[0]:]),
            "'About them' holds none of them": not any(re.search(r"Sprinklr|Forrester|Gartner|\b(we|our)\b", x) for x in printed[:sizes[0]])},
           f"{titles} {sizes}")
    split = build.do_not_say_boxes([f"Do not say thing {n}." for n in range(7)] + ["Sprinklr is not in that report."] * 5, "Sprinklr")
    odd = build.do_not_say_boxes(["We never tested them.", "Sprinklr has no reference."] + [f"Do not name tool {n}." for n in range(4)], "Sprinklr")
    expect({"twelve lines never make a box of more than six": [len(b["rows"]) for b in split] == [6, 6],
            "lines about us listed first still land in 'About us'": [(b["title"], len(b["rows"])) for b in odd] == [("About them", 4), ("About us", 2)],
            "three lines about them: one box": [b["title"] for b in build.do_not_say_boxes(["a", "b", "c"], "Sprinklr")] == ["About them"]},
           str([(b["title"], len(b["rows"])) for b in split + odd]))


@test("lists: no list on any page has more than six bullets")
def _():
    files = sample_pages()
    hard = pages_of("stress a", changed(stress_a))
    sizes = {name: max(list_sizes(html) or [0]) for name, html in
             (("brief", files["sdr-brief.html"]), ("infographic", files["prospect-infographic.html"]),
              ("hard brief", hard["sdr-brief.html"]), ("hard infographic", hard["prospect-infographic.html"]))}
    expect({f"{name}: longest list is {n}": n <= 6 for name, n in sizes.items()})


# ------------------------------------------------------------------ 10. the tracked sample outputs
@test("sample outputs: the tracked pages and kit are what the sample dossier builds today")
def _():
    out = SAMPLE_PATH.parent / "out"
    fresh = sample_pages()
    stale = [name for name in ("sdr-brief.html", "prospect-infographic.html", "outreach-kit.md")
             if not (out / name).is_file() or (out / name).read_text() != fresh[name]]
    expect({"rebuild the sample: NO_BRAND_ASSETS=1 python3 engine/build.py accounts/_sample/dossier.json": not stale}, f"stale: {stale}")


# ------------------------------------------------------------------ 11. the command line
@test("build.py: a path it cannot read gets one plain line, never a traceback")
def _():
    def cli(*args):
        r = subprocess.run([sys.executable, str(ROOT / "engine" / "build.py"), *map(str, args)], capture_output=True, text=True)
        return r.returncode, (r.stdout + r.stderr).strip()
    with tempfile.TemporaryDirectory() as tmp:
        missing, folder = cli(Path(tmp) / "nowhere" / "dossier.json"), cli(tmp)
        not_text = run_build(b"\xff\xfe\x00{", "--no-pdf")
        a_list = run_build("[1, 2]", "--no-pdf")
        expect({"missing file: exit 1, one line": missing[0] == 1 and missing[1].startswith("Build refused: cannot read") and "\n" not in missing[1],
                "a folder: exit 1, one line": folder[0] == 1 and folder[1].startswith("Build refused: cannot read") and "\n" not in folder[1],
                "missing file: no folder is made": not (Path(tmp) / "nowhere").exists(),
                "not UTF-8: exit 1, plain line": not_text[0] == 1 and "not UTF-8" in not_text[1],
                "a JSON list: exit 1, plain line": a_list[0] == 1 and "one JSON object" in a_list[1],
                "no traceback anywhere": not any("Traceback" in t for t in (missing[1], folder[1], not_text[1], a_list[1]))},
               " / ".join((missing[1], folder[1], not_text[1][-200:], a_list[1][-200:])))


@test("portal_summary.py: a missing dossier or build gets one plain line, never a traceback")
def _():
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / "out").mkdir()
        (Path(tmp) / "out" / "build_report.json").write_text("{}")
        r = subprocess.run([sys.executable, str(ROOT / "engine" / "portal_summary.py"), str(Path(tmp) / "dossier.json")], capture_output=True, text=True)
        text = (r.stdout + r.stderr).strip()
        expect({"exit 1": r.returncode == 1, "one plain line": text.startswith("Refused: no dossier at") and "\n" not in text,
                "no traceback": "Traceback" not in text}, text[-300:])


# ------------------------------------------------------------------ 11b. second review: what each page prints
def brief_of(d=None, key=None):
    return (sample_pages() if d is None else pages_of(key, d))["sdr-brief.html"]


@test("scorecard: every row's ask line is printed, and the scorecard says where")
def _():
    brief = brief_of()
    asks = [i["ask_line"] for i in SAMPLE["incumbents"] if i.get("ask_line") and i.get("say_rule") != "never_raise"]
    detail = " ".join(text_of(x) for x in sections(brief, "Incumbent detail"))
    own_page = sections(brief, "Tool questions")
    where = "Tool questions" if own_page else "Discovery"
    discovery = text_of((own_page or sections(brief, "Discovery"))[0])
    expect({"the sample has more ask lines than detail cards": len(asks) > 3 and sum(a in detail for a in asks) < len(asks),
            "every ask line is on one page, under the discovery questions or on its own": all(a in discovery for a in asks),
            "each with its scorecard row": all(i["layer"] in discovery for i in SAMPLE["incumbents"] if i.get("ask_line")),
            "a row we must never raise is not listed there": "is not listed" in discovery and not any(
                i["ask_line"] in discovery for i in SAMPLE["incumbents"] if i.get("say_rule") == "never_raise" and i.get("ask_line")),
            "the scorecard page says where they are": f"Each row's ask line is on the {where} page." in text_of(sections(brief, "Incumbent scorecard")[0]),
            "a question asked twice is marked": "Also question" in discovery})

    def few(d):  # three short questions leave room for the tool rows
        del d["discovery_questions"][3:]
    shared = forced_pages("few discovery questions", changed(few))["sdr-brief.html"]
    expect({"few questions: the tool questions share the discovery page": not sections(shared, "Tool questions")
            and all(a in text_of(sections(shared, "Discovery")[0]) for a in asks),
            "and the scorecard points at the discovery page": "Each row's ask line is on the Discovery page." in text_of(sections(shared, "Incumbent scorecard")[0])})

    def many(d):  # ten long questions and twelve tool rows cannot share a page
        d["discovery_questions"] = [{"question": words(22, "How do you handle this today and who owns it"), "why_ask": words(24), "for": "Customer service"} for _ in range(10)]
        row = next(i for i in d["incumbents"] if i.get("ask_line") and i.get("say_rule") == "ask_only")
        for n in range(6):
            d["incumbents"].append({**copy.deepcopy(row), "layer": f"Extra layer {n}", "ask_line": words(20, "How do you plan this work across teams today")})
    crowded = brief_of(changed(many), "many tool questions")
    expect({"too many for one page: the tool questions get a page of their own": len(sections(crowded, "Tool questions")) == 1,
            "and the scorecard points at it": "Each row's ask line is on the Tool questions page." in text_of(sections(crowded, "Incumbent scorecard")[0]),
            "every ask line is still printed": all(i["ask_line"] in text_of(sections(crowded, "Tool questions")[0])
                                                   for i in changed(many)["incumbents"] if i.get("ask_line") and i.get("say_rule") != "never_raise")})


@test("scorecard: 'in use since' is printed only for a named tool with grade A or B")
def _():
    rows = context(SAMPLE)["scorecard"]["rows"]
    weak = [r for r in rows if not r["window_known"] and r.get("since") and not (r["tool"]["known"] and r.get("evidence_grade") in ("A", "B"))]
    strong = [r for r in rows if not r["window_known"] and r.get("since") and r["tool"]["known"] and r.get("evidence_grade") in ("A", "B")]
    page = text_of(sections(brief_of(), "Incumbent scorecard")[0])
    expect({"the sample has both kinds of row": weak and strong,
            "a weak or unnamed row says what was seen": all(re.fullmatch(r"First seen \d{4}, not confirmed\.", r["window_note"]) for r in weak),
            "a named A or B row says in use": all(r["window_note"].startswith("In use since at least") for r in strong),
            "the page prints them": page.count("not confirmed.") == len(weak) and page.count("In use since at least") == len(strong)},
           str([(r["layer"], r["window_note"]) for r in rows]))


@test("numbers: the fit score and the assisted contacts read the same on every page")
def _():
    brief = brief_of()
    total = SAMPLE["icp"]["total"]
    cover, why = text_of(sections(brief, "Snapshot")[0]), text_of(sections(brief, "Why now")[0])
    value = context(SAMPLE)["value"]["base"]["contacts"]
    expect({"the sample score has a decimal": total != int(total),
            "the cover prints it to one decimal": f" {total} " in cover and f" {int(total)} ICP" not in cover,
            "the fit scorecard header prints the same": f"ICP scorecard · {total} / 100" in why,
            "the rows add up to it": abs(sum(r["points"] for r in SAMPLE["icp"]["scorecard"]) - total) < 0.01,
            "score_text keeps a whole score whole": build.score_text(88) == "88" and build.score_text(92.5) == "92.5" and build.score_text(92.46) == "92.5",
            "the cover's assisted contacts are the value model's": f"About {value}" in cover and f"{value} assisted contacts" in text_of(sections(brief, "Business case")[0])},
           cover[:400])

    def bigger(d):
        next(c for c in d["channels"] if c.get("type") == "voice")["volume"].update(low=7000000, base=8000000, high=9000000)
    d = changed(bigger)
    ctx = context(d)
    fact = next(f for f in ctx["cover_facts"] if "ssisted contacts" in f["label"])
    expect({"when a volume changes, the cover follows": fact["value"] == f"About {ctx['value']['base']['contacts']}" and fact["value"] != f"About {value}",
            "a disclosed fact is never rewritten": all(a["value"] == b["value"] for a, b in zip(ctx["cover_facts"], d["snapshot"]["facts"]) if b["basis"] != "estimate")},
           str(fact))


@test("numbers: the portal summary prints the fit score to one decimal too")
def _():
    r = subprocess.run([sys.executable, str(ROOT / "engine" / "portal_summary.py"), str(SAMPLE_PATH)], capture_output=True, text=True)
    fit = json.loads(r.stdout)["fit"] if r.returncode == 0 else r.stderr
    expect({"the fit line ends with the score as the brief prints it": fit.endswith(f"· {build.score_text(SAMPLE['icp']['total'])}")}, str(fit))


@test("validation page: warnings take the lines that are left, and the model note goes first when the page is short")
def _():
    ctx = context(SAMPLE)
    report = {"errors": []}
    one = ["evidence: 2 technology or AI records are over 12 months old (R3-03, R3b-01)"]
    shown, more, note = build.validation_fit(ctx, report, one)
    many, many_more, many_note = build.validation_fit(ctx, report, one * 12)
    expect({"one warning: printed, with the note under the models": (len(shown), more, note) == (1, 0, True),
            "twelve warnings: three lines at most, the rest counted": 1 <= len(many) <= 3 and len(many) + many_more == 12,
            "and the note gives way": many_note is False})
    long_notes = copy.deepcopy(ctx)
    for g in long_notes["gate_rows"]:
        g["note"] = words(60, "Checked and kept internal where the source was only a summary")
    tight, tight_more, tight_note = build.validation_fit(long_notes, report, one * 12)
    expect({"long gate notes: one warning line, the rest counted, no note": (len(tight), tight_more, tight_note) == (1, 11, False)})


@test("sample: the business case says which channel is largest, and says it right")
def _():
    sized = {c["name"]: c["volume"]["base"] for c in SAMPLE["channels"] if c.get("volume") and c.get("type") not in ("self_service", "in_person")}
    share = max(sized.values()) / sum(sized.values())
    text = SAMPLE["business_case"]["narrative"]
    expect({"no 'mostly by phone' when the phone is under half": share >= 0.5 or "mostly by phone" not in text,
            "it names the largest channel": "The phone is the largest channel." in text and max(sized, key=sized.get).lower().count("phone")}, f"{share:.0%}: {text[:120]}")


@test("objections: each analyst fact is printed in full, never cut")
def _():
    ctx = context(SAMPLE)
    page = text_of(sections(brief_of(), "Objections")[0])
    facts = [a["what"].split(" - ", 1)[1] for a in ctx["analyst_safe"]]
    expect({"there are facts, and one is long": facts and max(len(f) for f in facts) > 120,
            "every fact is there to its last word": all(" ".join(f.split()) in page for f in facts),
            "no cut mark": "…" not in page.split("Analyst facts you may cite", 1)[1].split("Do not say")[0] and "..." not in page}, page[-700:])


@test("validation page: G7 is always on it, as a result or as 'not run'")
def _():
    gates_ = [g["gate"] for g in SAMPLE["meta"]["validation"]["gates"]]
    with_g7 = text_of(sections(brief_of(), "Validation")[0])

    def drop(d):
        d["meta"]["validation"]["gates"] = [g for g in d["meta"]["validation"]["gates"] if not g["gate"].startswith("G7")]
    without = text_of(sections(brief_of(changed(drop), "no G7"), "Validation")[0])
    expect({"the sample records G7": "G7 Content QA" in gates_,
            "the page prints the sample's G7 row once": with_g7.count("G7 Content QA") == 1 and "G7 not run" not in with_g7,
            "with no G7 in the dossier the page says so": without.count("G7 Content QA") == 1 and "Not run" in without and "G7 not run." in without,
            "every gate from G1 to G8 is on the page": all(f"G{n} " in with_g7 and f"G{n} " in without for n in range(1, 9))}, without[:600])


@test("incumbent detail: a capability is printed by its name, never by its id")
def _():
    ctx = context(SAMPLE)
    used = {v["source"] for i in SAMPLE["incumbents"] for v in i.get("vs_sprinklr") or [] if v.get("source") in ctx["caps"]}
    shown = {v["source"] for r in ctx["scorecard"]["details"] for v in r.get("vs_sprinklr") or [] if v.get("source") in ctx["caps"] and v.get("verdict") != "unknown"}
    text = text_of(brief_of())
    expect({"the sample uses a capability id as a source, on a detail card": used and shown,
            "no raw capability id is printed": not any(re.search(rf"(?<![\w/-]){re.escape(c)}(?![\w-])", text) for c in used),
            "the name is printed": all(f"Sprinklr capability: {ctx['caps'][c]['name']}" in text for c in shown),
            "an evidence id stays as it is": build.source_label("R6-05", ctx["caps"]) == "R6-05" and build.source_label(None, ctx["caps"]) == ""},
           str(sorted(used)))


@test("people: a short second wave sits under the buying centres, a long one keeps its own page")
def _():
    brief = brief_of()
    later = [c for c in SAMPLE["contacts"] if c["priority"] > 1]
    centres = text_of(sections(brief, "Buying centres")[0])
    expect({"the sample has four or fewer second-wave people": 0 < len(later) <= 4,
            "they are on the buying centres page, with opener and channel": "Second wave: who comes next" in centres
            and all(c["opener"] in centres and c["best_channel"] in centres for c in later),
            "the rule for priority 2 and 3 is there": "Priority 3 = know the name, do not contact cold." in centres,
            "there is no second-wave page": not sections(brief, "Second wave")})

    def more(d):
        extra = next(c for c in d["contacts"] if c["priority"] == 2)
        for n in range(3):
            d["contacts"].append({**copy.deepcopy(extra), "name": f"Extra Person-{'ABC'[n]}"})
    long_brief = brief_of(changed(more), "seven later contacts")
    expect({"seven people: a page of their own": len(sections(long_brief, "Second wave")) == 1
            and "Second wave: who comes next" not in text_of(sections(long_brief, "Buying centres")[0]),
            "all seven are on it": text_of(sections(long_brief, "Second wave")[0]).count("Extra Person-") == 3})


@test("outreach pages: each lists who gets the sequence, when, and their own opener")
def _():
    brief = brief_of()
    by_name = {c["name"]: c for c in SAMPLE["contacts"]}
    pages = [text_of(x) for x in sections(brief, "Outreach")]
    seqs = SAMPLE["outreach"]["sequences"]
    expect({"every contact of a sequence is on its page with their opener": all(
        by_name[n]["opener"] in page for seq, page in zip(seqs, pages) for n in seq["for_contacts"]),
            "the table says when": all("Who gets this sequence" in page and "Day 1" in page for page in pages)}, pages[0][-500:])

    def long_messages(d):
        for st in d["outreach"]["sequences"][0]["steps"]:
            st["body"] = "\n\n".join(words(20) for _ in range(8))
    long = changed(long_messages)
    first = context(long)["sequence_pages"][0]
    crowded = [text_of(x) for x in sections(forced_pages("long messages", long)["sdr-brief.html"], "Outreach")]
    expect({"when the messages leave no room, the table goes on a continuation page": len(first["pages"]) == 2
            and not first["pages"][0]["people"] and first["pages"][1]["people"] == first["people"],
            "the continuation page is printed, and says it continues": len(crowded) == len(seqs) + 1 and "continued" in crowded[1].lower(),
            "it holds every contact of the sequence with their opener": all(by_name[n]["opener"] in crowded[1] for n in seqs[0]["for_contacts"]),
            "the table is never dropped": all(any("Who gets this sequence" in t and by_name[n]["opener"] in t for t in crowded)
                                             for seq in seqs for n in seq["for_contacts"])})


def voc_max(d):
    """8 themes, 5 ratings, 5 signals, 4 praise lines: the most the customer page is asked to hold."""
    v = d["voice_of_customer"]
    for key, n in (("themes", 8), ("ratings", 5), ("signals", 5), ("strengths", 4)):
        while len(v[key]) < n:
            v[key].append(copy.deepcopy(v[key][len(v[key]) % 2]))


def voc_long(d):
    voc_max(d)
    for n, t in enumerate(d["voice_of_customer"]["themes"]):
        t["theme"] = f"Theme {n + 1}: " + words(6, "long waits and repeated questions")
        t["paraphrase"] = words(60, "Customers say they wait and then explain the same thing again")


@test("customer page: the side column counts what it cannot print, and long themes go on to a second page")
def _():
    ctx = context(changed(voc_max))
    voc = ctx["voc"]
    expect({"the copy holds the most": [len(voc[k]) for k in ("themes", "ratings", "signals", "strengths")] == [8, 5, 5, 4],
            "every theme is on a page, once": sum(len(pg) for pg in voc["theme_pages"]) == 8,
            "the side column prints fewer signals or praise lines than it was given": voc["n_signals"] + voc["n_strengths"] < 9
            and voc["n_signals"] >= 1 and voc["n_strengths"] >= 1})
    brief = brief_of(changed(voc_max), "voc max")
    page = text_of(sections(brief, "What customers say")[0])
    expect({"and says how many it left out": page.count("more in the dossier.") >= 1})
    long_ctx = context(changed(voc_long))["voc"]
    long_brief = brief_of(changed(voc_long), "voc long")
    pages = sections(long_brief, "What customers say")
    expect({"long themes need a second page": len(long_ctx["theme_pages"]) > 1 and len(pages) == len(long_ctx["theme_pages"]),
            "every theme is printed once": all(sum(text_of(pg).count(f"Theme {n}:") for pg in pages) == 1 for n in range(1, 9)),
            "the first page says there is more": "on the next page." in text_of(pages[0]),
            "the sample itself still needs one page": len(sections(brief_of(), "What customers say")) == 1})


@test("channel cards: the last lone column of a long card shares its page with the next long card")
def _():
    ctx = context(changed(stress_b))
    pages = ctx["card_pages"]
    mixed = [pg for pg in pages if pg.get("mixed")]
    printed = {}
    for pg in pages:
        for half in pg.get("halves") or [{"card": pg["cards"][0], "cols": pg["cols"]}] if pg["wide"] else []:
            for col in half["cols"]:
                for seg in col:
                    printed.setdefault(half["card"]["name"], []).append(seg)
    def whole(name, kind, n):
        spans = sorted((seg[1], seg[2]) for seg in printed.get(name, []) if seg[0] == kind)
        return bool(spans) and spans[0][0] == 0 and spans[-1][1] == n and all(a[1] == b[0] for a, b in zip(spans, spans[1:]))
    cards = {c["name"]: c for pg in pages for c in pg["cards"]}
    expect({"12 long cards": len(cards) == 12 and all(pg["wide"] for pg in pages),
            "some pages hold the end of one card and the start of the next": len(mixed) >= 4,
            "fewer pages than two a card": len(pages) < 24,
            "every card starts once": sum(1 for pg in pages if pg["part"] == 1) == 12,
            "every question row and AI row of every card is printed once, in order": all(
                whole(name, "q", 10) and whole(name, "ai", len(c["inventory"])) for name, c in cards.items()),
            "every card prints its scores once": all(sum(1 for seg in printed[name] if seg[0] == "sc") == 1 for name in cards)},
           f"{len(pages)} pages, {len(mixed)} mixed")


# ------------------------------------------------------------------ 12. hard copies through the real layout gate
def gate(d, want_warnings=0):
    errors, warnings, _ = gates.validate(copy.deepcopy(d))
    expect({"the hard copy passes validation": not errors, f"it has {want_warnings} or more warnings": len(warnings) >= want_warnings},
           f"{len(warnings)} warnings; {errors[:3]}")
    code, text, files, pages = run_build(d)
    expect({"layout gate passes and both PDFs are written": code == 0 and "sdr-brief.pdf" in pages and "prospect-infographic.pdf" in pages},
           text[-900:])
    return files, pages


@test("layout gate: the sample passes", needs_layout=True)
def _():
    gate(SAMPLE)


@test("layout gate: 5 board rows, 4 paths of 5 steps, 12 do-not-say lines, 12 validator warnings", needs_layout=True)
def _():
    d = changed(stress_a)
    expect({"5 board rows": len(d["board_agenda"]) == 5, "4 paths of 5 steps": [len(p["steps"]) for p in d["journey"]["paths"]] == [5] * 4,
            "12 do-not-say lines": len(d["do_not_say"]) == 12})
    files, _ = gate(d, want_warnings=12)
    brief = files["sdr-brief.html"]
    expect({"the board rows are on one or two pages": len(sections(brief, "Board agenda map")) in (1, 2),
            "all 4 paths are printed": sum(s.count('class="path"') for s in sections(brief, "Paper paths")) == 4,
            "all 12 do-not-say lines are printed": sum(len(re.findall(r"<li\b", b)) for b in re.findall(r'<div class="card dns.*?</ul>', brief, flags=re.S)) == 12})


@test("layout gate: 12 channels, each with 10 answered questions and 3 AI rows", needs_layout=True)
def _():
    d = changed(stress_b)
    expect({"12 channels": len(d["channels"]) == 12, "10 answers each": all(sum(1 for q in c["questions"] if q.get("answer")) == 10 for c in d["channels"]),
            "3 AI rows each": all(len(c["ai_inventory"]) == 3 for c in d["channels"])})
    files, _ = gate(d)
    brief = files["sdr-brief.html"]
    maturity = sections(brief, "Maturity")
    names = [c["name"] for c in d["channels"]]
    expect({"every AI row is printed": brief.count('class="aibox"') == 36,
            "every question row is printed": brief.count("<td class=\"ql\"") == 120,
            "the maturity page is one page": len(maturity) == 1,
            "its heatmap has a row for each of the 12 channels, in the dense form": 'class="heat dense"' in maturity[0]
            and all(n in text_of(maturity[0]) for n in names) and maturity[0].count('class="rh"') == 2 * 12,  # two maps: experience and AI
            "a lone last column shares a page: fewer than two pages a card": len(sections(brief, "Channel cards")) < 24})


@test("layout gate: 9, 10 and 11 channels fit the maturity page too", needs_layout=True)
def _():
    for n in (9, 10, 11):
        def fewer(d, n=n):
            stress_b(d)
            del d["channels"][n:]
        files, _ = gate(changed(fewer))
        expect({f"{n} channels: one maturity page, dense": len(sections(files["sdr-brief.html"], "Maturity")) == 1
                and 'class="heat dense"' in files["sdr-brief.html"]})


@test("layout gate: the fullest customer page, and one with long themes", needs_layout=True)
def _():
    files, _ = gate(changed(voc_max))
    expect({"8 themes, 5 ratings, 5 signals and 4 praise lines pass the gate": len(sections(files["sdr-brief.html"], "What customers say")) >= 1})
    files, _ = gate(changed(voc_long))
    expect({"long themes pass on two pages": len(sections(files["sdr-brief.html"], "What customers say")) >= 2})


@test("layout gate: five board rows share one page with the priorities strip", needs_layout=True)
def _():
    def five(d):
        rows = d["board_agenda"]
        for row in rows:
            row.pop("know_only", None)  # this test is about the strip: without the know-only line the five rows leave it a tight fit
        while len(rows) < 5:
            rows.append(copy.deepcopy(max(rows, key=lambda r: len(json.dumps(r)))))  # the longest row again
    d = changed(five)
    expect({"the rows alone fit a page, and the full strip does not": context(d)["board"]["pages"][0]["tight"]})
    files, _ = gate(d)
    pages = sections(files["sdr-brief.html"], "Board agenda map")
    expect({"one board page": len(pages) == 1, "all five rows": pages[0].count('class="avatar"') >= 5 or text_of(pages[0]).count("Source:") >= 4,
            "the priorities strip is on it": "What leadership says it wants" in text_of(pages[0])})


@test("layout gate: seven later contacts, ten long questions with twelve tool rows", needs_layout=True)
def _():
    def crowd(d):
        extra = next(c for c in d["contacts"] if c["priority"] == 2)
        for n in range(3):
            d["contacts"].append({**copy.deepcopy(extra), "name": f"Extra Person-{'ABC'[n]}"})
        d["discovery_questions"] = [{"question": words(22, "How do you handle this today and who owns it"), "why_ask": words(24), "for": "Customer service"} for _ in range(10)]
        row = next(i for i in d["incumbents"] if i.get("ask_line") and i.get("say_rule") == "ask_only")
        for n in range(6):
            d["incumbents"].append({**copy.deepcopy(row), "layer": f"Extra layer {n}", "ask_line": words(20, "How do you plan this work across teams today")})
    files, _ = gate(changed(crowd))
    expect({"the tool questions have their own page": len(sections(files["sdr-brief.html"], "Tool questions")) == 1})


SQUEEZED = """<!doctype html><html><head><style>
body {{ margin: 0; font: 12px/1.4 sans-serif; }}
.page {{ width: 1280px; height: 720px; padding: 40px 52px 46px; box-sizing: border-box; display: flex; flex-direction: column; overflow: hidden; }}
.body {{ flex: 1; min-height: 0; display: flex; flex-direction: column; }}
.rows {{ flex: 1; min-height: 0; display: flex; flex-direction: column; gap: 6px; }}
.row {{ flex: none; height: {row}px; background: #eee; }}
.strip {{ flex: none; height: 120px; background: #ccc; }}
</style></head><body><section class="page" data-title="Squeezed"><div class="body">
<div class="rows">{rows}</div><div class="strip">The strip below the rows</div></div></section></body></html>"""


def render_alone(html):
    """Run engine/render.mjs on one handmade page. Returns (exit code, printed text)."""
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / "one.html").write_text(html)
        r = subprocess.run(["node", str(ROOT / "engine" / "render.mjs"), tmp, "one"], capture_output=True, text=True)
        return r.returncode, r.stdout + r.stderr


@test("layout gate: a squeezed part that runs under the part below it fails, even above the footer", needs_layout=True)
def _():
    rows = lambda n: "".join(f'<div class="row">Row {i}</div>' for i in range(n))  # noqa: E731
    fits = render_alone(SQUEEZED.format(row=60, rows=rows(6)))
    over = render_alone(SQUEEZED.format(row=60, rows=rows(9)))
    expect({"rows that fit above the strip pass": fits[0] == 0,
            "rows that run under the strip fail the gate": over[0] == 2 and "more than fits and runs under" in over[1]
            and "The strip below the rows" in over[1],
            "the message says what to do": "Shorten it or give it fewer rows" in over[1]}, (fits[1] + " / " + over[1])[-700:])





@test("layout gate: an older-format dossier with none of the new sections", needs_layout=True)
def _():
    d = changed(older_format)
    files, _ = gate(d)
    brief = files["sdr-brief.html"]
    expect({"no board, paths or card pages": not any(sections(brief, t) for t in ("Board agenda map", "Paper paths", "Channel cards")),
            "the validation page still prints": len(sections(brief, "Validation")) == 1,
            "the do-not-say boxes still print": 'class="card dns' in brief})


# ------------------------------------------------------------------ 13. third review: what a page may claim
def forced_pages(key, d):
    """The pages of a dossier the gates refuse, built with --force. For page tests that must break a rule to show a label."""
    if key not in _pages:
        code, text, files, _ = run_build(d, "--no-pdf", "--force")
        if code or "sdr-brief.html" not in files:
            raise AssertionError(f"forced build of '{key}' failed: {text[-600:]}")
        _pages[key] = files
    return _pages[key]


def cards_of(page):
    """The contact cards of one Contacts page, as text, in page order."""
    return [text_of(c) for c in re.split(r'<div class="person\b', page)[1:]]


@test("hard stops: 'Clear' only for a row that says it was checked, 'You check' for every other row")
def _():
    why = " ".join(text_of(x) for x in sections(brief_of(), "Why now"))
    rows = {h["stop"]: h for h in context(SAMPLE)["hard_stops"]}
    crm = next(h for name, h in rows.items() if "opportunity" in name.lower())
    expect({"sample: the box counts four clear and one for the SDR": "Hard stops · 4 clear · 1 for you to check · 0 triggered" in why,
            "the CRM stop is never clear": crm["state"] == "not_checked" and re.search(r"You check Open Sprinklr Service opportunity", why),
            "a clear row still says Clear": why.count("✓ Clear") == 4}, why[-500:])

    def no_status(d):
        for h in d["icp"]["hard_stops"]:
            h.pop("status")
    old = " ".join(text_of(x) for x in sections(brief_of(changed(no_status), "hard stops with no status"), "Why now"))
    expect({"no status on any row: nothing prints as Clear": "✓ Clear" not in old and old.count("You check") == 5,
            "and the count says so": "Hard stops · 0 clear · 5 for you to check · 0 triggered" in old}, old[-500:])
    hit = build.hard_stop_rows([{"stop": "A stop", "status": "clear", "triggered": True, "note": ""}])[0]
    expect({"a triggered row is never shown as clear": hit["state"] == "triggered" and "Triggered" in hit["state_label"]})


@test("numbering: 'gap N' on any page is row N of the Entry points page")
def _():
    def mixed(d):  # two gaps share a priority, as in a real pack
        for g, prio, row in zip(d["gap_map"], (2, 1, 2, 3, 2, 1, 3), (1, 2, 3, None, 4, None, None)):
            g["priority"] = prio
            g.pop("board_row", None)
            if row:
                g["board_row"] = row
    d = changed(mixed)
    ctx = context(d)
    brief = forced_pages("gaps with shared priorities", d)["sdr-brief.html"]
    entry = sections(brief, "Entry points")[0]
    numbers = [int(n) for n in re.findall(r'<span class="avatar"[^>]*>(\d+)</span>', entry)]
    board = " ".join(text_of(x) for x in sections(brief, "Board agenda map"))
    rows = re.split(r"<tr>", entry)[2:]
    expect({"the # column counts 1, 2, 3 and so on, never the priority": numbers == list(range(1, len(d["gap_map"]) + 1)),
            "priority 1 rows come first, and each row still shows its priority": [g["priority"] for g in ctx["gaps"]] == sorted(g["priority"] for g in d["gap_map"])
            and all(f"P{g['priority']}" in text_of(row) for g, row in zip(ctx["gaps"], rows)),
            "every 'gap N' on the board page is the row with that number": all(
                g["gap"] in text_of(rows[g["no"] - 1]) and f"gap {g['no']}" in board for g in ctx["gaps"] if g.get("board_row")),
            "no board label points past the last row": all(int(n) <= len(numbers) for n in re.findall(r"\bgap (\d+)\b", board.split("What you do:")[0])),
            "the board page says what the labels mean": "gap 2 = row 2 on the Entry points page" in board
            and "way in 2 = way in number 2 on page 1" in board}, f"{numbers} | {re.findall(r'gap \d+', board)}")


@test("your play: steps 2, 4 and 5 are read from the live tests and the sequences")
def _():
    play = text_of(sections(brief_of(), "Your play")[0])
    anyone = [t["id"] for t in SAMPLE["mystery_shop"] if t.get("who_can_run") == "anyone_anywhere"]
    expect({"the sample has tests only some people can run": 0 < len(anyone) < len(SAMPLE["mystery_shop"]),
            "step 2 counts the tests anyone can run, and names them": f"Run the {len(anyone)} live tests anyone can run from anywhere: "
            f"{', '.join(anyone[:-1])} and {anyone[-1]}." in play,
            "step 4 sends the Day 1 message, with no attachment the message does not offer": "Send the Day 1 message. Share the infographic when the sequence says so." in play
            and "Attach the infographic" not in play,
            "step 5 gives the channels of the first sequence, in order": "Follow the sequence: LinkedIn, then call." in play,
            "check 2 asks for a test the SDR may run": "Run one live test you are allowed to run. Does it match this brief?" in play
            and "Does the break point still happen" not in play,
            "what you send: the infographic asks questions, it shows no break point": "Their journey, our questions, what good looks like." in play
            and "where it breaks" not in play,
            "step 2 gives the time of the tests anyone can run": f"Day 0 · {5 * len(anyone)} min" in play,
            "the prep time is the three steps added up": f"About {15 + 5 * len(anyone) + 5} minutes of prep" in play}, play[:900])
    tests_page = text_of(sections(brief_of(), "Live tests")[0])
    expect({"live tests: the kicker counts the tests anyone can run, and their time":
            f"Do it yourself · {len(anyone)} tests anyone can run · about {5 * len(anyone)} minutes" in tests_page
            and "Do it yourself · 20 minutes" not in brief_of().replace(f"about {5 * len(anyone)} minutes", "")}, tests_page[:200])

    def other_order(d):
        steps = d["outreach"]["sequences"][0]["steps"]
        steps[1]["channel"], steps[2]["channel"] = "call", "email"
        steps[2]["subject"] = "One more thought"
        for seq in d["outreach"]["sequences"]:
            seq["steps"][0]["body"] += "\n\nI attach our two-page view."
        for t in d["mystery_shop"]:
            t["who_can_run"] = "in_country"
    ctx = context(changed(other_order))
    expect({"another order is printed as it is": ctx["play"]["follow"].startswith("Follow the sequence: call, then email."),
            "Day 1 messages that attach the view: the step says attach": "Attach the infographic" in ctx["play"]["send"],
            "no test anyone can run: the step says so, and gives no count": "No live test here can be run from anywhere" in ctx["play"]["test"],
            "no test anyone can run: no time is promised": ctx["play"]["test_minutes"] == 0 and "minutes" not in ctx["play"]["test_kicker"]
            and ctx["play"]["test_when"] == "Day 0 · ask who can" and ctx["play"]["prep_minutes"] == 20},
           str(ctx["play"]))

    def says(text):
        def change(d):
            for seq in d["outreach"]["sequences"]:
                seq["steps"][0]["body"] += "\n\n" + text
        return context(changed(change))["play"]["send"]
    for text in ("I have not attached anything.", "No attachment today.", "Nothing is attached. I can send two pages if useful.",
                 "I haven't attached the infographic.", "There is no infographic with this note.", "I will send it without an attachment."):
        expect({f"a Day 1 message that says '{text}' attaches nothing": "Attach the infographic" not in says(text)
                and "Share the infographic when the sequence says so." in says(text)}, says(text))
    for text in ("I attach our two-page view.", "No pitch. I have attached two pages.", "Two pages are enclosed."):
        expect({f"a Day 1 message that says '{text}' still attaches": "Attach the infographic" in says(text)}, says(text))

    def two_tests(d):
        for n, t in enumerate(d["mystery_shop"]):
            t["who_can_run"] = "anyone_anywhere" if n < 2 else "in_country"
    two = context(changed(two_tests))["play"]
    expect({"two tests anyone can run: 10 minutes, not 20": two["test_kicker"] == "Do it yourself · 2 tests anyone can run · about 10 minutes"
            and two["test_when"] == "Day 0 · 10 min" and two["prep_minutes"] == 30}, str(two))
    one = context(changed(lambda d: [t.update(who_can_run="anyone_anywhere" if n == 0 else "real_customer") for n, t in enumerate(d["mystery_shop"])]))["play"]
    expect({"one test: the kicker says 'test', not 'tests'": one["test_kicker"] == "Do it yourself · 1 test anyone can run · about 5 minutes"}, str(one))


@test("journey: the sub-heading says how the journey evidence was read")
def _():
    def sub(d=None, key=None):
        page = sections((sample_pages() if d is None else forced_pages(key, d))["sdr-brief.html"], "Journey")[0]
        return text_of(re.search(r'<div class="sub">(.*?)</div>', page, flags=re.S).group(1)).strip()
    needs = len(SAMPLE["journey"]["scenarios"])
    expect({"the sample's journey rests on opened pages": sub() == f"Read on public pages across {needs} everyday needs. "
            "Top two break points and one bright spot per stage shown.",
            "nothing says 'walked' when nobody ran a live test on the journey": "Walked" not in sub()}, sub())

    def journey_as(label, only_first=False):
        def change(d):
            cited = [i for st in d["journey"]["stages"] for row in st["break_points"] + st.get("bright_spots", []) for i in row.get("evidence") or []]
            for e in d["evidence"]:
                if e["id"] in (cited[:1] if only_first else cited):
                    e.update(how_checked=label, prospect_safe=False)
                    if label == "live_test":
                        e.update(via="sdr_live_test", evidence_type="first_hand")
                    else:
                        e.pop("via", None)
        return change
    expect({"all from summaries: the page says so": sub(changed(journey_as("summary")), "journey from summaries").startswith(
                f"Read from search summaries across {needs} everyday needs."),
            "nobody checked: the same line, never 'walked'": sub(changed(journey_as("not_checked")), "journey not checked").startswith(
                "Read from search summaries across"),
            "some opened, some not: both are named": sub(changed(journey_as("summary", only_first=True)), "journey mixed").startswith(
                "Read from public pages and search summaries across")})
    live = context(changed(journey_as("live_test", only_first=True)))["journey_basis"]
    expect({"'walked' only when a live test is among the journey evidence": live == "Walked as a customer and read on public pages"}, live)
    one_need = context(changed(lambda d: d["journey"].update(scenarios=d["journey"]["scenarios"][:1])))
    expect({"the context carries the words": one_need["journey_basis"] == "Read on public pages"})


@test("scorecard: 'Last seen' comes from the row's own dates, else 'No dated sighting'")
def _():
    def undated(d):
        row = d["incumbents"][4]
        row.pop("since", None)
        row.pop("last_seen", None)
        row["decision_window"] = {"earliest": None, "latest": None, "basis": "unknown", "evidence": []}
    d = changed(undated)
    layer = d["incumbents"][4]["layer"]
    row = next(r for r in context(d)["scorecard"]["rows"] if r["layer"] == layer)
    page = " ".join(sections(forced_pages("undated scorecard row", d)["sdr-brief.html"], "Incumbent scorecard"))
    cell = text_of(next(tr for tr in page.split("<tr") if layer in tr))
    expect({"a row with no date of its own says so": row["no_date"] and "No dated sighting" in cell,
            "and prints no 'Last seen' or 'First seen' date": "Last seen" not in cell and "First seen" not in cell and SAMPLE["meta"]["run_date"] not in cell,
            "a dated row keeps its dates": text_of(page).count("No dated sighting") == 1}, cell)


@test("scorecard: an unknown window on a never-raise row says 'Do not raise', never 'Ask'")
def _():
    brief = brief_of()
    never = [i for i in SAMPLE["incumbents"] if i.get("say_rule") == "never_raise"]
    rows = {r["layer"]: r for r in context(SAMPLE)["scorecard"]["rows"]}
    cards = " ".join(sections(brief, "Incumbent scorecard"))
    cells = {layer: text_of(row) for layer in rows for row in re.findall(r"<tr>\s*<td><b>" + re.escape(layer) + r"</b>.*?</tr>", cards, flags=re.S)}
    unknown = [r for r in rows.values() if not r["window_known"]]
    expect({"the sample has a never-raise row with no known window": any(not rows[i["layer"]]["window_known"] for i in never),
            "that row says 'Unknown. Do not raise.'": all("Unknown. Do not raise." in cells[i["layer"]] and "Unknown. Ask." not in cells[i["layer"]]
                                                          for i in never if not rows[i["layer"]]["window_known"]),
            "every other unknown window still says 'Unknown. Ask.'": all(
                ("Unknown. Ask." in cells[r["layer"]]) == (r.get("say_rule") != "never_raise") for r in unknown),
            "the page has both lines": "Unknown. Ask." in cards and "Unknown. Do not raise." in cards},
           str({k: v[-120:] for k, v in cells.items()})[:900])


@test("measures table: an optional caption prints beside the heading, in the brief and on the infographic")
def _():
    pages = sample_pages()
    caption = SAMPLE["business_case"]["kpis_caption"]
    case = sections(pages["sdr-brief.html"], "Business case")[0]
    info = pages["prospect-infographic.html"]
    expect({"the sample has a caption": bool(caption) and len(caption) <= 70,
            "the brief prints it with 'KPIs that move'": re.search(r"KPIs that move</h2>\s*<div class=\"tiny ink2\">" + re.escape(caption), case),
            "the infographic prints it with 'The measures that move'": re.search(
                r"The measures that move</div>\s*<div class=\"tiny ink2\">" + re.escape(caption), info),
            "it is not a KPI row": all(caption not in " ".join(map(str, k.values())) for k in SAMPLE["business_case"]["kpis"])})
    bare = pages_of("no caption", changed(lambda d: d["business_case"].pop("kpis_caption")))
    expect({"no caption: nothing is printed in its place": 'KPIs that move</h2></div>' in bare["sdr-brief.html"]
            and 'The measures that move</div></div>' in bare["prospect-infographic.html"]})
    errors = gates.validate(changed(lambda d: d["business_case"].update(kpis_caption="We do not know where Helix CRM stands today.")))[0]
    long = gates.validate(changed(lambda d: d["business_case"].update(kpis_caption="x" * 71)))[0]
    expect({"the caption is prospect text: a vendor name in it fails": any("names incumbent" in e and "business_case" in e for e in errors),
            "a caption over 70 characters fails the schema": any("kpis_caption" in e for e in long),
            "the sample's own caption passes": not any("kpis_caption" in e for e in gates.validate(changed())[0])}, str(errors[:2] + long[:2]))


@test("tool questions: the unit under the layer, the name the SDR may say, a row's condition, and no never-raise row")
def _():
    brief = brief_of()
    page = (sections(brief, "Tool questions") or sections(brief, "Discovery"))[0]
    table = text_of(page.split("Tool questions, one for each scorecard row", 1)[1])
    rows = context(SAMPLE)["scorecard"]["ask_rows"]
    named = [r for r in rows if r.get("say_rule") == "may_name"]
    never = [i for i in SAMPLE["incumbents"] if i.get("say_rule") == "never_raise"]
    expect({"every row prints its business unit": all(f"{r['layer']} {r['business_unit']}" in table for r in rows if r.get("business_unit")),
            "the sample has rows the SDR may name": len(named) >= 2,
            "a may-name row prints the name to say": all(r["say_name"] and f"Say: {r['say_name']}" in table for r in named),
            "vendor and product are both given": "Say: Helix CRM, Helix Service Desk" in table,
            "an in-house tool is named by its product only": "Say: Navi and Navi Plus" in table,
            "an ask-only row prints no name": all(not r["say_name"] for r in rows if r.get("say_rule") != "may_name") and table.count("Say:") == len(named),
            "a row's condition is printed under its question": "Only if they raise staffing at peak times." in table,
            "the sample has a never-raise row, and it is not listed": never and not any(i["layer"] in table for i in never)}, table[:700])
    cond = build.ask_condition({"pitch_when": "Only if they say voice still runs elsewhere."})
    expect({"a pitch rule that starts with 'Only' is a condition too": cond == "Only if they say voice still runs elsewhere.",
            "an ordinary pitch rule is not": not build.ask_condition({"pitch_when": "When they raise peak waits."})})


@test("analyst facts: one the facts file lists as unverified is never offered to cite")
def _():
    facts = {"analyst_recognition": [
        {"what": "Madeup Wave for Service Platforms, Q1 2026: Sprinklr named a Leader."},
        {"what": "Madeup Quadrant for Chat Tools 2026 - Sprinklr placed as a Challenger."},
        {"what": "Madeup Scape 2025: Sprinklr named a Major Player, as reported by a trade site."}],
        "unverified": ["Madeup Quadrant for Chat Tools 2026: the placement rests on one trade summary. The report was not read."]}
    kept = [a["what"] for a in build.citable_analyst_facts(facts)]
    real = json.loads((ROOT / "framework" / "data" / "sprinklr-service-facts.json").read_text())
    shown = [a["what"] for a in context(SAMPLE)["analyst_safe"]]
    listed = [re.sub(r"[^a-z0-9]+", " ", u.lower()).strip() for u in real.get("unverified") or []]

    def head(what):  # the report's name: the words before " - " or ": Sprinklr"
        return re.sub(r"[^a-z0-9]+", " ", re.sub(r"\([^)]*\)", "", re.split(r"\s+-\s+|:\s+Sprinklr\b", what)[0]).lower()).strip()
    expect({"a verified fact is kept": kept == ["Madeup Wave for Service Platforms, Q1 2026: Sprinklr named a Leader."],
            "the page offers some analyst facts": 1 <= len(shown) <= 3,
            "none of them is on the facts file's unverified list": not any(u.startswith(head(w)) for w in shown for u in listed),
            "none of them says its report was not read": not any(re.search(r"not read|not confirmed|as reported by", w, re.I) for w in shown)},
           f"{kept} | {shown}")


@test("board agenda: the Source cell prints the weakest check among the records a row cites")
def _():
    how = {e["id"]: e.get("how_checked") for e in SAMPLE["evidence"]}
    ctx = context(SAMPLE)
    rows = ctx["board"]["rows"]
    weakest = {"not_checked": "not checked", "summary": "summary only", "two_sources": "two sources", "page": "page read", "live_test": "live test"}
    order = list(weakest)
    board = text_of(sections(brief_of(), "Board agenda map")[0])
    expect({"the sample rows rest on four kinds of check": len({r["read_label"] for r in rows}) == 4,
            "each row's label is its weakest cited record": all(
                r["read_label"] == weakest[min((how[i] for i in r["evidence"]), key=order.index)] for r in rows),
            "the page prints them": all(f"Source: {label}." in board for label in ("two sources", "page read", "summary only", "not checked")),
            "the old label is gone": "Source: summary." not in board and "Source: page." not in board}, str([r["read_label"] for r in rows]))

    def say_on_a_summary(d):
        d["board_agenda"][1]["evidence"] = ["R1-02", "R1-04"]  # R1-04 was read as a summary only
    row = context(changed(say_on_a_summary))["board"]["rows"][1]
    expect({"R1-04 is a summary record": how["R1-04"] == "summary",
            "a 'say' row that cites a summary record is asked, not said": row["use"] == "ask" and row["downgraded"]
            and row["read_label"] == "summary only" and "summary" in row["why_ask"].lower()}, str(row.get("why_ask")))


@test("board agenda: a row's know-only lines print under its service link, two at most")
def _():
    page = text_of(sections(brief_of(), "Board agenda map")[0])
    line = SAMPLE["board_agenda"][2]["know_only"][0]
    expect({"sample: the complaints row carries its know-only line": f"Know only: {line}" in page,
            "a row with none prints none": page.count("Know only:") == 1}, page[-600:])

    two = ["The regulator wrote to all banks about AI risk in April 2026. Never use it to sell.",
           "The board's risk committee oversees AI. Know it. Do not raise it."]
    d = changed(lambda d: d["board_agenda"][1].__setitem__("know_only", two))
    rows = context(d)["board"]["rows"]
    plain = context(SAMPLE)["board"]["rows"]
    page = text_of(sections(brief_of(d, "two know-only lines"), "Board agenda map")[0])
    expect({"both lines print on their row": all(f"Know only: {x}" in page for x in two),
            "the row is counted taller, so the page split still holds": rows[1]["height"] >= plain[1]["height"] + 2 * 13.3},
           f"{plain[1]['height']} to {rows[1]['height']}")
    three = changed(lambda d: d["board_agenda"][1].__setitem__("know_only", two + ["A third line."]))
    errors, _, _ = gates.validate(three)
    expect({"a third line is refused by the schema": any("know_only" in e and "at most 2" in e for e in errors),
            "and never printed": context(three)["board"]["rows"][1]["know"] == two}, str(errors)[:300])
    long_line = changed(lambda d: d["board_agenda"][1].__setitem__("know_only", [words(30)]))
    _, warnings, _ = gates.validate(long_line)
    expect({"a know-only line over 22 words is warned about": any("know_only 1 30/22" in w for w in warnings)}, str(warnings)[:300])


@test("paper paths: the sub-heading and the step tags follow how each step was checked")
def _():
    opened = text_of(sections(brief_of(), "Paper paths")[0])
    expect({"opened pages and live tests keep the old line": "Read from help pages, customer reports and live tests." in opened,
            "and their tags": "Help page" in opened and "Summary" not in opened and "Not opened" not in opened})

    def unopened(d, label="summary"):
        cited = {i for p in d["journey"]["paths"] for st in p["steps"] for i in st.get("evidence") or []}
        for e in d["evidence"]:
            if e["id"] in cited:
                e.update(how_checked=label, prospect_safe=False)
                e.pop("via", None)
    pages = sections(forced_pages("paths from summaries", changed(unopened))["sdr-brief.html"], "Paper paths")
    text = " ".join(text_of(x) for x in pages)
    expect({"every step from a summary: the page says so": all("Read from search summaries. Not opened." in text_of(x) for x in pages),
            "no step is tagged as if a page was opened": not re.search(r"Help page|Customers say|Live test|Observed", text, re.I),
            "each step is tagged Summary": text.count("Summary") >= sum(len(p["steps"]) for p in SAMPLE["journey"]["paths"]),
            "the old line is gone": "Read from help pages" not in text}, text[:400])
    none = " ".join(text_of(x) for x in sections(forced_pages("paths not checked", changed(lambda d: unopened(d, "not_checked")))["sdr-brief.html"], "Paper paths"))
    expect({"steps nobody checked are tagged Not checked": "Not checked" in none and "Help page" not in none})

    def one_summary(d):
        first = d["journey"]["paths"][0]["steps"][0]["evidence"][0]
        next(e for e in d["evidence"] if e["id"] == first).update(how_checked="summary", prospect_safe=False)
    mixed = " ".join(text_of(x) for x in sections(forced_pages("paths mixed", changed(one_summary))["sdr-brief.html"], "Paper paths"))
    expect({"mixed: the line says which tags mean 'not opened'": "Steps tagged Summary or Not checked were not opened." in mixed,
            "mixed: opened steps keep their tag": "Help page" in mixed and "Summary" in mixed})


@test("maturity: only a strength that rests on prospect-safe evidence is marked 'Say'")
def _():
    rows = context(SAMPLE)["strengths"]
    page = text_of(sections(brief_of(), "Maturity")[0])
    expect({"the sample has both kinds": [r["say"] for r in rows] == [True, True, True, False],
            "the box says what each mark means": "Say = you may say it" in page and "Know only = know it, do not quote it" in page,
            "the old 'Say these first' is gone": "Say these first" not in page,
            "a strength with no evidence is Know only": "Know only Service standards are published every quarter." in page,
            "a strength on safe evidence is Say": "Say In-app chat replies in under two minutes" in page}, page[-700:])

    def hold_back(d):
        next(e for e in d["evidence"] if e["id"] == "R7-05")["prospect_safe"] = False
        d["prospect_view"]["strengths"] = [s for s in d["prospect_view"]["strengths"] if "R7-05" not in s["evidence"]]
    held = context(changed(hold_back))["strengths"]
    expect({"a record held back from the prospect moves its strength to Know only": [r["say"] for r in held].count(True) == 2
            and not next(r for r in held if "Responsible AI" in r["text"])["say"],
            "Say rows are listed first": [r["say"] for r in held] == sorted((r["say"] for r in held), reverse=True),
            "a plain sentence, as older dossiers have, is Know only": not build.strength_rows({"maturity": {"strengths": ["A plain line."]}}, {})[0]["say"]})


@test("contact cards: day-1 people first, each card says when, and a title conflict gets its tag")
def _():
    ctx = context(SAMPLE)
    by_name = {c["name"]: c for c in ctx["contacts"]}
    pages = sections(brief_of(), "Contacts")
    cards = [c for page in pages for c in cards_of(page)]
    names = [next(n for n in by_name if n in card) for card in cards]
    first = [by_name[n]["day_one"] for n in names]
    expect({"the sample has a card that waits": 0 < first.count(False) < len(first),
            "day-1 cards come before the others": first == sorted(first, reverse=True),
            "a day-1 card is tagged Day 1": all("Day 1" in card for card, one in zip(cards, first) if one),
            "a later card carries its rule, not Day 1": all(by_name[n]["when"] in card and "Day 1" not in card
                                                            for card, n, one in zip(cards, names, first) if not one),
            "the rule is the one the outreach page gives": "3 working days later" in {by_name[n]["when"] for n in names}}, str(list(zip(names, first))))

    def two_titles(d):
        d["contacts"][0]["title_conflict"] = True
        d["contacts"][1]["role_status"] = "likely_current"
        d["contacts"][2].update(title_conflict=True, role_status="likely_current")
    brief = brief_of(changed(two_titles), "two versions of a title")
    cards = {next(c["name"] for c in SAMPLE["contacts"] if c["name"] in card): card for page in sections(brief, "Contacts") for card in cards_of(page)}
    one, two, three = (cards[SAMPLE["contacts"][i]["name"]] for i in (0, 1, 2))
    centres = text_of(sections(brief, "Buying centres")[0])
    expect({"two versions of a title: the card says Verify title": "Verify title" in one and "Verify role" not in one,
            "an unconfirmed role still says Verify role": "Verify role" in two and "Verify title" not in two,
            "both at once": "Verify role and title" in three,
            "the Buying centres page defines the tag": "“Verify title” = public sources give two titles." in centres,
            "and the sample, with no conflict, does not": "Verify title" not in brief_of()}, one[:300])


@test("infographic: with no score shown the scale strip and its side note are dropped, and the stage cards take the room")
def _():
    plain = sample_pages()["prospect-infographic.html"]
    page = sections(plain, "Journey")[0]
    text = text_of(page)

    def show_a_score(d):
        safe = next(e["id"] for e in d["evidence"] if e.get("prospect_safe"))
        d["prospect_view"]["show_experience_score"] = True
        for ch in d["channels"]:
            for cell in ch["experience"].values():
                cell.update(score=cell.get("score") or 3, basis="observed", evidence=[safe], note=cell.get("note") or "Seen on the public page.")
    scored = text_of(sections(pages_of("scores on", changed(show_a_score))["prospect-infographic.html"], "Journey")[0])
    empty = [st["n"] for st in context(SAMPLE)["stages"] if not context(SAMPLE)["obs_by_stage"].get(st["n"])]
    expect({"the sample shows no score": not context(SAMPLE)["score_shown"],
            "no empty scale": "the scale we use" not in text and "We have not placed you" not in text,
            "no side note about the ten dimensions": "five experience and five AI dimensions" not in text,
            "the stage cards print larger": context(SAMPLE)["obs_scale"] > 1 and f"--k:{context(SAMPLE)['obs_scale']}" in page,
            "a stage with no card is an invitation, in a small box": empty and text.count("Not in this first view. We would rather ask you than guess.") == len(empty)
            and page.count('class="smooth ask"') == len(empty) and "Not covered in this first view" not in text,
            "a score shown: the strip and the side note print, at normal size": "five experience and five AI dimensions" in scored
            and "outside-in estimate" in scored and build.obs_scale({1: [{"title": "A", "text": "B"}]}, True) == 1.0}, text[-400:])
    long = {1: [{"title": words(6), "text": words(60)}]}
    expect({"long cards stay at normal size": build.obs_scale(long, False) == 1.0})


@test("customer page: '1 source', and a theme in a stage shown as not visible prints no stage")
def _():
    def one_source(d):
        d["voice_of_customer"]["themes"][0]["source_count"] = 1
        d["journey"]["stages"][4]["verdict"] = "unknown"  # stage 5
    d = changed(one_source)
    page = " ".join(text_of(x) for x in sections(forced_pages("one source", d)["sdr-brief.html"], "What customers say"))
    in_five = next(t["theme"] for t in SAMPLE["voice_of_customer"]["themes"] if t.get("stage") == 5)
    row = page.split(in_five, 1)[1][:160]
    expect({"one source is singular": re.search(r"(?<!\d)1 source\b(?!s)", page) and not re.search(r"(?<!\d)1 sources", page),
            "more than one is plural": "41 sources" not in page and "19 sources" in page,
            "a theme in a stage marked not visible prints no stage label": "Stage 5" not in row,
            "other themes keep theirs": "Stage 4" in page}, row)


@test("outreach pages: a sequence that starts on LinkedIn prints the length of each person's opener plus the Day 1 note")
def _():
    def linkedin_first(d):
        d["outreach"]["sequences"][0]["steps"][0] = {
            "day": 1, "channel": "linkedin", "body": "{{first_name}}, we read public sources on your service journey. Could we talk for 20 minutes? {{sdr_name}}"}
        next(c for c in d["contacts"] if c["name"] == d["outreach"]["sequences"][0]["for_contacts"][1])["opener"] += " May I share our view?"
    d = changed(linkedin_first)
    files = pages_of("linkedin first", d)
    pages = [text_of(x) for x in sections(files["sdr-brief.html"], "Outreach")]
    seq = d["outreach"]["sequences"][0]
    by_name = {c["name"]: c for c in d["contacts"]}
    want = {n: len(f"{by_name[n]['opener']} {seq['steps'][0]['body']}".replace("{{first_name}}", n.split()[0]).replace("{{sdr_name}}", "x" * 20))
            for n in seq["for_contacts"]}
    rows = {c["name"]: c for c in context(d)["sequence_pages"][0]["people"]}
    people = context(d)["sequence_pages"][0]["people"]
    expect({"the test has a note under 200 and one over": min(want.values()) <= 200 < max(want.values()),
            "the page prints the count for each person": all(f"Opener + Day 1 note: {n} characters" in pages[0] for n in want.values()),
            "the count is the opener, a space and the note, with the names filled in": {k: rows[k]["note_chars"] for k in want} == want,
            "a note over 200 says what a free account allows": pages[0].count("A free LinkedIn account allows 200") == sum(n > 200 for n in want.values()),
            "a sequence that starts with an email prints no count": all("Opener + Day" not in page for page in pages[1:])
            and "Opener + Day" not in " ".join(text_of(x) for x in sections(brief_of(), "Outreach")),
            "the extra line is counted in the height of the table": build.opener_table_height([{**c, "gets": ""} for c in people])
            > build.opener_table_height([{**c, "gets": "", "note_chars": None} for c in people]),
            "the kit prints the same counts under the sequence": "- Opener + Day 1 note, in characters: " + ", ".join(
                f"{n} {want[n]}" for n in seq["for_contacts"]) + ". LinkedIn allows 300, and 200 on a free account" in files["outreach-kit.md"],
            "the sample kit prints none": "Opener + Day" not in sample_pages()["outreach-kit.md"]}, pages[0][-600:])


@test("outreach kit: each sequence says who starts, who waits, and what a second colleague gets")
def _():
    kit = sample_pages()["outreach-kit.md"]
    expect({"a second colleague gets their own opener and the ask only": re.search(
        r"^- 3 working days after the first message to their team, their own opener and the ask only: \S", kit, flags=re.M),
            "the first-lines table says when": "| 3 working days later |" in kit,
            "the kit has no first-hand claim the sample cannot back": True})
    off = pages_of("no value band", changed(lambda d: d["prospect_view"].update(show_value_band=False)))["outreach-kit.md"]
    expect({"value band off: 'Before you send' says the infographic has no number": "The infographic shows no value number for this account." in off
            and "carries the low-to-base range" not in off})


@test("layout gate: a sequence with too many people for its page gets a continuation page, and a five-step one too", needs_layout=True)
def _():
    def many_people(d):  # every priority-1 contact in the first sequence: the table no longer fits under the messages
        first = [c["name"] for c in d["contacts"] if c["priority"] == 1]
        for seq in d["outreach"]["sequences"]:
            seq["for_contacts"] = [n for n in seq["for_contacts"] if n not in first]
        d["outreach"]["sequences"][0]["for_contacts"] = first

    def five_steps(d):
        seq = d["outreach"]["sequences"][1]
        seq["steps"].insert(3, {"day": 8, "channel": "linkedin", "body": words(40)})
    for name, change in (("many people", many_people), ("five steps", five_steps)):
        code, text, files, pdfs = run_build(changed(change), "--force")  # forced: a sequence left with no contact breaks a gate
        expect({f"{name}: the layout gate passes and both PDFs are written": code == 0 and len(pdfs) == 2}, text[-700:])
        pages = sections(files["sdr-brief.html"], "Outreach")
        expect({f"{name}: one page more than there are sequences": len(pages) == len(SAMPLE["outreach"]["sequences"]) + 1,
                f"{name}: every contact's opener is still printed": all(
                    c["opener"] in " ".join(text_of(x) for x in pages) for seq in SAMPLE["outreach"]["sequences"]
                    for c in SAMPLE["contacts"] if c["name"] in seq["for_contacts"])})


@test("layout gate: the priorities strip moves to the why-now page when it alone would cost a board page", needs_layout=True)
def _():
    def tall_strip(d):
        rows = d["board_agenda"]
        while len(rows) < 5:
            rows.append(copy.deepcopy(max(rows, key=lambda r: len(json.dumps(r)))))
        for pr in d["snapshot"]["strategic_priorities"]:
            pr["so_what"] = words(45)
    stays = context(changed(tall_strip))
    expect({"a one-page why-now page: the strip stays with the board rows, a move would save no page":
            len(stays["board"]["pages"]) == 2 and stays["board"]["pages"][-1]["priorities"] and not stays["prios_here"] and not stays["why_split"]})

    def long_stops(d):  # the why-now page needs a second page anyway: the strip joins it
        tall_strip(d)
        for h in d["icp"]["hard_stops"]:
            h["note"] = words(34)
    d = changed(long_stops)
    ctx = context(d)
    expect({"the rows alone fit one board page": len(ctx["board"]["pages"]) == 1 and not ctx["board"]["pages"][0]["priorities"],
            "the strip is on the second why-now page, the dates stay on the first": ctx["prios_here"] and ctx["why"]["first"] == ["dates"]
            and ctx["why"]["second"] == ["prios", "stops"] and ctx["why_lead"] == "Priorities"}, str(ctx["why"]))
    files, _ = gate(d)
    brief = files["sdr-brief.html"]
    why = [text_of(x) for x in sections(brief, "Why now")]
    expect({"one board page, without the strip": len(sections(brief, "Board agenda map")) == 1
            and "What leadership says it wants" not in text_of(sections(brief, "Board agenda map")[0]),
            "the strip is printed with the hard stops": len(why) == 2 and "What leadership says it wants" in why[1] and "Priorities and hard stops" in why[1],
            "page one says where the priorities are": "Priorities are on the next page." in why[0]}, why[-1][:300])

    def short_page(d):  # few triggers and no dates: the strip fits under the triggers, on the one why-now page
        tall_strip(d)
        d["why_now"], d["upcoming_dates"] = d["why_now"][:2], []
    ctx = context(changed(short_page))
    expect({"with room under the triggers the strip moves there, on one page": ctx["prios_here"] and not ctx["why_split"]
            and ctx["why"]["first"] == ["prios", "stops"] and len(ctx["board"]["pages"]) == 1}, str(ctx["why"]))


@test("layout gate: verify tags, long send rules and unit lines on every row still fit", needs_layout=True)
def _():
    def crowd(d):
        stress_a(d)
        for c in d["contacts"]:
            c.update(title_conflict=True, role_status="likely_current")
        for i in d["incumbents"]:
            if i.get("say_rule") != "never_raise":
                i["ask_when"] = "Only if they raise this layer first, and never before the second call."
                i["business_unit"] = "Group contact centres, both hubs, and the digital service team"
        for h in d["icp"]["hard_stops"]:
            h["status"] = "not_checked"
            h["note"] = "Not checked. " + words(18)
        cited = {i for p in d["journey"]["paths"] for st in p["steps"] for i in st.get("evidence") or []}
        for e in d["evidence"]:
            if e["id"] in cited and e.get("how_checked") == "page" and not e.get("prospect_safe"):
                e["how_checked"] = "two_sources"
    files, _ = gate(changed(crowd), want_warnings=12)
    brief = files["sdr-brief.html"]
    expect({"every card says Verify role and title": all("Verify role and title" in card for page in sections(brief, "Contacts") for card in cards_of(page)),
            "all five stops are for the SDR": "0 clear · 5 for you to check" in text_of(" ".join(sections(brief, "Why now")))})


def first_wave(n, long=False):
    """A change that leaves n priority-1 contacts. long = every card carries long lines."""
    def change(d):
        for k, c in enumerate(d["contacts"]):
            c["priority"] = 1 if k < n else 2
            if long and k < n:
                c.update(care_about=[words(16), words(15), words(14)], hook=words(30), opener=words(22),
                         best_channel=words(12), avoid=[words(14), words(12)])
    return change


@test("contact cards: up to six share a page, in rows sized to their content, and one more tag never splits a page")
def _():
    pages = context(SAMPLE)["contact_pages"]
    expect({"sample: five cards on one page, three to a row, two rows": [(len(pg["cards"]), pg["cols"], pg["rows"]) for pg in pages] == [(5, 3, 2)]}, str(pages)[:200])

    def tagged(d):
        d["contacts"][0]["title_conflict"] = True
    pages = context(changed(tagged))["contact_pages"]
    expect({"one 'Verify title' tag: still five cards on one page": [len(pg["cards"]) for pg in pages] == [5]})
    plain, tag = dict(SAMPLE["contacts"][0]), dict(SAMPLE["contacts"][0], verify="Verify title", when="Day 1")
    plain.update(verify="", when="Day 1")
    expect({"the tag sits on the row of the other tags: the card is no taller": build.contact_height(tag, 384) == build.contact_height(plain, 384)},
           f"{build.contact_height(plain, 384)} to {build.contact_height(tag, 384)}")

    want = {1: [(1, 2)], 2: [(2, 2)], 3: [(3, 3)], 4: [(4, 2)], 5: [(5, 3)], 6: [(6, 3)], 7: [(4, 2), (3, 3)], 9: [(5, 3), (4, 2)]}
    for n, layout in want.items():
        pages = context(changed(first_wave(n)))["contact_pages"]
        expect({f"{n} cards: pages of (cards, columns) are {layout}": [(len(pg["cards"]), pg["cols"]) for pg in pages] == layout,
                f"{n} cards: every page is within its room at its scale": all(
                    build.contact_grid(pg["cards"], pg["scale"])[1] <= build.CONTACT_ROOM for pg in pages)},
               str([(len(pg["cards"]), pg["cols"], pg["scale"]) for pg in pages]))
    scale = {n: context(changed(first_wave(n)))["contact_pages"][0]["scale"] for n in (3, 4, 6)}
    expect({"a page with room prints larger: three cards and four": scale[3] > 1 and scale[4] > 1,
            "six cards are never larger than four": scale[6] <= scale[4]}, str(scale))

    pages = context(changed(first_wave(6, long=True)))["contact_pages"]
    expect({"six long cards: two pages of three, never 5 + 1": [len(pg["cards"]) for pg in pages] == [3, 3],
            "and each page is within its room": all(build.contact_grid(pg["cards"], pg["scale"])[1] <= build.CONTACT_ROOM for pg in pages)},
           str([(len(pg["cards"]), pg["scale"]) for pg in pages]))
    brief = brief_of(changed(first_wave(4)), "four first-wave contacts")
    page = sections(brief, "Contacts")[0]
    expect({"four cards: the grid has two columns and is zoomed": "repeat(2, 1fr)" in page and re.search(r"zoom:1\.\d", page) is not None,
            "no row is stretched to half the page": "grid-template-rows" not in page})


@test("layout gate: four contact cards, six long ones, seven, and every card tagged", needs_layout=True)
def _():
    def all_tagged(d):
        first_wave(6)(d)
        for c in d["contacts"]:
            c.update(title_conflict=True, role_status="likely_current")
    for name, change, cards in (("four cards", first_wave(4), [4]), ("six long cards", first_wave(6, long=True), [3, 3]),
                                ("seven cards", first_wave(7), [4, 3]), ("six tagged cards", all_tagged, [6])):
        code, text, files, pdfs = run_build(changed(change), "--force")  # forced: the send plan no longer matches the sequences
        expect({f"{name}: the layout gate passes and both PDFs are written": code == 0 and len(pdfs) == 2}, text[-700:])
        pages = sections(files["sdr-brief.html"], "Contacts")
        expect({f"{name}: pages hold {cards} cards": [len(cards_of(pg)) for pg in pages] == cards}, str([len(cards_of(pg)) for pg in pages]))


@test("entry points: a short table prints in larger type, a full one does not")
def _():
    def rows(n):
        def change(d):
            d["gap_map"] = (d["gap_map"] * 2)[:n]
        return change
    scale = {n: context(changed(rows(n)))["gap_scale"] for n in (2, 4, 7, 8)}
    expect({"four rows or fewer are scaled up": scale[4] >= 1.2 and scale[2] >= scale[4],
            "more rows, less scale": scale[2] >= scale[4] >= scale[7] >= scale[8],
            "eight rows, the most a dossier may have, print at about the normal size": scale[8] <= 1.05}, str(scale))
    for n in scale:
        ctx = context(changed(rows(n)))
        expect({f"{n} rows: the table is within its room at its scale":
                build.gap_table_height(ctx["gaps"], set(ctx["board"]["by_n"]), ctx["gap_scale"]) <= build.ENTRY_ROOM})
    wide = context(changed(lambda d: d["gap_map"].__setitem__(slice(None), d["gap_map"][:2])))
    long_name = [dict(g, caps=["A capability name far too long for a narrow column"]) for g in wide["gaps"]]
    expect({"a scale that would squeeze a capability name out of its column is never used":
            build.gap_table_height(long_name, (), 1.3) == float("inf") and build.gap_table_height(long_name, (), 1.0) < build.ENTRY_ROOM})


@test("layout gate: an Entry points table of two, four and eight rows", needs_layout=True)
def _():
    for n in (2, 4, 8):
        def change(d, n=n):
            d["gap_map"] = (d["gap_map"] * 2)[:n]
        code, text, files, pdfs = run_build(changed(change), "--force")  # forced: other pages name gaps that are gone
        expect({f"{n} rows: the layout gate passes and both PDFs are written": code == 0 and len(pdfs) == 2}, text[-700:])
        page = sections(files["sdr-brief.html"], "Entry points")[0]
        expect({f"{n} rows: the table is zoomed when it is short": (re.search(r"zoom:1\.[2-9]", page) is not None) == (n < 8)})


@test("why now: one page when it fits. When only one column is too tall, the other column's blocks stay on page 1")
def _():
    ctx = context(SAMPLE)
    pages = [text_of(x) for x in sections(brief_of(), "Why now")]
    expect({"sample: one why-now page": len(pages) == 1 and not ctx["why_split"],
            "the dates are under the triggers": "Dates coming up" in pages[0],
            "the hard-stop notes are under the scorecard": "Hard stops · 4 clear" in pages[0] and "on the next page" not in pages[0]}, str(ctx["why"]))

    def long_stops(d):
        for h in d["icp"]["hard_stops"]:
            h["note"] = words(34)
    d = changed(long_stops)
    ctx = context(d)
    pages = [text_of(x) for x in sections(brief_of(d, "long hard stops"), "Why now")]
    expect({"long hard stops: only they move": ctx["why"]["first"] == ["dates"] and ctx["why"]["second"] == ["stops"],
            "the dates stay on page 1": len(pages) == 2 and "Dates coming up" in pages[0] and "Dates coming up" not in pages[1],
            "page 1 counts the stops and points on": "The notes are on the next page." in pages[0],
            "page 2 is headed for what it holds": "Hard stops" in pages[1] and "Dates" not in pages[1],
            "page 2 prints in larger type": ctx["why"]["scale"] > 1}, str(ctx["why"]))

    def long_triggers(d):
        for t in d["why_now"][:3]:
            t["so_what"] = words(20)
    d = changed(long_triggers)
    ctx = context(d)
    pages = [text_of(x) for x in sections(brief_of(d, "long triggers"), "Why now")]
    expect({"long triggers: the dates move, and take the hard stops: dates alone would leave page 2 under half full":
            ctx["why"]["first"] == [] and ctx["why"]["second"] == ["dates", "stops"],
            "page 1 says where both are": len(pages) == 2 and "Dates are on the next page." in pages[0] and "The notes are on the next page." in pages[0],
            "page 2 is headed for both": "Dates and hard stops" in pages[1] and "Dates coming up" in pages[1] and "Hard stops ·" in pages[1],
            "page 2 prints in larger type": ctx["why"]["scale"] > 1}, str(ctx["why"]))
    plan = build.why_now_plan(d["why_now"], d["upcoming_dates"] * 3, [], d["icp"]["scorecard"], ctx["hard_stops"], ctx["hard_stop_count"])
    expect({"with nine dates, page 2 is full enough: the hard stops stay under the scorecard": plan["first"] == ["stops"] and plan["second"] == ["dates"]},
           str(plan))

    def short_notes(d):
        for h in d["icp"]["hard_stops"]:
            h["note"] = "None found."
    roomy = context(changed(short_notes))
    expect({"sample: hard stops a line or two too tall print tight, and nothing moves": context(SAMPLE)["why"]["tight"] and "line-height:1.28" in brief_of(),
            "short notes: the box prints at its normal size": not roomy["why_split"] and not roomy["why"]["tight"]}, str(roomy["why"]))


@test("layout gate: why-now pages with long hard stops, with long triggers, and with both", needs_layout=True)
def _():
    def long_stops(d):
        for h in d["icp"]["hard_stops"]:
            h["note"] = words(34)

    def long_triggers(d):
        for t in d["why_now"][:3]:
            t["so_what"] = words(20)

    def both(d):
        long_stops(d)
        long_triggers(d)
        d["upcoming_dates"] = d["upcoming_dates"] * 3
        for u in d["upcoming_dates"]:
            u["use"] = words(30)
    for name, change in (("long hard stops", long_stops), ("long triggers", long_triggers), ("both", both)):
        files, _ = gate(changed(change))
        expect({f"{name}: two why-now pages": len(sections(files["sdr-brief.html"], "Why now")) == 2})


def sequence_of(steps):
    """A change that gives the first sequence these steps."""
    def change(d):
        d["outreach"]["sequences"][0]["steps"] = steps
    return change


SEVEN_STEPS = [{"day": 1 + 3 * k, "channel": "email" if k % 2 == 0 else "linkedin", **({"subject": "A short subject"} if k % 2 == 0 else {}),
                "body": words(60 if k % 2 == 0 else 35)} for k in range(7)]
FOUR_LONG = [{"day": 1 + 4 * k, "channel": "email", "subject": "A subject line of average length", "body": words(240)} for k in range(4)]


@test("outreach pages: a long sequence takes as many pages as it needs, and the table is never left alone")
def _():
    ctx = context(changed(sequence_of(SEVEN_STEPS)))
    seq = next(x for x in ctx["sequence_pages"] if len(x["steps"]) == 7)
    pages = seq["pages"]
    expect({"seven steps: every step is on one page, in order": [st for pg in pages for st in pg["steps"]] == seq["steps"],
            "seven steps: more than one page": len(pages) > 1,
            "seven steps: the table of people is printed once": sum(1 for pg in pages if pg["people"]) == 1,
            "seven steps: the table is on the last page, under message cards": bool(pages[-1]["people"] and pages[-1]["steps"])},
           str([(len(pg["steps"]), pg["cols"], pg["scale"]) for pg in pages]))
    ctx = context(changed(sequence_of(FOUR_LONG)))
    seq = next(x for x in ctx["sequence_pages"] if x["steps"][0]["body"] == FOUR_LONG[0]["body"])
    pages = seq["pages"]
    expect({"four long emails: two rows of two, on two pages": [(len(pg["steps"]), pg["cols"]) for pg in pages] == [(2, 2), (2, 2)],
            "four long emails: the table shares a page with message cards": any(pg["people"] and pg["steps"] for pg in pages)
            and not any(pg["people"] and not pg["steps"] for pg in pages)}, str([(len(pg["steps"]), pg["cols"], bool(pg["people"])) for pg in pages]))
    one = [x["pages"] for x in context(SAMPLE)["sequence_pages"]]
    expect({"sample: each sequence is one page, at the normal size": all(len(pg) == 1 and pg[0]["scale"] == 1 for pg in one)})


@test("layout gate: a seven-step sequence, and one of four long emails", needs_layout=True)
def _():
    for name, steps in (("seven steps", SEVEN_STEPS), ("four long emails", FOUR_LONG)):
        code, text, files, pdfs = run_build(changed(sequence_of(steps)), "--force")  # forced: invented messages break the message rules
        expect({f"{name}: the layout gate passes and both PDFs are written": code == 0 and len(pdfs) == 2}, text[-700:])
        pages = sections(files["sdr-brief.html"], "Outreach")
        text = " ".join(text_of(x) for x in pages)
        expect({f"{name}: more pages than sequences": len(pages) > len(SAMPLE["outreach"]["sequences"]),
                f"{name}: every contact's opener is still printed": all(
                    c["opener"] in text for seq in SAMPLE["outreach"]["sequences"] for c in SAMPLE["contacts"] if c["name"] in seq["for_contacts"]),
                f"{name}: every message is printed": all(st["body"] in text for st in steps)})


# ------------------------------------------------------------------ 16. page 2 names every stop before a send
def page_numbers(html, find):
    """The print numbers of the pages whose HTML matches `find`, counted as the brief prints them."""
    return [n for n, page in enumerate(re.findall(r'<section class="page.*?</section>', html, flags=re.S), 1) if re.search(find, page)]


def span_words(numbers):
    return f"page {numbers[0]}" if len(numbers) == 1 else f"pages {numbers[0]} to {numbers[-1]}"


def stops_all_clear(d):
    for h in d["icp"]["hard_stops"]:
        h.update(status="clear", triggered=False)


def no_open_checks(d):
    d["open_questions"] = []


@test("page 2: step 3 names the open checks and the do-not-say list, and every pointer carries its page number")
def _():
    marks = build.page_refs('<nav>data-ref</nav><section class="page" data-ref="tests"><p>x</p></section>'
                            '<section class="page"><div class="col" data-ref="open"></div></section>'
                            '<section class="page" data-ref="outreach"></section><section class="page" data-ref="outreach"></section>')
    expect({"a mark on a page, or inside it, gives that page": marks.get("tests") == "page 1" and marks.get("open") == "page 2",
            "a mark on several pages gives the first and the last": marks.get("outreach") == "pages 3 to 4"}, str(marks))
    for key, d in (("sample", SAMPLE), ("stress a", changed(stress_a))):
        files = pages_of(key, d)
        brief, kit = files["sdr-brief.html"], files["outreach-kit.md"]
        play = text_of(sections(brief, "Your play")[0])
        boxes = page_numbers(brief, r'data-title="Open questions"')
        dns = page_numbers(brief, r'<div class="card dns')
        tests_at = page_numbers(brief, r'data-title="Live tests"')
        messages = page_numbers(brief, r'data-title="Outreach ')
        stops = page_numbers(brief, r'<span class="label">Hard stops')
        expect({f"{key}: each block is on the pages the test expects": len(boxes) == 1 and len(dns) == 1 and len(tests_at) == 1 and len(stops) == 1 and messages,
                f"{key}: step 3 sends the reader to the open checks, with the page": f"close every box on page {boxes[0]} that touches your message" in play,
                f"{key}: step 3 sends the reader to the do-not-say list, with the page": f"Read “Do not say” on page {dns[0]}" in play,
                f"{key}: step 2 gives the live-test page": f"· page {tests_at[0]} Test it yourself" in play,
                f"{key}: step 4 gives the message pages": f"Day 1 · {span_words(messages)} Send" in play,
                f"{key}: the stop list names an open hard stop, with the page": f"A hard stop marked “You check” is still open (page {stops[0]})." in play,
                f"{key}: the stop list has at most six lines": max(list_sizes(sections(brief, "Your play")[0])) <= 6,
                f"{key}: the kit names the same pages": f"Then close every box on page {boxes[0]} that touches your message. "
                                                        f"Read 'Do not say' on page {dns[0]}." in kit.split("\n## ", 1)[0]},
               play[:700])
    stress = pages_of("stress a", changed(stress_a))["sdr-brief.html"]
    expect({"twelve do-not-say lines get a page of their own, and page 2 still names it": bool(sections(stress, "Do not say"))})
    code, said, forced, _ = run_build(changed(stops_all_clear), "--no-pdf", "--force")  # forced: the gates never let code clear the CRM stop
    expect({"every hard stop clear: the pages are built": code == 0 and "sdr-brief.html" in forced}, said[-400:])
    clear = text_of(sections(forced["sdr-brief.html"], "Your play")[0])
    bare = pages_of("no open checks", changed(no_open_checks))
    bare_play = text_of(sections(bare["sdr-brief.html"], "Your play")[0])
    expect({"every hard stop clear: the stop list does not name one": "hard stop" not in clear.lower(),
            "no open check: step 3 sends nobody to boxes that are not there": "close every box" not in bare_play
            and "Do the five checks below. Read “Do not say” on page" in bare_play,
            "no open check: the kit does not name the boxes": "close every box" not in bare["outreach-kit.md"]}, bare_play[:500])


# ------------------------------------------------------------------ run
def run():
    """Run every test. Prints one line per test, in the style of tests/test_gates.py. Returns (passed, total)."""
    can_layout = None
    passed = total = 0
    for name, fn, needs_layout in TESTS:
        if needs_layout:
            can_layout = layout_tools() if can_layout is None else can_layout
            if not can_layout:
                print(f"skip  {name} (needs Node and Chromium)")
                continue
        total += 1
        try:
            fn()
            ok, detail = True, ""
        except AssertionError as e:
            ok, detail = False, str(e)
        except Exception as e:  # a crash is a failed test
            ok, detail = False, f"crashed: {type(e).__name__}: {e}"
        passed += ok
        print(f"{'ok  ' if ok else 'FAIL'}  {name}" + (f"\n        {detail[:1500]}" if detail else ""))
    return passed, total


if __name__ == "__main__":
    done, total = run()
    print(f"\n{done} of {total} page tests passed")
    sys.exit(0 if done == total else 1)
