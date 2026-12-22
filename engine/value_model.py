"""Illustrative business case for a Sprinklr Service account dossier.

Five levers, applied in order on what is left, so nothing is counted twice.
See framework/04-value-model.md. All rates live in value_defaults.json.

Cost per contact starts from US benchmarks. It is scaled to the account's country by agent cost:
local yearly cost of one agent divided by the US reference cost, never above 1. So a low-cost
market is not valued at US prices. An explicit override in the dossier replaces the scaled number.

Overrides from the dossier are typed and bounded. A bad override is dropped, never used,
and listed under 'override_problems'. The validator turns each one into a failure.
"""
import json
import math
from pathlib import Path

HERE = Path(__file__).parent
SCENARIOS = ("low", "base", "high")
CURRENCY = "US$"
CURRENCY_NOTE = "US$ benchmark, not the account's currency"

RATE_MAX = 0.5        # no lever rate and no repeat share above 50%
UNIT_COST_MAX_X = 3   # a cost-per-contact override may be at most 3 times the benchmark
BOUNDS = {            # scalar overrides: (lowest, highest)
    "repeat_share": (0, RATE_MAX),
    "handle_time_realisation": (0, 1),
    "contacts_per_agent_per_year": (1000, 50000),
    "agents_per_qa_analyst": (5, 200),
    "loaded_cost_per_agent_usd": (2000, 200000),
}
KNOWN_OVERRIDES = set(BOUNDS) | {"cost_per_contact_usd", "levers"}


def load_defaults():
    return json.loads((HERE / "value_defaults.json").read_text())


