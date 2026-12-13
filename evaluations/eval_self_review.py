"""Play complete games, sample midgame choices and recheck alternatives on independent futures."""

import argparse
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from importlib import import_module
import json
from math import comb
import os
from pathlib import Path
from random import Random
import sys
from tempfile import TemporaryDirectory

from catanatron import Color, Game
from catanatron.models.enums import ActionType as T, RESOURCES
from catanatron.models.player import Player
from catanatron.serialization import action_to_json
from catanatron.state_functions import (
    get_actual_victory_points,
    get_player_freqdeck,
    get_played_dev_cards,
    get_visible_victory_points,
)
from .eval_midgame_corpus import stable_seed
from experiments.midgame_world import branch_wins
from bots.midgame_policy import options
from versions import export_policy


@dataclass
class Position:
    key: int
    move: int
    game: Game
    actions: tuple


def sample_positions(steps, limit, seed, *, policy_options=options):
    """Uniform reservoir over eligible recorded decisions. The iterator may reuse one game."""
    rng = Random(stable_seed("sample-positions", seed))
    positions = []
    eligible = 0
    for move, game, recorded in steps:
        if recorded.action_type == T.BUY_DEVELOPMENT_CARD:
            recorded = recorded._replace(value=None)
        choices = policy_options(game, recorded)
        if not choices:
            continue
        eligible += 1
        slot = eligible - 1 if eligible <= limit else rng.randrange(eligible)
        if slot >= limit:
            continue
        snapshot = game.copy()
        # A saved game can contain UI/frozen policy classes. Branches instantiate their own seats.
        snapshot.state.players = [Player(c) for c in snapshot.state.colors]
        pos = Position(seed, move, snapshot, tuple(a for a, _ in choices))
        if len(positions) < limit:
            positions.append(pos)
        else:
            positions[slot] = pos
    return eligible, sorted(positions, key=lambda p: p.move)


def generate(seed, count):
    from review_policy.player import BotPlayer

    played = Game([BotPlayer(c) for c in Color], seed=seed)
    winner = played.play()
    if winner is None:
        raise RuntimeError(f"No winner on board {seed}")
    replay = Game([Player(c) for c in Color], seed=seed)

    def steps():
        for move, record in enumerate(played.state.action_records, 1):
            yield move, replay, record.action
            replay.execute(record.action, validate_action=False, action_record=record)

    eligible, positions = sample_positions(steps(), count, seed)
    if replay.winning_color() != winner:
        raise ValueError(f"Replay diverged from recorded winner on board {seed}")
    return dict(
        seed=seed, winner=winner.name, moves=len(played.state.action_records), eligible=eligible
    ), positions


def world(task):
    pos, indices, stage, sample = task
    policy = import_module("review_policy.player").BotPlayer
    seed = stable_seed("self-review", stage, pos.key, pos.move, sample)
    return branch_wins(pos.game, [pos.actions[i] for i in indices], seed, policy_cls=policy)


def paired_summary(outcomes, i):
    played = sum(row[0] for row in outcomes)
    other = sum(row[i] for row in outcomes)
    gained = sum(row[i] and not row[0] for row in outcomes)
    lost = sum(row[0] and not row[i] for row in outcomes)
    return dict(
        worlds=len(outcomes),
        recorded_wins=played,
        alternative_wins=other,
        gained=gained,
        lost=lost,
        delta=(other - played) / len(outcomes),
    )


def holm_probabilities(raw):
    adjusted = [1.0] * len(raw)
    maximum = 0.0
    for rank, i in enumerate(sorted(range(len(raw)), key=raw.__getitem__)):
        maximum = max(maximum, raw[i] * (len(raw) - rank))
        adjusted[i] = min(1.0, maximum)
    return adjusted


def paired_p(gained, lost):
    """One-sided exact sign test for a preselected alternative, conditional on discordant worlds."""
    n = gained + lost
    return sum(comb(n, k) for k in range(gained, n + 1)) / 2**n


def action_label(action):
    kind, value = action.action_type, action.value
    if kind in (T.BUILD_CITY, T.BUILD_SETTLEMENT):
        return ("Upgrade to city" if kind == T.BUILD_CITY else "Settle") + f" at {value}"
    if kind == T.BUILD_ROAD:
        return f"Build road {value[0]}–{value[1]}"
    if kind == T.OFFER_TRADE:
        return "Offer " + cards_label(value[:5]) + " for " + cards_label(value[5:10])
    if kind == T.MARITIME_TRADE:
        give = [r for r in value[:-1] if r]
        return f"Exchange {len(give)} {give[0].lower()} for one {value[-1].lower()}"
    return kind.name.replace("_", " ").capitalize()


