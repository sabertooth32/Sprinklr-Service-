# Account Radar — working rules for this repo

This repo is a tool for Sprinklr Service SDRs in APJI. One account name in, one validated account pack out.

## Map

| Path | What |
|---|---|
| `.claude/skills/account-radar/SKILL.md` | The SDR entry point: `/account-radar <company>` |
| `.claude/workflows/account-radar.js` | Orchestration: scope → research (two waves) → validate → digest → synthesise → catch-up check → build → QA. Also the model and search cap per agent. Args: `account`, `run_date`, `slug`, `region`, `notes`, `stop_after`, `session_model` |
| `swarm/briefs/` | One plain-text brief per agent. Change behaviour here, not in code |
| `framework/` | ICP, evidence standard, maturity models, value model, gates, capability map |
| `framework/data/sprinklr-service-facts.json` | The only Sprinklr facts agents may use |
| `.claude/skills/portal-runner/SKILL.md` | Runs requests from the SDR portal queue, unattended |
| `engine/` | Schema, fact join (`digest.py`), code gates (`validate.py`), value model, templates, PDF renderer |
| `tests/test_gates.py` | Breaks a copy of the sample on purpose. Every break must fail the gates. Also runs the two files below |
| `tests/test_digest.py` | Tests of the digest and the part merge |
| `tests/test_pages.py` | Tests of the built pages and the layout gate |
| `web/` | Portal page and clickable prototype |
| `accounts/_sample/` | Fictional sample account, safe to commit |
| `accounts/<slug>/` | Real account work. Git-ignored. Never commit. Source PDFs go in its `inputs/` folder |

## Commands

```
python3 engine/validate.py accounts/<slug>/dossier.json    # code gates G5, G6
python3 engine/build.py accounts/<slug>/dossier.json       # deletes old outputs, then HTML + PDF + outreach kit + out/build_report.json. Exit 2 = layout gate failed, no PDF
python3 engine/digest.py accounts/<slug> --run-date YYYY-MM-DD   # joins findings to their check results
python3 tests/test_gates.py                                # all tests (gate, digest, page); about 1 minute; needs Node + Playwright
python3 tests/test_digest.py                               # digest and merge tests only
python3 tests/test_pages.py                                # page tests only; layout tests are skipped without Node + Chromium
python3 engine/checkpoint.py save accounts/<slug>          # one JSON file of the work folder; `restore` puts it back
NO_BRAND_ASSETS=1 python3 engine/build.py accounts/_sample/dossier.json          # build the sample: no logo, no licensed fonts
SHOTS=1 NO_BRAND_ASSETS=1 python3 engine/build.py accounts/_sample/dossier.json  # also writes page images to out/shots/
```

## Rules

1. Real account data never goes into git. This repository is public. In docs and examples, use only the fictional sample or "the pilot account".
2. Every claim needs a source and a date. Follow `framework/02-evidence-standard.md`.
3. Agents read public information only. They never contact a prospect or its support channels. Live tests are run by the SDR as an ordinary customer, never as Sprinklr (`framework/08-live-test-rules.md`).
4. Never send outreach for an SDR. Draft only.
5. Prospect-facing text: no people, no vendor names, no inferred facts, sentences under 20 words.
6. Fix content in the dossier, not in the templates. Change templates only to improve every account.
7. After changing a template or the engine, rebuild `accounts/_sample` and look at the pages.
8. Writing style everywhere: short sentences, plain words, tables before paragraphs.
9. Brand: follow `engine/theme/sprinklr.json` (from the Sprinklr Brand Style Guide 2026). Headlines in sentence case, black. Never more than six bullets. The logo and font files in `engine/theme/brand/` are git-ignored.
10. Run `python3 tests/test_gates.py` before committing any engine change. Every test must pass.
11. The sample is always built without brand assets (`NO_BRAND_ASSETS=1`).
