"""Audit Expert with independent full-game futures and fit a fast student."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json
from math import tanh

from catanatron.serialization import action_to_json
from bots.v20 import Fast, Expert, candidates, search, select
from bots.player import BotPlayer as Champion
from bots.midgame_policy import options
from experiments.midgame_world import branch_wins
from .eval_midgame_corpus import Board, stable_seed
from .eval_midgame_examples import at_move
from .v18_corpus import ARCHIVE, split_for_seed
from .v18_fit import partitions, train
from .v18_rollouts import OLD, OUT


def training_rows(rows, excluded):
    used = set(excluded)
    for row in rows:
        seed = row["seed"]
        if seed in used or row["source"] not in ARCHIVE or split_for_seed(seed) != "train":
            continue
        if 4 <= row["points"] <= 7:
            yield row


def position(row):
    game = at_move(Board(row["board"], row["seed"], row["source"]), OLD / "cache", row["move"])
    color = game.state.current_color()
    if color.name != row["seat"]:
        raise ValueError("Replay seat mismatch")
    base = Fast(color).decide(game, game.playable_actions)
    choices = candidates(game, base)
    if not choices:
        return None
    # Only train on actions the student's generator can actually choose.
    ref = Champion(color).decide(game, game.playable_actions)
    features = dict(options(game, ref))
    if any(a not in features for a, _ in choices):
        return None
    return game, choices, features


def audit(task):
    row, worlds = task
    game, choices, features = position(row)
    samples = search(game, choices, Expert.worlds, Expert.rounds, float("inf"))
    chosen = select(samples)
    actions = [a for a, _ in choices]
    paired = [branch_wins(game, actions, stable_seed("teacher-check", row["seed"], row["move"], i),
                          policy_cls=Fast) for i in range(worlds)]
    return dict(seed=row["seed"], board=row["board"], source=row["source"], move=row["move"],
                samples=worlds, teacher=chosen, search_samples=samples, paired=paired,
                options=[dict(action=action_to_json(a), kind=a.action_type.name, features=features[a],
                              wins=sum(w[j] for w in paired)) for j, a in enumerate(actions)])


def distill(row):
    """Shrink noisy rollout targets toward Expert with one soft observation.

    Each paired search delta is in point units. Bound the teacher contribution
    and discount arms eliminated early. Preserve the original audit records.
    """
    options = []
    for option, deltas in zip(row["options"], row["search_samples"], strict=True):
        prior = .5 + .5 * sum(tanh(d) for d in deltas) / Expert.worlds
        options.append(dict(option, wins=option["wins"] + prior))
    return dict(row, samples=row["samples"] + 1, options=options)


def fit_students(data, labels, directory):
    for name, extra in (("outcomes", labels), ("model", list(map(distill, labels)))):
        (directory / f"{name}.json").write_text(json.dumps(train(data + extra))+"\n")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--limit", type=int, default=32)
    ap.add_argument("--worlds", type=int, default=4)
    ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args()
    if min(vars(args).values()) < 1:
        ap.error("Use positive counts")
    data = partitions([OLD / "labels.jsonl", OUT / "labels.jsonl"], fresh_limit=512)["train"]
    excluded = {r["seed"] for r in data}
    rows = map(json.loads, (OUT / "positions.jsonl").read_text().splitlines())
    selected = []
    for row in training_rows(rows, excluded):
        if row["seed"] not in excluded and position(row):
            selected.append(row)
            excluded.add(row["seed"])
            if len(selected) == args.limit:
                break
    if len(selected) != args.limit:
        raise ValueError(f"Found only {len(selected)} eligible positions")
    directory = OUT.parent / "v20" / f"teacher-{args.limit}-{args.worlds}"
    directory.mkdir(exist_ok=True, parents=True)
    with ProcessPoolExecutor(args.workers) as pool:
        labels = list(pool.map(audit, [(row, args.worlds) for row in selected]))
    (directory / "labels.jsonl").write_text("".join(json.dumps(r)+"\n" for r in labels))
    fit_students(data, labels, directory)
    report = dict(positions=len(labels), changed=sum(bool(r["teacher"]) for r in labels),
                  branches=sum(len(r["options"])*args.worlds for r in labels),
                  gained=sum(w[r["teacher"]] > w[0] for r in labels for w in r["paired"]),
                  lost=sum(w[r["teacher"]] < w[0] for r in labels for w in r["paired"]))
    (directory / "report.json").write_text(json.dumps(report, indent=2)+"\n")
    print(report)


if __name__ == "__main__":
    main()
