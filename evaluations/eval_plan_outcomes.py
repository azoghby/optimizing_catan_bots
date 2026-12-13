"""Measure delayed purchases in frozen self-play. No live policy changes."""
from collections import Counter, defaultdict
from random import Random
from statistics import mean
from concurrent.futures import ProcessPoolExecutor
import argparse
import sys
from tempfile import TemporaryDirectory

from catanatron import Color, Game
from catanatron.models.enums import ActionType as T
from catanatron.state_functions import get_actual_victory_points
from versions import export_policy

BUILDS = (T.BUILD_SETTLEMENT, T.BUILD_CITY, T.BUY_DEVELOPMENT_CARD)


def audit(task):
    seed, worlds, challenger = task
    from frozen_audit.player import BotPlayer

    game = Game([BotPlayer(c) for c in Color], seed=seed)
    rows = []
    seen = set()

    def record(player, current, actions):
        actor = player.color
        legal = {a.action_type for a in actions}
        choice = player.decide(current, actions)
        if T.END_TURN in legal and 3 <= get_actual_victory_points(current.state, actor) <= 8:
            for build in BUILDS:
                if build not in legal or build in seen:
                    continue
                seen.add(build)
                sites = {a.value for a in actions if a.action_type == T.BUILD_SETTLEMENT}
                contested = build == T.BUILD_SETTLEMENT and any(
                    sites.intersection(current.state.board.buildable_node_ids(c))
                    for c in current.state.colors if c != actor)
                rows.append((len(current.state.action_records), actor, build, choice.action_type, contested))
        if choice.action_type == T.END_TURN:
            seen.clear()
        return choice

    winner = game.play(decide_fn=record)
    if winner is None:
        raise RuntimeError(f"Unfinished board {seed}")
    actions = [r.action for r in game.state.action_records]
    if worlds:
        return compare(game, rows, worlds, BotPlayer, challenger)
    return [(seed, index + 1, actor.name, build.name, choice.name, contested,
             followed(actions[index:], actor, build), actor == winner)
            for index, actor, build, choice, contested in rows]


def compare(game, rows, worlds, policy, challenger=False):
    from catanatron.models.player import Player
    from .eval_midgame_corpus import stable_seed
    from experiments.midgame_world import branch_wins
    from bots.midgame_policy import options

    targets = {index for index, _, build, first, _ in rows
               if build == T.BUILD_SETTLEMENT and first == T.BUILD_ROAD}
    if not targets:
        return []
    replay = Game([Player(c) for c in Color], seed=game.seed)
    results = []
    for index, record in enumerate(game.state.action_records):
        if index in targets:
            settle = next(a for a, _ in options(replay, record.action)
                          if a.action_type == T.BUILD_SETTLEMENT)
            from bots.road_site_candidate import reconsider, road_context
            changed = reconsider(replay, record.action) == settle
            if worlds == -1:
                results.append((game.seed, index + 1, settle.value, road_context(replay, record.action), int(changed)))
            elif challenger and not changed:
                pass
            else:
                pairs = Counter(tuple(branch_wins(
                    replay, [record.action, settle],
                    stable_seed("road-or-site", game.seed, index + 1, sample), policy_cls=policy
                )) for sample in range(worlds))
                results.append((game.seed, index + 1, settle.value, pairs[1, 1],
                                pairs[1, 0], pairs[0, 1], pairs[0, 0]))
        replay.execute(record.action, validate_action=False, action_record=record)
    if replay.winning_color() != game.winning_color():
        raise RuntimeError("Replay diverged")
    return results


def followed(actions, actor, build):
    for action in actions:
        if action.color != actor:
            continue
        if action.action_type == T.END_TURN:
            return False
        if action.action_type == build:
            return True
    return False


def paired_report(rows):
    """Resample boards so repeated positions on one board stay together."""
    by_board = defaultdict(list)
    both = road = site = neither = 0
    print("seed move site both road_only settle_only neither")
    for row in rows:
        print(*row, flush=True)
        seed, _, _, b, r, s, n = row
        by_board[seed].append((s - r) / (b + r + s + n))
        both += b
        road += r
        site += s
        neither += n
    if not by_board:
        print("No qualifying decisions")
        return
    deltas = [mean(group) for group in by_board.values()]
    print(f"Boards {len(deltas)}, positions {sum(map(len, by_board.values()))}, "
          f"pairs {both + road + site + neither}, road wins {both + road}, "
          f"settle wins {both + site}, road only {road}, settle only {site}")
    if len(deltas) == 1:
        print(f"Mean board difference {mean(deltas):+.2%}, one board cannot estimate board uncertainty")
        return
    rng = Random(913)
    samples = sorted(mean(rng.choices(deltas, k=len(deltas))) for _ in range(10000))
    print(f"Mean board difference {mean(deltas):+.2%}, "
          f"95% bootstrap interval {samples[249]:+.2%} to {samples[9749]:+.2%}")


def report(rows):
    groups = {}
    for seed, move, actor, build, choice, contested, bought, won in rows:
        key = build, contested, choice
        counts, boards, examples = groups.setdefault(key, (Counter(), set(), []))
        counts.update(attempts=1, bought=int(bought), lost_without=int(not bought and not won))
        boards.add(seed)
        if not bought and not won and len(examples) < 3:
            examples.append(f"{seed}/{move}/{actor}")
    print("available shared_site first_action boards turns purchased losing_seat_without_purchase examples")
    for key, (counts, boards, examples) in sorted(groups.items()):
        print(*key, len(boards), counts["attempts"], counts["bought"], counts["lost_without"], *examples)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start", type=int, default=925000)
    parser.add_argument("--games", type=int, default=60)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--worlds", type=int, default=0, help="Compare road-first and settlement on matched futures")
    parser.add_argument("--classify", action="store_true", help="Classify road contexts without simulating futures")
    parser.add_argument("--challenger", action="store_true", help="Only simulate positions changed by road_site_candidate")
    args = parser.parse_args()
    if args.challenger and args.worlds < 1:
        parser.error("--challenger requires positive --worlds")
    if args.classify and args.worlds:
        parser.error("Choose classification or paired simulations")
    if args.games < 1 or args.worlds < 0:
        parser.error("Require positive games and nonnegative worlds")
    with TemporaryDirectory() as directory:
        export_policy(directory, "v_17", "frozen_audit")
        sys.path.insert(0, directory)
        with ProcessPoolExecutor(args.workers) as pool:
            tasks = [(seed, -1 if args.classify else args.worlds, args.challenger) for seed in range(args.start, args.start + args.games)]
            rows = (row for block in pool.map(audit, tasks) for row in block)
            if args.classify:
                print("seed move site context changed")
                for row in rows:
                    print(*row)
            elif args.worlds:
                paired_report(rows)
            else:
                report(rows)
