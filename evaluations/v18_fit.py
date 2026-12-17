"""Fit a seed-bootstrap ensemble to matched full-game action outcomes."""
import argparse
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
from random import Random

from bots.v18 import FEATURES, MODEL, choose_index
from .eval_fit_midgame import fit, MARGIN
from .v18_corpus import ARCHIVE, ROOT, split_for_seed


def partitions(paths, *, fresh_limit=None, selfplay=(), counts=None):
    if counts is not None and (len(counts) != len(selfplay) or any(n < 1 for n in counts)):
        raise ValueError("Provide one positive count per self-play file")
    limits = dict(zip(selfplay, counts)) if counts is not None else {}
    unique = {}
    fresh_keys = set()
    generated_seeds = set()
    for path in [*paths, *selfplay]:
        if not path.exists() and path not in selfplay:
            continue
        lines = path.read_text().splitlines()
        if path in limits:
            if len(lines) < limits[path]:
                raise ValueError(f"Not enough completed games in {path.name}")
            lines = lines[:limits[path]]
        for line in lines:
            r = json.loads(line)
            if path in selfplay:
                seed = r["seed"]
                if (r["source"] != "v18_selfplay" or not 19_000_000 <= seed < 20_000_000
                        or split_for_seed(seed) != "train" or seed in generated_seeds
                        or len(r["parent_sha256"]) != 64):
                    raise ValueError("Invalid or repeated self-play seed")
                generated_seeds.add(seed)
            elif r["source"] not in ARCHIVE or split_for_seed(r["seed"]) == "test":
                continue
            if fresh_limit is not None and paths and path == paths[-1]:
                key = r["seed"], r["move"]
                if key not in fresh_keys and len(fresh_keys) >= fresh_limit:
                    continue
                fresh_keys.add(key)
            opts, worlds = r["options"], r["paired"]
            if (not worlds or len(worlds) != r["samples"] or len(opts) < 2
                    or any(len(w) != len(opts) or any(x not in (0, 1) for x in w) for w in worlds)
                    or any(o["wins"] != sum(w[i] for w in worlds)
                           or len(o["features"]) != len(FEATURES) for i, o in enumerate(opts))):
                raise ValueError("Invalid paired outcomes")
            # New v17 continuations replace legacy samples of the same decision.
            unique[r["seed"], r["move"]] = r
    if fresh_limit is not None and len(fresh_keys) != fresh_limit:
        raise ValueError(f"Only {len(fresh_keys)} fresh positions available")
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
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--fresh-limit", type=int, help="Use exactly the first N unique new decisions")
    ap.add_argument('--output-dir', type=Path, default=MODEL.parent)
    ap.add_argument("--selfplay", type=Path, nargs="+", default=[],
                    help="Explicit self-play files to mix into the training partition")
    ap.add_argument("--counts", type=int, nargs="+", help="Read the first N games of each self-play file")
    args = ap.parse_args()
    if args.fresh_limit is not None and args.fresh_limit < 1:
        ap.error("Use a positive fresh limit")
    data = partitions([ROOT / "midgame-study/labels.jsonl", MODEL.with_name("labels.jsonl")],
                      fresh_limit=args.fresh_limit, selfplay=args.selfplay, counts=args.counts)
    model = train(data["train"])
    report = {k: len(rows) for k, rows in data.items()}
    generated = [r for r in data["train"] if r["source"] == "v18_selfplay"]
    report.update(selfplay_games=len(generated),
                  parents=sorted({r["parent_sha256"] for r in generated}),
                  train_seeds=len({r["seed"] for r in data["train"]}),
                  training_branches=sum(len(r["options"]) * r["samples"] for r in data["train"]),
                  train_sha256=sha256(json.dumps(data["train"], sort_keys=True).encode()).hexdigest())
    changes = gain = 0
    for row in data["validation"]:
        opts = row["options"]
        i = choose_index([o["features"] for o in opts], model)
        changes += int(i != 0)
        gain += (opts[i]["wins"] - opts[0]["wins"]) / row["samples"]
    report.update(validation_changes=changes, mean_label_delta=(
        gain / report["validation"] if report["validation"] else None))
    args.output_dir.mkdir(exist_ok=True, parents=True)
    (args.output_dir / 'model.json').write_text(json.dumps(model) + "\n")
    (args.output_dir / "fit.json").write_text(json.dumps(report, indent=2) + "\n")
    print(report)


if __name__ == "__main__":
    main()
