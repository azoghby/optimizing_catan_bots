"""Audit paired trials by lineup, seating order and first differing action.

Each game contributes to one bucket per breakdown. First changes describe
where play diverged, not which move caused a win. Same-kind differences
include a changed tile, trade bundle or other action argument.
"""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path

from .v18_gate import TABLES
from .v20_cycle import summarize

LINEUPS = dict(enumerate(TABLES))
LINEUPS[3] = ('fast25',) * 3
LINEUPS[4] = ('fast27',) * 3


def grouped(rows, names, key):
    buckets = defaultdict(list)
    for row in rows:
        buckets[key(row)].append(row)
    return {k: summarize(group, *names) for k, group in sorted(buckets.items())}


def results(rows):
    if not rows:
        raise ValueError("No boards")
    names = list(rows[0]["winners"])
    if len({r["seed"] for r in rows}) != len(rows):
        raise ValueError("Overlapping board seeds")
    if len(names) != 2 or any(list(r["winners"]) != names for r in rows):
        raise ValueError("Use one ordered pair of policies per report")
    if any(None in r["winners"].values() for r in rows):
        raise ValueError("Unfinished game")

    def first_change(row):
        change = row["changes"][names[1]]
        if change is None:
            if len(set(row["winners"].values())) != 1:
                raise ValueError(f"Inconsistent unchanged replay on seed {row['seed']}")
            return "unchanged"
        if len(change) != 2 or not all(isinstance(kind, str) for kind in change):
            raise ValueError(f"Malformed first change on seed {row['seed']}")
        return " -> ".join(change)

    tables = grouped(rows, names, lambda r: r["table"])
    trades = {}
    if all("trades" in row for row in rows):
        for name in names:
            totals = Counter()
            for row in rows:
                totals.update(row["trades"][name])
            trades[name] = dict(totals)
    return dict(policies=names, trades=trades, overall=summarize(rows, *names), tables=tables,
                lineups={i: LINEUPS[i] for i in tables},
                seats=grouped(rows, names, lambda r: r.get("seat", -1)),
                first_changes=grouped(rows, names, first_change))


def reports(paths):
    """Pool only like comparisons. Split a multi-challenger block by candidate."""
    pairs = defaultdict(list)
    for path in paths:
        summary = json.loads(path.with_suffix(".json").read_text())
        base = summary["baseline"]
        rows = list(map(json.loads, path.read_text().splitlines()))
        for name, expected in summary["results"].items():
            if len(rows) != expected["pairs"]:
                raise ValueError(f"Board count mismatch in {path}")
            pair = (base, name)
            for row in rows:
                winners = {policy: row["winners"][policy] for policy in pair}
                pairs[pair].append(dict(row, winners=winners))
    return [results(rows) for rows in pairs.values()]


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("blocks", type=int, nargs="+")
    paths = [Path(f".local/v20/cycle-{start}.jsonl") for start in ap.parse_args().blocks]
    for path in paths:
        if not path.with_suffix(".json").is_file():
            ap.error(f"Missing completed block {path.stem}")
    audits = reports(paths)
    print(json.dumps(audits[0] if len(audits) == 1 else audits, indent=2))
