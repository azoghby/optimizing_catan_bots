"""Train and evaluate a seat-symmetric conditional winner model on archived self-play."""

import argparse
import gzip
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from catanatron.models.enums import ActionType as T
from catanatron.serialization import action_record_from_json

from bots.v20_public import WEIGHTS
from bots.v22_value import design

from .eval_midgame_corpus import Board, read_trace, start_game
from .v18_corpus import ARCHIVE, split_for_seed
from .v20_value_fit import fit, predict

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / ".local/midgame-study/cache"
DATA = ROOT / ".local/v22-value.gz"
MODEL = ROOT / "bots/models/v22_value.json"


def snapshot(game, seed, record, states):
    s = game.state
    if record.action.action_type == T.END_TURN and s.num_turns % 4 == seed % 4:
        # Rotate observer each round independently of the winner or current turn.
        observer = s.colors[(s.num_turns // 4 + seed // 4) % 4]
        rows = design(s, observer)
        if 4 <= max(x[0] for x in rows) < 10:
            states.append(rows)


def fresh_game(seed, specialist=False):
    from catanatron import Color, Game
    from catanatron.game import TURNS_LIMIT

    from browser.engine import Normal

    game = Game([Normal(c) for c in Color], seed=seed)
    decide = None
    if specialist:
        from bots.v22_responses import STYLES, respond

        styles = {c: STYLES[(i + seed) % len(STYLES)] for i, c in enumerate(Color)}

        def decide(player, position, actions):
            return respond(styles[player.color], player, position, actions)

    states = []
    while game.state.num_turns < TURNS_LIMIT:
        record = game.play_tick(decide_fn=decide)
        winner = game.winning_color()
        if winner:
            return seed, game.state.colors.index(winner), states
        snapshot(game, seed, record, states)
    raise RuntimeError(f"Unfinished validation game {seed}")


def extract(key):
    source, _, number = key.rpartition("-")
    seed = int(number)
    board = Board(key, seed, source)
    doc = read_trace(board, CACHE)
    game = start_game(board, doc)
    states = []
    for payload in doc["records"]:
        record = action_record_from_json(payload)
        game.execute(record.action, action_record=record, validate_action=False)
        snapshot(game, seed, record, states)
    winner = game.winning_color()
    if not winner or not states:
        return None
    return (seed, game.state.colors.index(winner), states)


def build():
    keys = sorted(
        p.name[:-8]
        for p in CACHE.glob("*.json.gz")
        if p.name[:-8].rpartition("-")[0] in ARCHIVE
    )
    if not keys:
        raise ValueError(f"No archived simulator traces in {CACHE}")
    with ProcessPoolExecutor(3) as pool, gzip.open(DATA, "wt") as out:
        for i, result in enumerate(pool.map(extract, keys, chunksize=8)):
            if result:
                out.write(json.dumps(result) + "\n")
            if i % 500 == 0:
                print("replayed", i, flush=True)


def arrays(data, split):
    games = [
        (winner, rows)
        for seed, winner, rows in data
        if split is None or split_for_seed(seed) == split
    ]
    lengths = np.array([len(rows) for _, rows in games])
    x = np.concatenate([np.asarray(rows) for _, rows in games])
    labels = np.repeat([winner for winner, _ in games], lengths)
    return x, np.eye(4)[labels], np.repeat(1 / lengths, lengths), lengths


def report(data, split, w):
    x, y, weight, lengths = arrays(data, split)
    old = predict(x[:, :, : len(WEIGHTS)] @ WEIGHTS)
    new = predict(x @ w)
    output = {"games": len(lengths), "positions": len(x)}
    losses = []
    for name, prob in (("v20_public", old), ("v22", new)):
        loss = -np.log((prob * y).sum(axis=1))
        output[name] = {
            "log_loss": np.average(loss, weights=weight),
            "top_one": np.average(
                prob.argmax(axis=1) == y.argmax(axis=1), weights=weight
            ),
            "brier": np.average(((prob - y) ** 2).sum(axis=1), weights=weight),
        }
        losses.append(loss)
    gains = (
        np.add.reduceat(losses[0] - losses[1], np.cumsum([0, *lengths[:-1]])) / lengths
    )
    draws = np.random.default_rng(2201).choice(gains, (5000, len(gains)))
    output["log_loss_gain_interval"] = np.quantile(
        draws.mean(axis=1), [0.025, 0.975]
    ).tolist()
    return output


def specialist_game(seed):
    return fresh_game(seed, specialist=True)


def train(specialists=0, output=MODEL):
    with gzip.open(DATA, "rt") as f:
        data = [json.loads(line) for line in f]
    if specialists:
        with ProcessPoolExecutor(3) as pool:
            extra = list(
                pool.map(specialist_game, range(72900000, 72900000 + specialists))
            )
        data.extend(extra)
    if len({seed for seed, _, _ in data}) != len(data):
        raise ValueError("Repeated simulator seed")
    x, y, weight, _ = arrays(data, "train")
    weights = fit(x, y, weight, ridge=2.0).round(7)
    if not np.isfinite(weights).all():
        raise ValueError("Non-finite weights")
    for fold in ["train", "validation", "test"]:
        print(fold, json.dumps(report(data, fold, weights)), flush=True)
    if specialists:
        for split in ("validation", "test"):
            if any(split_for_seed(seed) == split for seed, _, _ in extra):
                print(
                    "specialists",
                    split,
                    json.dumps(report(extra, split, weights)),
                    flush=True,
                )
    output.parent.mkdir(exist_ok=True, parents=True)
    output.write_text(
        json.dumps({"version": 1, "weights": weights.tolist()}, indent=2) + "\n"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--reuse", action="store_true", help="Reuse previously extracted snapshots"
    )
    parser.add_argument(
        "--fresh",
        type=int,
        default=0,
        help="Evaluate existing weights on this many new Normal games without retraining",
    )
    parser.add_argument(
        "--specialists",
        type=int,
        default=0,
        help="Append N new specialist games before seed splitting",
    )
    parser.add_argument(
        "--output", type=Path, default=MODEL, help="Training weights destination"
    )
    args = parser.parse_args()
    if args.specialists < 0 or (
        args.specialists and (args.output.resolve() == MODEL.resolve() or args.fresh)
    ):
        parser.error(
            "Specialist training requires a positive count and separate --output, without --fresh"
        )
    if args.fresh:
        if args.fresh < 1 or args.reuse:
            parser.error("Provide a positive number of fresh boards without --reuse")
        from bots.v22_value import weights

        with ProcessPoolExecutor(3) as pool:
            cases = list(pool.map(fresh_game, range(72800000, 72800000 + args.fresh)))
        print(json.dumps(report(cases, None, weights())))
    else:
        if not args.reuse:
            build()
        train(args.specialists, args.output)
