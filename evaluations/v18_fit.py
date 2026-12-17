"""Fit a seed-bootstrap ensemble to matched full-game action outcomes."""
from collections import defaultdict
import json
from random import Random

from bots.v18 import FEATURES, MODEL, choose_index
from .eval_fit_midgame import fit, MARGIN
from .v18_corpus import ARCHIVE, ROOT, split_for_seed


def partitions(paths):
    unique = {}
    for path in paths:
        if not path.exists():
            continue
        for line in path.read_text().splitlines():
            r = json.loads(line)
            if r["source"] not in ARCHIVE or split_for_seed(r["seed"]) == "test":
                continue
            opts, worlds = r["options"], r["paired"]
            if (not worlds or len(worlds) != r["samples"] or len(opts) < 2
                    or any(len(w) != len(opts) or any(x not in (0, 1) for x in w) for w in worlds)
                    or any(o["wins"] != sum(w[i] for w in worlds)
                           or len(o["features"]) != len(FEATURES) for i, o in enumerate(opts))):
                raise ValueError("Invalid paired outcomes")
            # New v17 continuations replace legacy samples of the same decision.
            unique[r["seed"], r["move"]] = r
    data = {"train": [], "validation": []}
    for key in sorted(unique):
        data[split_for_seed(key[0])].append(unique[key])
    return data


def train(rows):
    groups = defaultdict(list)
    for row in rows:
        groups[row["seed"]].append(row)
    if not groups:
        raise ValueError("No simulated training decisions")
    rng = Random(18)
    weights = []
    for _ in range(32):
        # Distinct IDs keep repeated bootstrap draws from cancelling in fit().
        draw = rng.choices(list(groups.values()), k=len(groups))
        weights.append(fit([dict(r, board=i) for i, group in enumerate(draw)
                            for r in group]).tolist())
    return dict(features=list(FEATURES), weights=weights, margin=MARGIN)


def main():
    data = partitions([ROOT / "midgame-study/labels.jsonl", MODEL.with_name("labels.jsonl")])
    model = train(data["train"])
    report = {k: len(rows) for k, rows in data.items()}
    changes = gain = 0
    for row in data["validation"]:
        opts = row["options"]
        i = choose_index([o["features"] for o in opts], model)
        changes += int(i != 0)
        gain += (opts[i]["wins"] - opts[0]["wins"]) / row["samples"]
    report.update(validation_changes=changes, mean_label_delta=(
        gain / report["validation"] if report["validation"] else None))
    MODEL.parent.mkdir(exist_ok=True, parents=True)
    MODEL.write_text(json.dumps(model) + "\n")
    MODEL.with_name("fit.json").write_text(json.dumps(report, indent=2) + "\n")
    print(report)


if __name__ == "__main__":
    main()
