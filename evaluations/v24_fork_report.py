"""Summarize a v24_forks JSONL, resampling entire boards for uncertainty."""
import json
import sys
from collections import Counter
from random import Random


def summarize(rows):
    pairs = sum(len(r["pairs"]) for r in rows)
    if not pairs:
        return {}
    results = []
    for i in (0, 1):
        metrics = Counter()
        for row in rows:
            for pair in row["pairs"]:
                win, partner, immediate = pair[i]
                metrics["hero"] += win == row["hero"]
                metrics["proposer"] += win == row["proposer"]
                metrics["deal"] += partner == row["hero"]
                metrics["other"] += partner is not None and partner != row["hero"]
                metrics["immediate"] += immediate
        results.append(metrics)
    lost = Counter()
    swings = Counter()
    deltas = []
    for r in rows:
        delta = 0
        for a, b in r["pairs"]:
            if a[1] == r["hero"] and b[1] != r["hero"]:
                lost["redirected" if b[1] else "unfilled"] += 1
            change = int(b[0] == r["hero"]) - int(a[0] == r["hero"])
            swings[change] += 1
            delta += change
        deltas.append(delta / len(r["pairs"]))
    rng = Random(744)
    n = len(rows)
    boot = sorted(sum(rng.choices(deltas, k=n)) / n for _ in range(5000))
    return dict(boards=n, pairs=pairs, published=results[0], trial=results[1],
                lost=lost, swings=swings, delta=sum(deltas)/n, interval=[boot[125], boot[4874]] if n > 1 else None)


def report(rows):
    if not rows or len({r["seed"] for r in rows}) != len(rows):
        raise ValueError("Expected distinct board seeds")
    comparisons = {tuple(r.get("policies", ("Expert", "AdaptiveExpert"))) for r in rows}
    if len(comparisons) != 1:
        raise ValueError("Do not mix different policies")
    counts = Counter()
    for r in rows:
        counts.update(r["counts"])
    forks = [r for r in rows if "pairs" in r]
    if len({len(r["pairs"]) for r in forks}) > 1:
        raise ValueError("Use the same number of futures per board")
    groups = {"all": forks, "below6": [r for r in forks if r["rival"] < 6],
              "6plus": [r for r in forks if r["rival"] >= 6]}
    for r in forks:
        groups.setdefault("/".join(r["kinds"]), []).append(r)
    summaries = {k: summarize(v) for k, v in groups.items()}
    baseline, trial = comparisons.pop()
    if baseline != "Expert":
        for group in summaries.values():
            if group:
                group["baseline"] = group.pop("published")
    return dict(policies=[baseline, trial], boards=len(rows), responses=sum(counts.values()),
                changed=sum(v for k, v in counts.items() if k.endswith("*")),
                counts=counts, groups=summaries)


if __name__ == "__main__":
    with open(sys.argv[1]) as source:
        print(json.dumps(report([json.loads(line) for line in source]), indent=2))
