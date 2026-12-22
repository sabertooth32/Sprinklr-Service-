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
    expect({"wave 1 is one person per team": waves[0] == {"wait": 0, "names": ["A", "C"]},
            "the second colleague waits 3 working days": waves[1] == {"wait": 3, "names": ["B"]},
            "the third waits 6": waves[2] == {"wait": 6, "names": ["D"]},
            "day 1 is those two": first == ["A", "C"],
            "no names, no plan": build.send_plans([{"for_contacts": []}], [])[0] == [{"waves": [], "later": []}]}, str(plans))


@test("colleagues: one plan for every sequence. Two colleagues in two sequences never share day 1")
def _():
    team = people(("A", "service", 1), ("B", "service", 1), ("C", "digital", 1), ("D", "social", 2), ("E", "risk", 3))
    plans, first, place = build.send_plans([{"for_contacts": ["A", "D"]}, {"for_contacts": ["C", "B", "E"]}], team)
    expect({"day 1 is one priority-1 person per team, across the sequences": first == ["A", "C"],
            "the colleague in the second sequence waits 3 working days": plans[1]["waves"] == [{"wait": 0, "names": ["C"]}, {"wait": 3, "names": ["B"]}],
            "a priority 2 contact is in no wave, and carries the rule": plans[0]["waves"] == [{"wait": 0, "names": ["A"]}]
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
            "the kit says the same": pair[1] not in " ".join(first_lines) and f"- 3 working days later, second paragraph reworded: {pair[1]}" in kit},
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
            "play: next person 3 working days later, reworded": "3 working days later, with the second paragraph reworded" in play,
            "play: never the same message on one day": SAME_DAY in play,
            "play: no 'send to all priority-1 contacts'": "priority-1 contacts, on each person" not in play,
            "there are outreach pages": len(outreach) == len(SAMPLE["outreach"]["sequences"]),
            "every outreach page: one person per team first": all("one person per team first" in t for t in outreach),
            "every outreach page: 3 working days, reworded": all(re.search(r"\d+ working days later, with the second paragraph reworded", t) for t in outreach),
            "every outreach page: never on one day": all(SAME_DAY in t for t in outreach)}, play[-400:])
    plans = [seq["plan"] for seq in context(SAMPLE)["sequence_pages"]]
    expect({"two colleagues in one team are never in the same wave": all(
        len({team_of[n] for n in w["names"]}) == len(w["names"]) for plan in plans for w in plan)}, str(plans))


@test("colleagues: the outreach kit gives the rule and the order")
def _():
    kit = sample_pages()["outreach-kit.md"]
    expect({"one person per team first": "Message one person per team first." in kit,
            "3 working days, reworded": "3 working days later, with the second paragraph reworded" in kit,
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
            "attaching the infographic is still the play": "Attach the infographic" in brief})
    hidden = pages_of("no value band", changed(lambda d: d["prospect_view"].update(show_value_band=False)))
    expect({"band off: the brief says the infographic has no number": "The infographic shows no value number for this account." in hidden["sdr-brief.html"],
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
    discovery = text_of(sections(brief, "Discovery")[0])
    expect({"the sample has more ask lines than detail cards": len(asks) > 3 and sum(a in detail for a in asks) < len(asks),
            "every ask line is on the discovery page": all(a in discovery for a in asks),
            "each with its scorecard row": all(i["layer"] in discovery for i in SAMPLE["incumbents"] if i.get("ask_line")),
            "a row we must never raise has no question there": not any(
                i["layer"] in discovery.split("Tool questions", 1)[1] for i in SAMPLE["incumbents"] if i.get("say_rule") == "never_raise"),
            "the scorecard page says where they are": "Each row's ask line is on the Discovery page." in text_of(sections(brief, "Incumbent scorecard")[0]),
            "a question asked twice is marked": "Also question" in discovery})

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
    ctx = context(changed(long_messages))
    expect({"when the messages leave no room, the table is left out": ctx["sequence_pages"][0]["people"] == [] and ctx["sequence_pages"][1]["people"]})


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
