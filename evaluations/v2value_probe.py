"""One archived fork per board, independent paired full games on disagreements."""
import argparse
import json
from hashlib import sha256
from random import Random
from time import monotonic

import numpy as np
from catanatron.models.enums import ActionType as T
from catanatron.serialization import action_record_from_json
from catanatron.state_functions import get_actual_victory_points

from bots.practice import Normal
from bots.v20 import candidates, evaluate, select
from experiments.midgame_world import branch_wins
from .eval_midgame_corpus import Board, read_trace, start_game
from .goal_auction import Candidate as Auction
from .goal_v2value import Candidate
from .v18_corpus import ARCHIVE, split_for_seed
from .v22_value import CACHE
from .v2value import leaf


def positions(split):
    for p in sorted(CACHE.glob("*.json.gz"), key=lambda p: sha256(p.name.encode()).digest()):
        key = p.name[:-8]
        source, _, number = key.rpartition("-")
        if source not in ARCHIVE or split_for_seed(int(number)) != split:
            continue
        seed = int(number)
        board = Board(key, seed, source)
        doc = read_trace(board, CACHE)
        game = start_game(board, doc)
        for payload in doc["records"]:
            rec = action_record_from_json(payload)
            game.execute(rec.action, action_record=rec, validate_action=False)
            if rec.action.action_type != T.ROLL:
                continue
            hero = game.state.current_color()
            if not 4 + seed % 4 <= get_actual_victory_points(game.state, hero) <= 8:
                continue
            if not any(a.action_type == T.END_TURN for a in game.playable_actions):
                continue
            base = Normal(hero).decide(game, game.playable_actions)
            choices = [item for item in candidates(game, base)
                       if item[0] == base or item[0].action_type != T.OFFER_TRADE]
            if len(choices) > 1:
                yield seed, game, choices
                break


def probe(seed, game, choices, continuations, balanced=False):
    hero = game.state.current_color()
    bots = {"auction": Auction(hero), "deep": Candidate(hero), "shallow_value": Candidate(hero),
            "mixed_value": Candidate(hero), "deep_value": Candidate(hero)}
    bots["deep"].evaluator = evaluate
    bots["shallow_value"].rounds = 1
    bots["mixed_value"].evaluator = leaf
    if balanced:
        from .goal_fastsearch import quick_rollout
        from .goal_v2stratified import Candidate as Stratified

        bots = {"auction": bots["auction"], "deep_value": bots["deep_value"],
                "six": Candidate(hero), "stratified": Stratified(hero),
                "stratified_tactical": Stratified(hero)}
        bots["six"].worlds = 6
        bots["stratified"].rollout_policy = quick_rollout
    selected, elapsed, worlds = {}, {}, {}
    for name, bot in bots.items():
        start = monotonic()
        samples = bot.compare(game, choices, start)
        elapsed[name] = round(1000 * (monotonic() - start), 3)
        selected[name] = select(samples)
        worlds[name] = len(samples[0])
    unique = sorted(set(selected.values()))
    wins = dict.fromkeys(bots, 0)
    if len(unique) > 1:
        actions = [choices[j][0] for j in unique]
        rng = Random(seed ^ 0xF8932)
        for _ in range(continuations):
            results = dict(zip(unique, branch_wins(game, actions, rng.getrandbits(64)), strict=True))
            for name, idx in selected.items():
                wins[name] += results[idx] - results[selected["auction"]]
    return dict(seed=seed, actions=[move.action_type.name for move, _ in choices],
                selected=selected, ms=elapsed, worlds=worlds, delta=wins,
                continuations=continuations if len(unique) > 1 else 0)


def summary(rows, count):
    if count:
        worlds = sum(r["continuations"] for r in rows)
        branches = sum(r["continuations"] * len(set(r["selected"].values())) for r in rows)
        print("independent worlds", worlds, "full game continuations", branches)
    for name in rows[0]["selected"]:
        differs = [r for r in rows if r["selected"][name] != r["selected"]["auction"]]
        times = [r["ms"][name] for r in rows]
        print(name, "n", len(rows), "different", len(differs), "min_worlds",
              min(r["worlds"][name] for r in rows), "ms median/p95/max",
              np.quantile(times, [.5, .95, 1]).round(2))
        if count:
            changes = np.asarray([r["delta"][name] / count for r in rows])
            bootstrap = np.random.default_rng(7811).choice(changes, (5000, len(rows))).mean(axis=1)
            print("delta pp [95%]", round(float(changes.mean() * 100), 3),
                  np.quantile(bootstrap * 100, [.025, .975]).round(3))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split", choices=["validation", "test"], default="validation")
    parser.add_argument("--continuations", type=int, default=0)
    parser.add_argument("--limit", type=int, default=250)
    parser.add_argument("--balanced", action="store_true", help="Isolate sample count, strata and tactics")
    args = parser.parse_args()
    if args.limit < 1 or args.continuations < 0:
        parser.error("Provide a positive limit and a nonnegative continuation count")
    records = []
    for item in positions(args.split):
        result = probe(*item, args.continuations, args.balanced)
        records.append(result)
        print(json.dumps(result), flush=True)
        if len(records) >= args.limit:
            break
    summary(records, args.continuations)