def cards_label(hand):
    return ", ".join(f"{n} {r.lower()}" for n, r in zip(hand, RESOURCES) if n) or "no cards"


def consequence(game, action):
    """Describe the immediate, observable trade-off without attributing motives."""
    kind, value = action.action_type, action.value
    state = game.state
    if kind in (T.BUILD_CITY, T.BUILD_SETTLEMENT):
        tiles = state.board.map.adjacent_tiles[value]
        blocked = state.board.map.land_tiles[state.board.robber_coordinate]
        production = ", ".join(
            f"{t.number} {t.resource.lower()}" + (" (blocked)" if t is blocked else "")
            for t in tiles
            if t.resource
        )
        return (
            ("Adds a point and a unit of production on " + production + ".")
            if production
            else "Adds a point on a site with no producing hex."
        )
    if kind == T.BUILD_ROAD:
        before = set(state.board.buildable_node_ids(action.color))
        trial = state.board.copy()
        trial.build_road(action.color, value)
        gained = sorted(set(trial.buildable_node_ids(action.color)) - before)
        if trial.road_color == action.color and state.board.road_color != action.color:
            return f"Takes Longest Road with a route of length {trial.road_lengths[action.color]}."
        if gained:
            return "Opens a settlement site at " + ", ".join(map(str, gained)) + "."
        length = trial.road_lengths[action.color]
        prior_length = state.board.road_lengths.get(action.color, 0)
        if length > prior_length:
            return f"Extends the longest connected route from {prior_length} to {length} edges."
        return "Spends a wood and a brick without opening a settlement site immediately."
    if kind == T.BUY_DEVELOPMENT_CARD:
        army = get_played_dev_cards(state, action.color, "KNIGHT")
        leader = max(get_played_dev_cards(state, c, "KNIGHT") for c in state.colors if c != action.color)
        return (
            f"Spends sheep, wheat and ore for an unknown card. "
            f"Played Knight counts are {army} for this seat and {leader} for the highest rival."
        )
    if kind in (T.OFFER_TRADE, T.MARITIME_TRADE):
        hand = list(get_player_freqdeck(state, action.color))
        if kind == T.OFFER_TRADE:
            hand = [n - pay + receive for n, pay, receive in zip(hand, value[:5], value[5:10])]
            return "If confirmed on original terms, the seat holds " + cards_label(hand) + "."
        for r in value[:-1]:
            if r:
                hand[RESOURCES.index(r)] -= 1
        hand[RESOURCES.index(value[-1])] += 1
        return "The exchange leaves " + cards_label(hand) + "."
    return "Preserves the hand until the next roll or opponent action."


def run_review(positions, *, revision="v_17", screen_worlds=6, verify_worlds=32, finalists=3, workers=4):
    if min(screen_worlds, verify_worlds, finalists, workers) < 1:
        raise ValueError("Sample counts, finalists and workers must all be positive")
    screened = []
    choices = []
    verified = []
    with TemporaryDirectory() as d:
        export_policy(d, revision, "review_policy")
        sys.path.insert(0, d)
        try:
            with ProcessPoolExecutor(workers) as pool:
                for pos in positions:
                    indices = tuple(range(len(pos.actions)))
                    draws = list(
                        pool.map(world, ((pos, indices, "screen", i) for i in range(screen_worlds)))
                    )
                    scores = [paired_summary(draws, i) for i in indices[1:]]
                    champion = max(indices[1:], key=lambda i: scores[i - 1]["delta"])
                    seat = pos.game.state.current_color()
                    entry = dict(
                        board=pos.game.seed,
                        sample_key=pos.key,
                        move=pos.move,
                        actor=seat.name,
                        hand_counts=list(get_player_freqdeck(pos.game.state, seat)),
                        hand=cards_label(get_player_freqdeck(pos.game.state, seat)),
                        points=get_actual_victory_points(pos.game.state, seat),
                        public_points={
                            c.name: get_visible_victory_points(pos.game.state, c)
                            for c in pos.game.state.colors
                        },
                        played_knights={
                            c.name: get_played_dev_cards(pos.game.state, c, "KNIGHT")
                            for c in pos.game.state.colors
                        },
                        actions=[action_to_json(a) for a in pos.actions],
                        descriptions=[action_label(a) for a in pos.actions],
                        consequences=[consequence(pos.game, a) for a in pos.actions],
                        results=scores,
                    )
                    screened.append(entry)
                    if scores[champion - 1]["delta"] > 0:
                        choices.append((scores[champion - 1]["delta"], len(screened) - 1, pos, champion))
                for _, index, pos, champion in sorted(choices, key=lambda t: (-t[0], t[1]))[:finalists]:
                    tasks = ((pos, (0, champion), "verify", i) for i in range(verify_worlds))
                    score = paired_summary(list(pool.map(world, tasks)), 1)
                    verified.append(
                        dict(
                            position=index,
                            alternative=champion,
                            **score,
                            p=paired_p(score["gained"], score["lost"]),
                        )
                    )
        finally:
            sys.path.remove(d)
    for entry, adjusted in zip(verified, holm_probabilities([v["p"] for v in verified])):
        entry["adjusted_p"] = adjusted
        entry["supported"] = adjusted <= 0.05
    games = screen_worlds * sum(len(p.actions) for p in positions) + verify_worlds * 2 * len(verified)
    return dict(
        revision=revision,
        screen_worlds=screen_worlds,
        verify_worlds=verify_worlds,
        finalists=finalists,
        completed_continuations=games,
        screened=screened,
        verified=verified,
    )


