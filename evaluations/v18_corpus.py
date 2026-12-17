"""Audit the midgame index and sample decisions for paired replay.

Only archived simulator rows are exported by default. The recorded outcome is
for retrospective analysis only. It is neither a feature nor an action label.
These splits isolate source seeds within this experiment. Use fresh boards for
a release comparison because older policies have already studied the archive.
"""
import argparse
from collections import Counter, defaultdict
import csv
from hashlib import sha256
import json
from pathlib import Path

ARCHIVE = {"v_7", "v_15", "mixed"}
SPLITS = ("train", "validation", "test")
ROOT = Path(__file__).resolve().parents[1] / ".local"


def split_for_seed(seed):
    # Keep the old midgame validation fifth outside training. Subdivide it
    # into two folds using the next digit of the same stable hash.
    bucket = int.from_bytes(sha256(str(int(seed)).encode()).digest()[:4], "big") % 10
    return {0: "validation", 5: "test"}.get(bucket, "train")


def parse(row):
    row = dict(row)
    for key in ("seed", "move", "points"):
        row[key] = int(row[key])
    row["split"] = split_for_seed(row["seed"])
    row["bookmarked"] = {"True": True, "False": False}[row["bookmarked"]]
    row["observed_actor_win"] = {"1": 1, "0": 0, "": None}[row["observed_actor_win"]]
    for key in ("recorded_action", "baseline_action", "available_representatives"):
        row[key] = json.loads(row[key])
    options = row["available_representatives"]
    if (not row["board"] or row["move"] < 1 or len(options) < 2
            or row["baseline_action"] not in options
            or any(len(a) != 3 or a[0] != row["seat"] for a in options + [row["recorded_action"]])):
        raise ValueError(f"Invalid action set for {row['board']} move {row['move']}")
    return row


def balanced(groups):
    # Rotate through nonempty strata. Rare strata can run out before others.
    queues = [sorted(group, reverse=True) for _, group in sorted(groups.items())]
    while queues:
        for queue in queues:
            yield queue.pop()[1]
        queues = [queue for queue in queues if queue]


def sample(index, size, include_local=False):
    """Select positions independently of CSV order, recorded wins and bookmarks."""
    if size < 1:
        raise ValueError("size must be positive")
    groups = {split: defaultdict(list) for split in SPLITS}
    boards, positions = {}, set()
    seeds = defaultdict(set)
    sources, available, actions = Counter(), Counter(), Counter()
    agreements = missing = excluded = 0
    with index.open(newline="") as stream:
        for raw in csv.DictReader(stream):
            row = parse(raw)
            board, seed, split = row["board"], row["seed"], row["split"]
            key = board, row["move"]
            if boards.setdefault(board, seed) != seed:
                raise ValueError(f"Conflicting seeds for {board}")
            if key in positions:
                raise ValueError(f"Duplicate decision {key}")
            positions.add(key)
            sources[row["source"]] += 1
            agreements += row["recorded_action"] == row["baseline_action"]
            missing += row["observed_actor_win"] is None
            if row["source"] not in ARCHIVE and not include_local:
                excluded += 1
                continue
            seeds[split].add(seed)
            available[split] += 1
            action = row["baseline_action"][1]
            actions[action] += 1
            # Oversample rare choices only during training. Validation and
            # test retain the natural mix of decisions within each partition.
            band = (row["points"] - 3) // 2
            stratum = (action, band) if split == "train" else ()
            rank = sha256(f"v18|{board}|{row['move']}".encode()).digest()
            groups[split][stratum].append((rank, key))

    if not available:
        raise ValueError("No eligible positions, check the index and source names")
    streams = {s: balanced(groups[s]) for s in SPLITS}
    schedule = ("train",) * 4 + ("validation",) + ("train",) * 4 + ("test",)
    selection = []
    while len(selection) < min(size, sum(available.values())):
        for split in schedule:
            key = next(streams[split], None)
            if key is not None:
                selection.append(key)
                if len(selection) == size:
                    break

    # Read only sampled records into memory with their nested action arrays.
    selected = dict.fromkeys(selection)
    with index.open(newline="") as stream:
        for raw in csv.DictReader(stream):
            key = raw["board"], int(raw["move"])
            if key in selected:
                selected[key] = parse(raw)
    rows = list(selected.values())
    audit = dict(indexed=len(positions), boards=len(boards), sources=sources,
                 missing_outcomes=missing, recorded_matches_v16=agreements,
                 excluded=excluded, eligible_actions=actions, sampled=len(rows),
                 splits={s: dict(seeds=len(seeds[s]), eligible=available[s],
                                 sampled_seeds=len({r["seed"] for r in rows if r["split"] == s}),
                                 sampled_actions=Counter(r["baseline_action"][1] for r in rows
                                                         if r["split"] == s))
                         for s in SPLITS})
    return rows, audit


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--index", type=Path, default=ROOT / "midgame-study/decisions.csv")
    p.add_argument("--size", type=int, default=10_000)
    p.add_argument("--output", type=Path, default=ROOT / "v18/positions.jsonl")
    p.add_argument("--audit", type=Path, default=ROOT / "v18/audit.json")
    p.add_argument("--include-local", action="store_true", help="Include local saves and test fixtures")
    args = p.parse_args()
    if len({path.resolve() for path in (args.index, args.output, args.audit)}) != 3:
        p.error("index, output and audit must be distinct paths")
    rows, audit = sample(args.index, args.size, args.include_local)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.audit.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w") as stream:
        for row in rows:
            stream.write(json.dumps(row, separators=(",", ":")) + "\n")
    report = json.dumps(audit, sort_keys=True, indent=2)
    args.audit.write_text(report + "\n")
    print(report)


if __name__ == "__main__":
    main()