def is_number(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def sig2(x):
    """Round to two significant figures. No false precision."""
    if not x or not is_number(x):
        return 0
    digits = 1 - int(math.floor(math.log10(abs(x))))
    return round(x, digits)


def money(x, symbol=CURRENCY):
    x = sig2(x)
    if x >= 1e9:
        return f"{symbol}{x / 1e9:.1f}B".replace(".0B", "B")
    if x >= 1e6:
        s = f"{x / 1e6:.1f}" if x < 1e7 else f"{x / 1e6:.0f}"
        return f"{symbol}{s.removesuffix('.0')}M"
    if x >= 1e3:
        return f"{symbol}{x / 1e3:.0f}K"
    return f"{symbol}{x:.0f}"


def count(x):
    x = sig2(x)
    if x >= 1e6:
        s = f"{x / 1e6:.1f}" if x < 1e7 else f"{x / 1e6:.0f}"
        return f"{s.removesuffix('.0')}M"
    if x >= 1e3:
        return f"{x / 1e3:.0f}K"
    return f"{x:.0f}"


def clean_overrides(over, defaults=None):
    """Check business_case.overrides. Return (clean, problems).

    clean holds only values of the right type inside their bounds. problems is a list of short sentences.
    """
    d = defaults or load_defaults()
    clean, problems = {}, []
    if over is None:
        return clean, problems
    if not isinstance(over, dict):
        return clean, ["must be an object of named overrides"]

    def show(v):
        return json.dumps(v)[:30]

    for key in over:
        if key not in KNOWN_OVERRIDES and not str(key).startswith("_"):
            problems.append(f"unknown key '{key}'. Allowed: {', '.join(sorted(KNOWN_OVERRIDES))}")

    unit = over.get("cost_per_contact_usd")
    if unit is not None:
        if not isinstance(unit, dict):
            problems.append("cost_per_contact_usd must be an object, one number per contact type")
        else:
            for t, v in unit.items():
                ref = (d["cost_per_contact_usd"].get(t) or {}).get("value")
                if ref is None:
                    problems.append(f"cost_per_contact_usd.{t}: unknown contact type")
                elif not is_number(v):
                    problems.append(f"cost_per_contact_usd.{t} must be a number, got {show(v)}")
                elif not 0 < v <= ref * UNIT_COST_MAX_X:
                    problems.append(f"cost_per_contact_usd.{t} is {v:g}. Keep it above 0 and at most {ref * UNIT_COST_MAX_X:.2f} "
                                    f"({UNIT_COST_MAX_X} times the benchmark)")
                else:
                    clean.setdefault("cost_per_contact_usd", {})[t] = v

    for key, (lo, hi) in BOUNDS.items():
        if key not in over:
            continue
        v = over[key]
        if not is_number(v):
            problems.append(f"{key} must be a number, got {show(v)}")
        elif not lo <= v <= hi:
            problems.append(f"{key} is {v:g}. Keep it between {lo:g} and {hi:g}")
        else:
            clean[key] = v

    levers = over.get("levers")
    if levers is not None:
        if not isinstance(levers, dict):
            problems.append("levers must be an object, one entry per lever")
        else:
            for k, rates in levers.items():
                if k not in d["levers"]:
                    problems.append(f"levers.{k}: unknown lever")
                    continue
                if not isinstance(rates, dict):
                    problems.append(f"levers.{k} must be an object with low, base and high")
                    continue
                for s, v in rates.items():
                    if s not in SCENARIOS:
                        problems.append(f"levers.{k}.{s}: unknown scenario")
                    elif not is_number(v):
                        problems.append(f"levers.{k}.{s} must be a number, got {show(v)}")
                    elif not 0 <= v <= RATE_MAX:
                        problems.append(f"levers.{k}.{s} is {v:g}. A rate must be between 0 and {RATE_MAX:g}")
                    else:
                        clean.setdefault("levers", {}).setdefault(k, {})[s] = v
    return clean, problems


def compute(dossier, defaults=None):
    d = defaults or load_defaults()
    bc = dossier.get("business_case") or {}
    over, problems = clean_overrides(bc.get("overrides"), d)
    assisted = d["assisted_types"]
    repeat_share = over.get("repeat_share", d["repeat_share"]["value"])
    realisation = over.get("handle_time_realisation", d["handle_time_realisation"]["value"])
    per_agent = over.get("contacts_per_agent_per_year", d["contacts_per_agent_per_year"]["value"])
    qa_span = over.get("agents_per_qa_analyst", d["agents_per_qa_analyst"]["value"])
    country = bc.get("agent_cost_country", "default")
    table = d["loaded_cost_per_agent_usd"]
    country_known = is_number(table.get(country))
    loaded = over.get("loaded_cost_per_agent_usd", table[country] if country_known else table["default"])
    fte = bc.get("agents_fte") if isinstance(bc.get("agents_fte"), dict) else {}

    # Cost per contact: the US benchmark, scaled down where local agent cost is below the US reference.
    benchmark = {k: v["value"] for k, v in d["cost_per_contact_usd"].items()}
    us_ref = (d.get("us_reference_loaded_cost_per_agent_usd") or {}).get("value")
    factor = min(1.0, loaded / us_ref) if is_number(us_ref) and us_ref > 0 else 1.0
    unit = {k: v * factor for k, v in benchmark.items()}
    unit.update(over.get("cost_per_contact_usd", {}))

    out = {"scenarios": {}, "unit_costs": unit, "loaded_cost_per_agent_usd": loaded}
    for s in SCENARIOS:
        vol = {t: 0.0 for t in assisted}
        for ch in dossier.get("channels", []):
            t = ch.get("type")
            v = (ch.get("volume") or {}).get(s)
            if t in vol and is_number(v) and v > 0:
                vol[t] += float(v)
        assisted_total = sum(vol.values())
        cost_today = sum(vol[t] * unit[t] for t in assisted)
        given = fte.get(s)
        agents = given if is_number(given) and given > 0 else assisted_total / per_agent
        r = {k: over.get("levers", {}).get(k, {}).get(s, lv[s]) for k, lv in d["levers"].items()}

        levers = {}
        # 1 AI resolution
        contained = {t: vol[t] * r["ai_resolution"] for t in assisted}
        levers["ai_resolution"] = sum(contained[t] * max(unit[t] - unit["ai_resolved"], 0) for t in assisted)
        for t in assisted:
            vol[t] -= contained[t]
        # 2 Fewer repeat contacts
        removed = {t: vol[t] * repeat_share * r["repeat_reduction"] for t in assisted}
        levers["repeat_reduction"] = sum(removed[t] * unit[t] for t in assisted)
        for t in assisted:
            vol[t] -= removed[t]
        # 3 Voice to messaging
        shift = vol["voice"] * r["voice_shift"]
        levers["voice_shift"] = shift * max(unit["voice"] - unit["messaging"], 0)
        vol["voice"] -= shift
        vol["messaging"] += shift
        # 4 Faster handling
        remaining_cost = sum(vol[t] * unit[t] for t in assisted)
        levers["handle_time"] = remaining_cost * r["handle_time"] * realisation
        # 5 Automated quality, on the agents that are left after levers 1 to 4.
        # Fewer contacts and shorter handling mean fewer agents to sample, so the saving is not counted twice.
        remaining_share = (sum(vol.values()) / assisted_total) if assisted_total else 0
        agents_remaining = agents * remaining_share * (1 - r["handle_time"] * realisation)
        levers["quality_automation"] = (agents_remaining / qa_span) * r["quality_automation"] * loaded
        levers = {k: max(v, 0.0) for k, v in levers.items()}

        total = sum(levers.values())
        out["scenarios"][s] = {
            "assisted_contacts": assisted_total,
            "cost_to_serve": cost_today,
            "agents_fte": agents,
            "agents_implied": assisted_total / per_agent,  # what the contact volume alone implies. The validator bounds agents_fte by it
            "agents_remaining": agents_remaining,
            "levers": levers,
            "total": total,
            "pct_of_cost": (total / cost_today) if cost_today else 0,
            "ai_resolved_contacts": sum(contained.values()),
            "rates": r,
        }
    out["lever_labels"] = {k: v["label"] for k, v in d["levers"].items()}
    out["lever_meta"] = d["levers"]
    out["credibility_note"] = d["credibility_note"]
    out["defaults"] = d
    # New keys. Existing keys above keep their meaning.
    out["currency"] = CURRENCY
    out["currency_note"] = CURRENCY_NOTE
    out["override_problems"] = problems
    out["contacts_per_agent_per_year"] = per_agent
    out["agent_cost_country"] = country if country_known else "default"
    out["unit_costs_benchmark"] = benchmark
    out["unit_cost_factor"] = factor
    out["unit_cost_overridden"] = sorted(over.get("cost_per_contact_usd", {}))
    out["unit_cost_basis"] = ("US benchmark" if factor >= 1 else
                              f"US benchmark x {factor:.2f}, scaled by local agent cost (planning assumption)")
    # Kept for older callers. Nothing to caution once the unit cost follows the country. It speaks only when it cannot.
    out["unit_cost_caution"] = None if is_number(us_ref) and us_ref > 0 else \
        "cost per contact is a US benchmark and could not be scaled to the country. value_defaults.json has no US reference agent cost"
    return out


if __name__ == "__main__":
    import sys
    dossier = json.loads(Path(sys.argv[1]).read_text())
    res = compute(dossier)
    for p in res["override_problems"]:
        print(f"ignored override: {p}")
    for s in SCENARIOS:
        sc = res["scenarios"][s]
        print(f"{s:>5}: contacts {count(sc['assisted_contacts'])}, cost to serve {money(sc['cost_to_serve'])}, "
              f"value {money(sc['total'])} ({sc['pct_of_cost']:.0%})")
        for k, v in sc["levers"].items():
            print(f"        {res['lever_labels'][k]:<26} {money(v)}")
    print(f"Cost per contact: {res['unit_cost_basis']}. Currency: {res['currency_note']}.")
