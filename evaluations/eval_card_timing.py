"""Replay a card now against the move v_17 prefers if it delays that card."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache, partial
import json
from pathlib import Path
from random import Random
import sys
from tempfile import TemporaryDirectory

import numpy as np
from catanatron import Color, Game
from catanatron.game import TURNS_LIMIT
from catanatron.models.enums import ActionType as T
from catanatron.serialization import action_to_json

from .eval_midgame_corpus import stable_seed
from experiments.midgame_world import branch_wins
from versions import export_policy

CARDS = {T.PLAY_KNIGHT_CARD, T.PLAY_MONOPOLY, T.PLAY_YEAR_OF_PLENTY, T.PLAY_ROAD_BUILDING}


def collect(seed, worlds, mode="plays"):
    from timing_base.player import BotPlayer
    from timing_policy.card_timing import before_roll
    game = Game([BotPlayer(c) for c in Color], seed=seed)
    picks, counts = {}, {}
    rng = Random(stable_seed("card-choices", seed))
    while not game.winning_color() and game.state.num_turns < TURNS_LIMIT:
        seat = game.state.current_player()
        actions = game.playable_actions
        move = seat.decide(game, actions)
        if mode == "held" and move.action_type == T.END_TURN:
            for kind in sorted({a.action_type for a in actions} & CARDS, key=lambda t: t.name):
                group = (kind.name, "held-at-end", False)
                counts[group] = counts.get(group, 0) + 1
                if rng.randrange(counts[group]) == 0:
                    play = seat.decide(game, [a for a in actions if a.action_type == kind])
                    picks[group] = (game.copy(), play, move)
        elif mode == "competing" and move.action_type in CARDS:
            for kind in sorted(({a.action_type for a in actions} & CARDS) - {move.action_type}, key=lambda t: t.name):
                group = (move.action_type.name, kind.name, False)
                counts[group] = counts.get(group, 0) + 1
                if rng.randrange(counts[group]) == 0:
                    rival = seat.decide(game, [a for a in actions if a.action_type == kind])
                    picks[group] = (game.copy(), move, rival)
        elif mode == "plays" and move.action_type in CARDS:
            roll = next((a for a in actions if a.action_type == T.ROLL), None)
            delayed = before_roll(game, move, actions)
            group = (move.action_type.name, "pre-roll" if roll else "post-roll", delayed != move)
            counts[group] = counts.get(group, 0) + 1
            if rng.randrange(counts[group]) == 0:
                other = roll or seat.decide(game, [a for a in actions if a.action_type != move.action_type])
                picks[group] = (game.copy(), move, other)
        game.execute(move)
    if not game.winning_color():
        raise RuntimeError(f"Unfinished board {seed}")
    rows = []
    for group, (pos, move, other) in picks.items():
        wins = [0, 0]
        for i in range(worlds):
            result = branch_wins(pos, (move, other), stable_seed("card-future", seed, len(pos.state.action_records), i),
                                 policy_cls=BotPlayer)
            wins = [a+b for a,b in zip(wins, result)]
        rows.append(dict(group=group, seed=seed, move=len(pos.state.action_records)+1,
                         choices=[action_to_json(a) for a in (move,other)], wins=wins, worlds=worlds))
    return rows


@lru_cache(maxsize=1)
def featured_choices():
    from timing_base.player import BotPlayer
    from catanatron.state_functions import get_actual_victory_points, get_player_freqdeck
    game = Game([BotPlayer(c) for c in Color], seed=874027)
    for _ in range(263):
        game.play_tick()
    actor = game.state.current_player()
    first = actor.decide(game, game.playable_actions)
    other = actor.decide(game, [a for a in game.playable_actions if a.action_type == T.PLAY_MONOPOLY])
    bank = next(a for a in game.playable_actions if a.action_type == T.MARITIME_TRADE
                and a.value == ("WOOD", "WOOD", "WOOD", "WOOD", "BRICK"))
    return game, (first, other, bank), get_actual_victory_points(game.state, actor.color), list(get_player_freqdeck(game.state, actor.color))


def recheck(offset):
    from timing_base.player import BotPlayer
    game, choices, points, hand = featured_choices()
    wins = branch_wins(game, choices, stable_seed("card-recheck", offset), policy_cls=BotPlayer)
    return points, hand, [action_to_json(a) for a in choices], wins


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--example", action="store_true", help="independent replay of board 874027, move 264")
    p.add_argument("--mode", choices=("plays", "held", "competing"), default="plays")
    p.add_argument("--start", type=int, default=872000)
    p.add_argument("--boards", type=int, default=48)
    p.add_argument("--worlds", type=int, default=6)
    p.add_argument("--workers", type=int, default=5)
    p.add_argument("--output", type=Path)
    args = p.parse_args()
    if min(args.boards, args.worlds, args.workers) < 1:
        p.error("counts must be positive")
    with TemporaryDirectory() as folder:
        export_policy(folder, "v_17", "timing_base")
        export_policy(folder, "8a582fe", "timing_policy")
        sys.path.insert(0, folder)
        try:
            with ProcessPoolExecutor(args.workers) as pool:
                if args.example:
                    outcomes = list(pool.map(recheck, range(args.worlds)))
                    print("Points, hand, choices:", *outcomes[0][:3])
                    print("Wins:", np.sum([row[3] for row in outcomes], axis=0), "each out of", args.worlds)
                    return
                rows = [row for batch in pool.map(partial(collect, worlds=args.worlds, mode=args.mode),
                        range(args.start,args.start+args.boards)) for row in batch]
        finally:
            sys.path.remove(folder)
    if args.output:
        args.output.write_text("".join(json.dumps(r)+"\n" for r in rows))
    for group in sorted({r["group"] for r in rows}):
        w = np.array([r["wins"] for r in rows if r["group"] == group])
        delta = (w[:,0] - w[:,1]) / args.worlds
        interval = (np.quantile(np.random.default_rng(728).choice(delta, (5000, len(w))).mean(axis=1), [.025, .975])
                    if len(w) >= 8 else "too few boards for an interval")
        print(*group, len(w), w.sum(axis=0), "first minus second", delta.mean(), interval)


if __name__ == "__main__":
    main()
