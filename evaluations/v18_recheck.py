"""Audit the first changed decisions on validation seeds with independent futures."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import csv
from functools import partial
from hashlib import sha256
from importlib import import_module
import json

from catanatron.serialization import action_to_json
from bots.v18 import BotPlayer, MODEL
from experiments.midgame_world import branch_wins
from .eval_midgame_corpus import Board, stable_seed
from .eval_midgame_examples import at_move
from .v18_corpus import ARCHIVE, parse, split_for_seed
from .v18_league import POLICIES, TRADE_MODEL
from .v18_rollouts import OLD, OUT


def validation_rows(rows):
    for row in rows:
        if row["source"] in ARCHIVE and split_for_seed(row["seed"]) == "validation":
            yield row


def positions(variant):
    if variant == "v18":
        yield from map(json.loads, (OUT / "positions.jsonl").read_text().splitlines())
        return
    with (OLD / "decisions.csv").open(newline="") as stream:
        seen = set()
        for raw in csv.DictReader(stream):
            if raw["source"] not in ARCHIVE or split_for_seed(raw["seed"]) != "validation":
                continue
            if variant == "opening":
                if raw["board"] in seen:
                    continue
                seen.add(raw["board"])
                for move in (9, 11, 13, 15):
                    yield dict(board=raw["board"], source=raw["source"], seed=int(raw["seed"]),
                               move=move, seat=None)
                continue
            if variant == "sites":
                if raw["points"] != "8" or not any(k in raw["available_representatives"]
                                                    for k in ("BUILD_CITY", "BUILD_SETTLEMENT")):
                    continue
            elif variant == "endgame":
                if raw["points"] != "8" or "BUILD_CITY" not in raw["available_representatives"]:
                    continue
            elif int(raw["points"]) >= 8 or "BUY_DEVELOPMENT_CARD" not in raw["available_representatives"]:
                continue
            yield parse(raw)


def decision(row, variant="v18"):
    game = at_move(Board(row["board"], row["seed"], row["source"]), OLD / "cache", row["move"])
    actor = game.state.current_player()
    if row["seat"] is not None and actor.color.name != row["seat"]:
        raise ValueError("Replay seat mismatch")
    module, attr = POLICIES[variant]
    incumbent = actor if variant == "v18" else BotPlayer(actor.color)
    base = incumbent.decide(game, game.playable_actions)
    candidate = getattr(import_module(module), attr)(actor.color).decide(game, game.playable_actions)
    if base != candidate:
        return game, (base, candidate)
    return None


def replay(task):
    row, worlds, variant = task
    position, actions = decision(row, variant)
    outcomes = [branch_wins(position, actions, stable_seed("v18-recheck", row["seed"], row["move"], i))
                for i in range(worlds)]
    return dict(seed=row["seed"], move=row["move"], actions=[action_to_json(a) for a in actions],
                paired=outcomes, gained=outcomes.count([0, 1]), lost=outcomes.count([1, 0]))


def select(rows, limit, decide=decision):
    # Stop on count, never on the direction of simulated results. One case per seed.
    selected, used = [], set()
    for row in validation_rows(rows):
        if row["seed"] not in used and decide(row) is not None:
            selected.append(row)
            used.add(row["seed"])
            if len(selected) == limit:
                break
    return selected


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--limit", type=int, default=16)
    ap.add_argument("--worlds", type=int, default=16)
    ap.add_argument("--workers", type=int, default=4)
    # The archive indexes own-turn decisions only, never responses to offers.
    ap.add_argument("--variant", choices=("v18", "sites", "opening", "planning", "offers", "endgame"),
                    default="v18", help="sites audits v19 placements at eight points")
    args = ap.parse_args()
    if min(args.limit, args.workers, args.worlds) < 1:
        ap.error("Use positive counts")
    digest = sha256(MODEL.read_bytes()).hexdigest()
    trade = sha256(TRADE_MODEL.read_bytes()).hexdigest() if args.variant == "offers" else None
    rows = select(positions(args.variant), args.limit, partial(decision, variant=args.variant))
    with ProcessPoolExecutor(args.workers) as pool:
        results = list(pool.map(replay, ((r, args.worlds, args.variant) for r in rows)))
    if sha256(MODEL.read_bytes()).hexdigest() != digest:
        raise RuntimeError("Model changed during evaluation")
    if trade and sha256(TRADE_MODEL.read_bytes()).hexdigest() != trade:
        raise RuntimeError("Trade model changed during evaluation")
    summary = dict(variant=args.variant, trade_sha256=trade, model_sha256=digest, changed_seeds=len(rows), worlds_per_seed=args.worlds,
                   gained=sum(r["gained"] for r in results), lost=sum(r["lost"] for r in results))
    path = OUT / f"recheck-{args.variant}-{digest[:12]}-{args.limit}-{args.worlds}.json"
    path.write_text(json.dumps(dict(summary, decisions=results), indent=2) + "\n")
    print(summary)


if __name__ == "__main__":
    main()
