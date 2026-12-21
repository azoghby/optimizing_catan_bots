"""Paired V22 games. One test seat per board, shared opening order and dice."""

import argparse
import json
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from math import comb
from random import Random
from time import perf_counter

from catanatron import Color, Game
from catanatron.game import TURNS_LIMIT
from catanatron.models.enums import ActionRecord
from catanatron.models.enums import ActionType as T
from catanatron.state_functions import get_actual_victory_points

from bots.practice import Expert
from bots.v22 import V22, Reference, V22Defense, V22Expert
from bots.v22_responses import STYLES, respond


class Tactics(V22):
    draft = economy = strategy = disruption = False


class Draft(Tactics):
    draft = True


class Economy(Tactics):
    economy = True


class Plan(Tactics):
    strategy = True


class Disruption(Tactics):
    disruption = True


POLICIES = {
    "normal": Reference,
    "expert": Expert,
    "full": V22,
    "defense": V22Defense,
    "search": V22Expert,
    "tactics": Tactics,
    "draft": Draft,
    "economy": Economy,
    "plan": Plan,
    "disruption": Disruption,
}


def make_subject(policy, hero, worlds):
    subject = POLICIES[policy](hero)
    if worlds and policy in ("expert", "search"):
        subject.worlds = worlds
        subject.budget = float("inf")
    return subject


def play(seed, policy, lineup, worlds=0):
    hero = list(Color)[seed % 4]
    subject = make_subject(policy, hero, worlds)
    rivals = [c for c in Color if c != hero]
    styles = {
        c: STYLES[(i + seed // 4) % len(STYLES)] if lineup == "mixed" else "normal"
        for i, c in enumerate(rivals)
    }
    game = Game([subject if c == hero else Reference(c) for c in Color], seed=seed)
    s = game.state
    dice = Random(seed ^ 0xC220)
    costs = []
    searches = swaps = pairs = 0
    plans = Counter()
    while game.winning_color() is None and s.num_turns < TURNS_LIMIT:
        player = s.current_player()
        if player.color == hero:
            start = perf_counter()
            move = subject.decide(game, game.playable_actions)
            costs.append(perf_counter() - start)
            if plan := getattr(subject, "last_plan", None):
                plans[plan.style] += 1
            if search := getattr(subject, "last_search", None):
                searches += 1
                pairs += search[0]
                swaps += bool(search[1])
        else:
            move = respond(styles[player.color], player, game, game.playable_actions)
        record = (
            ActionRecord(move, (dice.randint(1, 6), dice.randint(1, 6)))
            if move.action_type == T.ROLL
            else None
        )
        game.execute(move, action_record=record)
    winner = game.winning_color()
    return {
        "win": winner == hero,
        "winner": winner.name if winner else None,
        "seat": s.colors.index(hero),
        "points": get_actual_victory_points(s, hero),
        "turns": s.num_turns,
        "plans": plans,
        "seconds": round(sum(costs), 4),
        "peak": round(max(costs, default=0), 4),
        "searches": searches,
        "pairs": pairs,
        "swaps": swaps,
    }


def match(task):
    seed, lineup, policies, worlds = task
    return dict(
        seed=seed, lineup=lineup, **{p: play(seed, p, lineup, worlds) for p in policies}
    )


def paired(rows, baseline, candidate):
    """Count changed wins, treating the board as the unit of evidence."""
    if not rows or len({r["seed"] for r in rows}) != len(rows):
        raise ValueError("Expected one row per unique board")
    differences = Counter()
    for r in rows:
        a, b = r[baseline], r[candidate]
        if a["seat"] != b["seat"] or not a["winner"] or not b["winner"]:
            raise ValueError("Incomplete or unmatched board")
        differences[int(b["win"]) - int(a["win"])] += 1
    gained, lost = differences[1], differences[-1]
    n = gained + lost
    tail = sum(comb(n, i) for i in range(min(gained, lost) + 1)) / 2**n
    return {
        "baseline": baseline,
        "candidate": candidate,
        "boards": len(rows),
        "baseline_wins": sum(r[baseline]["win"] for r in rows),
        "candidate_wins": sum(r[candidate]["win"] for r in rows),
        "gained": gained,
        "lost": lost,
        "exact_two_sided_p": min(1.0, 2 * tail),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start", type=int, default=72200000)
    parser.add_argument("--boards", type=int, default=32)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument(
        "--worlds",
        type=int,
        default=0,
        help="Fixed samples without timer for both search bots (0 uses real budgets)",
    )
    parser.add_argument("--lineup", choices=["mixed", "normal"], default="mixed")
    parser.add_argument(
        "--variants", nargs="+", choices=POLICIES, default=["normal", "full"]
    )
    parser.add_argument(
        "--report",
        action="store_true",
        help="Read game rows from stdin and compare each variant to the first",
    )
    args = parser.parse_args()
    if (
        args.worlds < 0
        or args.boards < 1
        or args.workers < 1
        or len(set(args.variants)) != len(args.variants)
    ):
        parser.error(
            "Use positive board and worker counts, nonnegative worlds and distinct variants"
        )
    if args.report:
        if len(args.variants) < 2:
            parser.error("Specify a baseline and at least one candidate")
        rows = [json.loads(line) for line in sys.stdin if line.strip()]
        for candidate in args.variants[1:]:
            print(json.dumps(paired(rows, args.variants[0], candidate)))
        return
    tasks = (
        (i, args.lineup, args.variants, args.worlds)
        for i in range(args.start, args.start + args.boards)
    )
    with ProcessPoolExecutor(args.workers) as pool:
        for row in pool.map(match, tasks):
            print(json.dumps(row), flush=True)


if __name__ == "__main__":
    main()
