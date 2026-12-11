"""Mine frozen v_12 midgame stalls and replay the decision that preceded each stall."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from functools import partial
from importlib import import_module
import os
import random
import sys
from tempfile import TemporaryDirectory

from catanatron import Color, Game
from catanatron.models.enums import ActionRecord, ActionType as T
from catanatron.state_functions import (
    get_actual_victory_points, get_player_freqdeck, get_visible_victory_points,
)
from versions import export_policy

BUILDS = (T.BUILD_CITY, T.BUILD_SETTLEMENT)
INVESTMENTS = (*BUILDS, T.BUY_DEVELOPMENT_CARD, T.BUILD_ROAD)


def choices(game, first):
    """Keep the observed action, and two plausible alternatives from distinct categories."""
    from frozen_midgame.player import BotPlayer
    available = game.playable_actions
    if not any(a.action_type == T.END_TURN for a in available):
        return []
    investments = [a for a in available if a.action_type in INVESTMENTS]
    if not investments or first.action_type not in (*INVESTMENTS, T.END_TURN, T.OFFER_TRADE):
        return []
    player = BotPlayer(first.color)
    moves = [first]
    while len(moves) < 3:
        others = [a for a in investments if all(a.action_type != b.action_type for b in moves)]
        if not others:
            break
        moves.append(player.decide(game, others))
    if len(moves) < 3 and first.action_type != T.END_TURN:
        moves.append(next(a for a in available if a.action_type == T.END_TURN))
    return moves


def matches_focus(game, actor, options, focus):
    if focus == "site":
        return contested_site(game, actor, options) is not None
    if focus == "city":
        hand = get_player_freqdeck(game.state, actor)
        kinds = [kind for owner, kind in game.state.board.buildings.values() if owner == actor]
        return ("SETTLEMENT" in kinds and kinds.count("CITY") < 4
                and max(0, 2 - hand[3]) + max(0, 3 - hand[4]) == 1
                and {T.BUY_DEVELOPMENT_CARD, T.END_TURN} <= {a.action_type for a in options})
    return True


def mine(seed, stall_turns, focus):
    """First mature stall per board. Productive builds reset this seat's pending episode."""
    from frozen_midgame.player import BotPlayer
    game = Game([BotPlayer(c) for c in Color], seed=seed)
    pending = {}
    ends = Counter()
    while not game.winning_color() and game.state.num_turns < 1000:
        player = game.state.current_player()
        actor = player.color
        move = player.decide(game, game.playable_actions)
        if move.action_type in BUILDS:
            pending.pop(actor, None)
        elif actor not in pending and 4 <= get_actual_victory_points(game.state, actor) <= 7:
            options = choices(game, move)
            if len(options) > 1 and matches_focus(game, actor, options, focus):
                if stall_turns == 0:
                    return game.copy(), options
                pending[actor] = game.copy(), options, ends[actor]
        if move.action_type == T.END_TURN:
            ends[actor] += 1
            if actor in pending:
                position, options, start = pending[actor]
                if ends[actor] - start >= stall_turns:
                    return position, options
        game.execute(move)
    return None


def contested_site(game, actor, moves):
    """An immediately contested site either served now or reached by a candidate road."""
    board = game.state.board
    reach = set(board.buildable_node_ids(actor))
    for move in moves:
        if move.action_type == T.BUILD_ROAD:
            trial = board.copy()
            trial.build_road(actor, move.value)
            reach.update(trial.buildable_node_ids(actor))
    rival = {n for color in game.state.colors if color != actor for n in board.buildable_node_ids(color)}
    shared = reach & rival
    if shared:
        return max(shared, key=lambda n: (sum(board.map.node_production[n].values()), -n))


@dataclass
class Outcome:
    wins: int
    delay: int
    own_site: int
    rival_site: int


def branch(position, first, site, seed):
    from frozen_midgame.player import BotPlayer
    game = position.copy()
    game.random = game.state.random = random.Random(seed)
    # Separate streams keep all future dice and the order of remaining
    # development cards paired even when branches steal at different times.
    dice = random.Random(seed ^ 0x15A)
    random.Random(seed ^ 0xC47).shuffle(game.state.development_listdeck)
    game.state.players = [BotPlayer(c) for c in game.state.colors]
    actor = first.color
    own_ends = 0
    delay = 4  # restricted delay, own turn offsets 0..3; also 4 if game ends earlier
    move = first
    while True:
        if move.color == actor:
            if move.action_type in BUILDS:
                delay = min(delay, own_ends)
            if move.action_type == T.END_TURN:
                own_ends += 1
        record = None
        if move.action_type == T.ROLL:
            record = ActionRecord(move, (dice.randint(1, 6), dice.randint(1, 6)))
        game.execute(move, action_record=record)
        winner = game.winning_color()
        if winner:
            break
        if game.state.num_turns >= 1000:
            raise RuntimeError(f"Unfinished branch on board {game.seed} with chance seed {seed}")
        move = game.state.current_player().decide(game, game.playable_actions)
    owner = game.state.board.buildings.get(site, (None, None))[0]
    return Outcome(int(winner == actor), delay, int(owner == actor), int(owner not in (None, actor)))


