"""Read finished compact V3 screens with Python's standard library.

Run python evaluations/v3_scorecard.py [path/to/v3_screens.json] [--json].
Boards count distinct seed assignments. Shared controls count once per screen.
Exact paired p-values are two-sided and unadjusted for screening. These checks
establish internal consistency only. The archive cannot authenticate a trace,
verify board geometry or establish that every completed run was included.
"""
import argparse
import json
from math import comb
from pathlib import Path
import re


DEFAULT = Path(__file__).with_name("deal_data") / "v3_screens.json"
COUNTERS = {"early", "fallback", "forks", "missing", "offturn", "over_budget",
            "partial_moves", "requests", "under_two"}


def _unique(items):
    obj = dict(items)
    if len(obj) != len(items):
        raise ValueError("duplicate JSON key")
    return obj


def _names(items):
    return (isinstance(items, list) and items and
            all(isinstance(s, str) and s.strip() for s in items) and len(set(items)) == len(items))


def _digest(value, length=64):
    return isinstance(value, str) and len(value) == length and re.fullmatch("[0-9a-f]+", value)


def _arm(row, n):
    if not isinstance(row, dict) or not _digest(row.get("actions")):
        raise ValueError("missing action digest")
    bits = row.get("outcomes")
    if not isinstance(bits, str) or len(bits) != n or set(bits) - set("01"):
        raise ValueError("invalid outcome vector")
    offers, moves = row.get("offers"), row.get("moves")
    if type(offers) != int or type(moves) != int or not (0 <= offers <= moves and moves >= n):
        raise ValueError("invalid action totals")
    ms = row.get("latency_ms")
    if (not isinstance(ms, list) or len(ms) != 4 or
            not all(type(v) in (float, int) and 0 <= v < float("inf") for v in ms)
            or sorted(ms) != ms):
        raise ValueError("invalid latency percentiles")
    hero, total = row.get("hero"), row.get("all_seats")
    for counters in (hero, total):
        if (not isinstance(counters, dict) or not COUNTERS <= counters.keys()
                or any(type(v) != int or v < 0 for v in counters.values())):
            raise ValueError("invalid monitor totals")
    if hero.keys() != total.keys() or any(hero[k] > total[k] for k in hero):
        raise ValueError("inconsistent hero totals")
    return bits


def _paired(a, b):
    gains = sum(x < y for x, y in zip(a, b))
    losses = sum(x > y for x, y in zip(a, b))
    n = gains + losses
    tail = sum(comb(n, i) for i in range(min(gains, losses) + 1))
    return dict(boards=len(a), control_wins=a.count("1"), wins=b.count("1"),
                gains=gains, losses=losses, delta_pp=100 * (gains - losses) / len(a),
                p=min(1.0, 2 * tail / 2**n))


def summarize(panels):
    if not isinstance(panels, dict) or not panels:
        raise ValueError("no complete screens")
    screens = {}
    boards = games = 0
    spans = []
    for label, panel in panels.items():
        if not isinstance(label, str) or not label.strip() or not isinstance(panel, dict):
            raise ValueError("invalid screen")
        cfg, arms = panel.get("source"), panel.get("arms")
        if (not isinstance(cfg, dict) or not isinstance(arms, dict)
                or not _digest(cfg.get("digest")) or not _digest(cfg.get("revision"), 40)):
            raise ValueError(f"{label}: invalid provenance")
        fields, names = cfg.get("fields"), cfg.get("policies")
        start, n = cfg.get("start"), cfg.get("count")
        if (not _names(fields) or not _names(names) or len(names) < 2 or set(names) != set(arms)
                or type(start) != int or start < 0 or type(n) != int or n <= 0 or n % (4 * len(fields))
                or ({"challenge", "pressure"}.intersection(fields)
                    and (len(fields) != 1 or n % 96 or start % 4))):
            raise ValueError(f"{label}: invalid or incomplete grid")
        if any(start < end and start + n > begin for begin, end in spans):
            raise ValueError(f"{label}: overlapping seeds")
        spans.append((start, start + n))
        boards += n
        games += n * len(names)
        control = _arm(arms[names[0]], n)
        results = {}
        for name in names[1:]:
            trial = _arm(arms[name], n)
            result = _paired(control, trial)
            result["seats"] = {str(i): _paired(control[i::4], trial[i::4]) for i in range(4)}
            result["fields"] = {}
            for i, field in enumerate(fields):
                def subset(bits):
                    return "".join(bits[j:j+4] for j in range(i*4, n, 4*len(fields)))
                result["fields"][field] = _paired(subset(control), subset(trial))
            results[name] = result
        screens[label] = dict(control=names[0], boards=n, games=n * len(names), trials=results)
    return dict(boards=boards, games=games, screens=screens)


def read(path=DEFAULT):
    return summarize(json.loads(Path(path).read_text(encoding="utf-8"), object_pairs_hook=_unique))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", nargs="?", default=DEFAULT, type=Path)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    try:
        report = read(args.file)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    if args.json:
        print(json.dumps(report, indent=2))
        return
    print(f"{report['boards']} board seeds, {report['games']} games. Exact paired p, unadjusted.")
    for label, screen in report["screens"].items():
        print(f"{label} vs {screen['control']} ({screen['boards']} boards, {screen['games']} games)")
        for name, r in screen["trials"].items():
            print(f"  {name} {r['control_wins']} -> {r['wins']} wins  +{r['gains']}/-{r['losses']}"
                  f"  {r['delta_pp']:+.2f} pp  p={r['p']:.6g}")
            for group in ("fields", "seats"):
                print(f"    {group}", "  ".join(f"{k} +{s['gains']}/-{s['losses']}"
                                                for k, s in r[group].items()))


if __name__ == "__main__":
    main()
