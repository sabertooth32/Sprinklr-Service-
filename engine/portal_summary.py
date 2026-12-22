#!/usr/bin/env python3
"""Print the short summary the SDR portal shows for a finished pack.

Usage: python3 engine/portal_summary.py accounts/<slug>/dossier.json

It refuses (exit code 1) unless out/build_report.json says the pack was built from this exact
dossier, and that validation and the layout gate both passed. If it refuses, rebuild first.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import build  # noqa: E402
import validate as gates  # noqa: E402


def check_build(path):
    """Return a reason to refuse, or None when the build on disk matches the dossier."""
    if not path.is_file():
        return f"no dossier at {path}."
    report_path = path.parent / "out" / "build_report.json"
    if not report_path.is_file():
        return f"no build report at {report_path}. Run engine/build.py first."
    try:
        report = json.loads(report_path.read_text())
    except json.JSONDecodeError:
        return "the build report is not valid JSON. Run engine/build.py again."
    if report.get("dossier_sha256") != build.dossier_sha256(path):
        return "the dossier changed after the last build. Run engine/build.py again."
    if report.get("validation_passed") is not True:
        return "the last build did not pass validation."
    if report.get("layout_passed") is not True:
        return "the last build did not pass the layout gate."
    missing = [name for name in ("sdr-brief.pdf", "prospect-infographic.pdf", "outreach-kit.md") if not (path.parent / "out" / name).is_file()]
    if missing:
        return f"the build is missing {', '.join(missing)}. Run engine/build.py again."
    return None


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    path = Path(sys.argv[1]).resolve()
    problem = check_build(path)
    if problem:
        print(f"Refused: {problem}", file=sys.stderr)
        sys.exit(1)
    try:
        d = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:  # the build report matched, so this is rare: the file changed under us
        print(f"Refused: the dossier cannot be read ({type(e).__name__}). Run engine/build.py again.", file=sys.stderr)
        sys.exit(1)
    idx = gates.indexes(d)
    cov = build.coverage(d)
    early = any(ch.get("questions") for ch in d["channels"]) and gates.depth(d)["early_read"]
    e, a = idx["experience"], idx["ai"]
    p1 = [c for c in d["contacts"] if c["priority"] == 1]
    print(json.dumps({
        "fit": f"Tier {d['icp']['tier']} · {build.score_text(d['icp']['total'])}",
        "experience": f"{e} · {gates.exp_level(e)[1]}" if e is not None and cov["exp_ok"] and not early else "Early read",
        "ai": f"{a} · {gates.ai_level(a)[1]}" if a is not None and cov["ai_ok"] and not early else "Early read",
        "contacts": f"{len(p1)} people",
        "ways": [ep["title"] for ep in d["entry_points"]][:3],
        "why_now": d["snapshot"]["why_now_headline"],
        "open_points": len(d.get("open_questions", [])),
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