def audit(seed, repeats, stall_turns, chance_start, focus, challenger):
    example = mine(seed, stall_turns, focus)
    if example is None:
        return None
    position, options = example
    actor = options[0].color
    site = contested_site(position, actor, options)
    observations = []
    for move in options:
        counts = Counter()
        for i in range(repeats):
            outcome = branch(position, move, site, seed * 100000 + i + chance_start)
            counts.update(vars(outcome))
            counts["built"] += int(outcome.delay < 4)
        observations.append((move.action_type.name, move.value, dict(counts)))
    choice = None
    if challenger:
        package = "player" if challenger == "working" else "challenger.player"
        move = import_module(package).BotPlayer(actor).decide(position, position.playable_actions)
        choice = (move.action_type.name, move.value)
    opponent_points = max(get_visible_victory_points(position.state, color)
                          for color in position.state.colors if color != actor)
    return dict(challenger=choice, highest_visible_rival=opponent_points, seed=seed, action=len(position.state.action_records), actor=actor.value,
                points=get_actual_victory_points(position.state, actor),
                hand=get_player_freqdeck(position.state, actor), contested=site, options=observations)


def compare_to_holding(rows, repeats):
    """Paired differences, equally weighted per originating board within each contrast."""
    for name in ("BUY_DEVELOPMENT_CARD", "BUILD_ROAD", "OFFER_TRADE", "BUILD_SETTLEMENT", "BUILD_CITY"):
        pairs = []
        for row in rows:
            options = {kind: counts for kind, _, counts in row["options"]}
            if name in options and "END_TURN" in options:
                pairs.append((options[name], options["END_TURN"]))
        if not pairs:
            continue
        totals = [sum((Counter(pair[i]) for pair in pairs), Counter()) for i in range(2)]
        print(name, "versus holding on", len(pairs), "boards;",
              "out of", len(pairs) * repeats, "per choice", totals)
        if len(pairs) >= 2:
            diffs = [(a["wins"] - b["wins"]) / repeats for a, b in pairs]
            rng = random.Random(10981)
            boot = sorted(sum(rng.choices(diffs, k=len(diffs))) / len(diffs) for _ in range(4000))
            print("Win difference and board-paired 95% interval (percentage points)",
                  *(round(100 * v, 1) for v in (sum(diffs) / len(diffs), boot[99], boot[3899])))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start", type=int, default=320000)
    parser.add_argument("--boards", type=int, default=32)
    parser.add_argument("--repeats", type=int, default=6)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--stall-turns", type=int, default=3,
                        help="actor turn endings without a city/settlement; zero samples prospectively")
    parser.add_argument("--challenger", help="also print a working or frozen revision's choice before branching")
    parser.add_argument("--focus", choices=("any", "city", "site"), default="any")
    parser.add_argument("--chance-start", type=int, default=0)
    args = parser.parse_args()
    if min(args.boards, args.repeats, args.workers) < 1 or args.stall_turns < 0:
        parser.error("boards, repeats and workers must be positive; stall-turns may also be zero")
    run = partial(audit, repeats=args.repeats, stall_turns=args.stall_turns, chance_start=args.chance_start,
                  focus=args.focus, challenger=args.challenger)
    totals = Counter()
    rows = []
    with TemporaryDirectory() as directory:
        export_policy(directory, "v_12", "frozen_midgame")
        if args.challenger and args.challenger != "working":
            export_policy(directory, args.challenger, "challenger")
        sys.path.insert(0, directory)
        with ProcessPoolExecutor(args.workers) as workers:
            for row in workers.map(run, range(args.start, args.start + args.boards)):
                if row:
                    rows.append(row)
                    print(row, flush=True)
                    totals.update(stalls=1, contested=int(row["contested"] is not None),
                                  completed=len(row["options"])*args.repeats)
    print("Boards screened", args.boards, dict(totals))
    compare_to_holding(rows, args.repeats)


if __name__ == "__main__":
    if os.environ.get("PYTHONHASHSEED") != "0":
        os.execve(sys.executable, [sys.executable, *sys.argv], {**os.environ, "PYTHONHASHSEED": "0"})
    main()
