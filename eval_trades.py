"""Compare working-tree Winter against the pre-trade-tuning commit on paired boards."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import time

from catanatron import Color, Game
from catanatron.models.enums import ActionType
from winter import WinterPlayer

BASELINE = "8ca0e2cf43539953aa430f7701729bab0e3634d9"


def export_baseline(directory):
    package = Path(directory, "baseline")
    package.mkdir()
    (package / "__init__.py").touch()
    for filename in ("bot.py", "winter.py"):
        source = subprocess.check_output(
            ["git", "show", f"{BASELINE}:{filename}"], cwd=Path(__file__).parent, text=True
        )
        # Isolate the old adapter's absolute import from the current policy.
        (package / filename).write_text(source.replace("from bot import choose", "from .bot import choose"))


def play_pair(seed):
    from baseline.winter import WinterPlayer as PreviousPlayer

    counts = Counter()
    for assignment in (0, 1):
        current = {color for i, color in enumerate(Color) if i % 2 == assignment}
        players = [(WinterPlayer if c in current else PreviousPlayer)(c) for c in Color]
        game = Game(players, seed=seed)
        def decide(player, position, actions):
            action = player.decide(position, actions)
            # The historical bot confirms original acceptances blindly. It has no
            # concept of amended terms, so do not send amendments to that bot.
            if (action.action_type == ActionType.COUNTER_TRADE and
                    position.state.colors[position.state.current_turn_index] not in current):
                return next(a for a in actions if a.action_type == ActionType.REJECT_TRADE)
            return action

        winner = game.play(decide_fn=decide)
        if winner is None:
            counts["unfinished"] += 1
        else:
            counts["current_wins" if winner in current else "previous_wins"] += 1

        awaiting_build = None
        offerer = None
        accepted = False
        counters = set()
        for record in game.state.action_records:
            action = record.action
            side = "current" if action.color in current else "previous"
            if awaiting_build is not None and action.color == awaiting_build:
                if action.action_type in (ActionType.BUILD_ROAD, ActionType.BUILD_SETTLEMENT,
                                           ActionType.BUILD_CITY, ActionType.BUY_DEVELOPMENT_CARD):
                    counts[side + "_deals_followed_by_build"] += 1
                    awaiting_build = None
                elif action.action_type == ActionType.END_TURN:
                    awaiting_build = None
            if action.action_type == ActionType.ROLL:
                counts[side + "_turns"] += 1
            elif action.action_type == ActionType.OFFER_TRADE:
                counts[side + "_offers"] += 1
                counters.clear()
                offerer = side
                accepted = False
            elif action.action_type == ActionType.ACCEPT_TRADE and not accepted:
                counts[offerer + "_accepted_offers"] += 1
                accepted = True
            elif action.action_type == ActionType.COUNTER_TRADE:
                counters.add(action.color)
                counts[side + "_counters"] += 1
            elif action.action_type == ActionType.CONFIRM_TRADE:
                if action.value[-1] in counters:
                    counts[side + "_confirmed_counter"] += 1
                counts[side + "_confirmed"] += 1
                awaiting_build = action.color
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start", type=int, default=1000, help="first board seed")
    parser.add_argument("--seeds", type=int, default=40, help="two games per seed")
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    if min(args.seeds, args.workers) < 1:
        parser.error("seeds and workers must be positive")
    start = time.perf_counter()
    with TemporaryDirectory() as directory:
        export_baseline(directory)
        # Spawned workers inherit sys.path via multiprocessing.
        sys.path.insert(0, directory)
        with ProcessPoolExecutor(args.workers) as pool:
            total = Counter()
            for counts in pool.map(play_pair, range(args.start, args.start + args.seeds)):
                total.update(counts)
        sys.path.remove(directory)
    result = {"baseline": BASELINE, "first_seed": args.start, "seeds": args.seeds,
              "games": 2 * args.seeds, "unfinished": total["unfinished"],
              "seconds": round(time.perf_counter() - start, 2)}
    for side in ("current", "previous"):
        stats = {key: total[f"{side}_{key}"] for key in ("wins", "turns", "offers", "accepted_offers", "confirmed", "counters", "confirmed_counter", "deals_followed_by_build")}
        stats["accepted_fraction"] = round(stats["accepted_offers"] / stats["offers"], 4) if stats["offers"] else None
        stats["confirmed_fraction"] = round(stats["confirmed"] / stats["offers"], 4) if stats["offers"] else None
        stats["offers_per_turn"] = round(stats["offers"] / stats["turns"], 4) if stats["turns"] else None
        result[side] = stats
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    if os.environ.get("PYTHONHASHSEED") != "0":
        os.execve(sys.executable, [sys.executable, *sys.argv], {**os.environ, "PYTHONHASHSEED": "0"})
    main()