def print_report(report):
    print(
        f"Screened {len(report['screened'])} positions with {report['screen_worlds']} shared worlds each. "
        f"Rechecked {len(report['verified'])} alternatives on {report['verify_worlds']} fresh worlds each. "
        f"{report['completed_continuations']} continuations finished."
    )
    for result in report["verified"]:
        pos = report["screened"][result["position"]]
        i = result["alternative"]
        early = pos["results"][i - 1]
        print(
            f"Board {pos['board']}, move {pos['move']}, {pos['actor']} at {pos['points']} points, holding {pos['hand']}."
        )
        print(f"  Recorded move — {pos['descriptions'][0]}. {pos['consequences'][0]}")
        print(f"  Alternative — {pos['descriptions'][i]}. {pos['consequences'][i]}")
        print(
            f"  In discovery the recorded move won {early['recorded_wins']} and the alternative won {early['alternative_wins']}. "
            f"Fresh wins were {result['recorded_wins']} and {result['alternative_wins']}."
        )
        verdict = (
            "fresh replays support the proposed switch"
            if result["supported"]
            else "fresh replays leave the proposed switch unconfirmed"
        )
        print(
            f"  Alternative alone won {result['gained']} worlds, and the recorded move alone won {result['lost']}. "
            f"{verdict.capitalize()} (adjusted one-sided p={result['adjusted_p']:.3g})."
        )
    if not report["verified"]:
        print("No screened alternative produced more wins than its recorded decision.")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--revision", default="v_17", help="Git revision of the source and continuation bots")
    p.add_argument("--seed", type=int, default=823000, help="first board seed")
    p.add_argument("--games", type=int, default=4)
    p.add_argument("--positions", type=int, default=2, help="maximum sampled midgame choices per game")
    p.add_argument("--screen-worlds", type=int, default=6)
    p.add_argument("--verify-worlds", type=int, default=32)
    p.add_argument("--finalists", type=int, default=3)
    p.add_argument("--workers", type=int, default=4)
    p.add_argument("--output", type=Path, help="optional local JSON report")
    args = p.parse_args()
    if (
        min(
            args.games,
            args.positions,
            args.screen_worlds,
            args.verify_worlds,
            args.finalists,
            args.workers,
        )
        < 1
    ):
        p.error("counts must be positive")
    sources, positions = [], []
    with TemporaryDirectory() as d:
        export_policy(d, args.revision, "review_policy")
        sys.path.insert(0, d)
        try:
            with ProcessPoolExecutor(args.workers) as pool:
                for info, chosen in pool.map(
                    generate, range(args.seed, args.seed + args.games), [args.positions] * args.games
                ):
                    sources.append(info)
                    positions.extend(chosen)
        finally:
            sys.path.remove(d)
    print(
        f"Finished {len(sources)} {args.revision} games and found {sum(s['eligible'] for s in sources)} "
        "eligible midgame decisions.",
        flush=True,
    )
    report = run_review(
        positions,
        revision=args.revision,
        screen_worlds=args.screen_worlds,
        verify_worlds=args.verify_worlds,
        finalists=args.finalists,
        workers=args.workers,
    )
    report["sources"] = sources
    print_report(report)
    from bots.replay_labels import save_review_labels
    from bots.replay_learning import STORE
    save_review_labels(report, STORE)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    if os.environ.get("PYTHONHASHSEED") != "0":
        os.execve(sys.executable, sys.orig_argv, {**os.environ, "PYTHONHASHSEED": "0"})
    main()
