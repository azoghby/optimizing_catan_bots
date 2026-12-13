"""Replay decisions and paired alternative futures from two recorded four-player games."""

import argparse
import pickle
import random
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from importlib import import_module
from itertools import combinations
from math import log, sqrt
from tempfile import TemporaryDirectory

from catanatron import Color, Game
from catanatron.models.enums import Action, ActionRecord
from catanatron.models.enums import ActionType as T
from catanatron.models.map import (
    BASE_MAP_TEMPLATE,
    PORT_DIRECTION_TO_NODEREFS,
    CatanMap,
)
from catanatron.models.tiles import LandTile, Port, Water
from catanatron.state_functions import get_player_freqdeck

from versions import export_policy

# x increases east; row centers are three y-units apart. Node offsets are
# measured in half-hex widths and quarter-hex heights on the point-up board.
OFFSETS = {
    "NORTH": (0, -2),
    "NORTHEAST": (1, -1),
    "SOUTHEAST": (1, 1),
    "SOUTH": (0, 2),
    "SOUTHWEST": (-1, 1),
    "NORTHWEST": (-1, -1),
}
RES = {"F": "WOOD", "B": "BRICK", "G": "WHEAT", "S": "SHEEP", "O": "ORE", "D": None}
PORT_EDGES = [
    ((-3, -7), (-2, -8)),
    ((0, -8), (1, -7)),
    ((3, -5), (4, -4)),
    ((5, -1), (5, 1)),
    ((4, 4), (3, 5)),
    ((1, 7), (0, 8)),
    ((-2, 8), (-3, 7)),
    ((-4, 4), (-4, 2)),
    ((-4, -2), (-4, -4)),
]


@dataclass(frozen=True)
class Recording:
    name: str
    rows: str
    ports: str
    # The settlement coordinate and the other endpoint of its starting road.
    picks: tuple


WORLD = Recording(
    "2025 world final",
    "G8 G3 F6 / G10 F4 D B2 / O9 O5 F11 F9 S5 / O12 B6 B3 G10 / S11 S4 S8",
    "- G O - S - - B F",
    (
        ((-3, -1), (-4, -2)),
        ((3, 1), (4, 2)),
        ((-1, 1), (0, 2)),
        ((-1, -5), (-1, -7)),
        ((0, 4), (1, 5)),
        ((3, 5), (2, 4)),
        ((-2, 4), (-3, 5)),
        ((3, -5), (4, -4)),
    ),
)
SHEEP = Recording(
    "sheep-port game (held out)",
    "F5 B2 G6 / F8 B10 F9 D / G4 S3 G11 S4 O3 / O11 G6 B5 S8 / O12 F9 S10",
    "O - G - F S - - B",
    (
        ((0, 4), (1, 5)),
        ((2, 2), (2, 4)),
        ((1, -5), (2, -4)),
        ((-2, 2), (-3, 1)),
        ((-2, -4), (-3, -5)),
        ((-3, -1), (-4, -2)),
        ((1, 7), (0, 8)),
        ((3, 5), (4, 4)),
    ),
)


def reconstruct(recording):
    base = CatanMap.from_template(BASE_MAP_TEMPLATE, rng=random.Random(0))
    tiles = base.tiles.copy()
    nodes = {}
    layout = recording.rows.split(" / ")
    for row, z in zip(layout, range(-2, 3), strict=True):
        coords = sorted(k for k in base.land_tiles if k[2] == z)
        for coord, token in zip(coords, row.split(), strict=True):
            tile = tiles[coord]
            tiles[coord] = LandTile(
                tile.id, RES[token[0]], int(token[1:]) if token != "D" else None, tile.nodes, tile.edges
            )
            x = 2 * coord[0] + z
            for direction, node in tile.nodes.items():
                dx, dy = OFFSETS[direction.value]
                point = (x + dx, 3 * z + dy)
                if nodes.setdefault(point, node) != node:
                    raise ValueError(f"Inconsistent coordinates for node {node} at {point}")
    water = {k: t for k, t in tiles.items() if not isinstance(t, LandTile)}
    for k, t in water.items():
        tiles[k] = Water(t.nodes, t.edges)
    for port_id, (pair, token) in enumerate(zip(PORT_EDGES, recording.ports.split(), strict=True)):
        endpoints = {nodes[p] for p in pair}
        matches = [
            (k, t, direction)
            for k, t in water.items()
            for direction, refs in PORT_DIRECTION_TO_NODEREFS.items()
            if {t.nodes[r] for r in refs} == endpoints
        ]
        ((k, t, direction),) = matches
        resource = None if token == "-" else RES[token]
        tiles[k] = Port(port_id, resource, direction, t.nodes, t.edges)
    return CatanMap.from_tiles(tiles), nodes


def run(recording, policy):
    game_map, nodes = reconstruct(recording)
    game = Game([policy(c) for c in Color], seed=0, catan_map=game_map)
    hits = Counter()
    for index, (point, road) in enumerate(recording.picks, start=1):
        if recording == WORLD and index == 8:
            world_snapshot = pickle.dumps(game), nodes[point], nodes[(1, 7)], nodes[(1, 1)]
        for kind, target in (
            (T.BUILD_SETTLEMENT, nodes[point]),
            (T.BUILD_ROAD, tuple(sorted((nodes[point], nodes[road])))),
        ):
            actions = game.playable_actions
            actual = next(a for a in actions if a.action_type == kind and a.value == target)
            predicted = game.state.current_player().decide(game, actions)
            hit = predicted == actual
            hits[kind] += hit
            if kind == T.BUILD_SETTLEMENT:
                print(
                    f"  pick {index}: chose {predicted.value}, recorded {target}, "
                    f"{'match' if hit else 'different'}"
                )
            game.execute(actual)  # Always condition the next prediction on the film.
        if recording == SHEEP and index == 2:
            # Keep Drew's first settlement and road. Give the intervening four picks to the bots.
            draft = pickle.loads(pickle.dumps(game))
            for _ in range(8):  # A settlement and a road for each pick.
                draft.play_tick()
            port_available = any(
                a.action_type == T.BUILD_SETTLEMENT and a.value == nodes[(1, 7)]
                for a in draft.playable_actions
            )
            print("  Sheep port available on the return after bot rival picks:", port_available)
    print(
        "  settlement matches", hits[T.BUILD_SETTLEMENT], "/ 8; road matches", hits[T.BUILD_ROAD], "/ 8"
    )
    if recording == SHEEP:
        city_site(game, nodes, policy)
        return second_turn(game, nodes)
    return world_snapshot


def city_site(game, nodes, policy):
    """Conditional city-site question using the public frame at 10:04."""
    prefix = policy.__module__.rpartition(".")[0]
    package = f"{prefix}." if prefix else ""
    plan_module = import_module(package + "land_strategy")
    table_module = import_module(package + "trade_policy")
    board = game.state.board.copy()
    red, orange, blue, black = game.state.colors
    for color, start, end in (
        (black, (-3, 1), (-4, 2)),
        (blue, (2, -4), (3, -5)),
        (blue, (1, -5), (0, -4)),
        (red, (4, 4), (4, 2)),
    ):
        board.build_road(color, (nodes[start], nodes[end]))
    board.build_settlement(black, nodes[(-4, 2)])
    board.build_settlement(blue, nodes[(3, -5)])
    # Drew ported four sheep for a wheat and an ore. He can upgrade either of his sites.
    hand = (0, 0, 1, 2, 3)
    seats = (
        table_module.PublicSeat(red, 2, 8),
        table_module.PublicSeat(orange, 2, 6),
        table_module.PublicSeat(blue, 3, 4, dev_count=1),
        table_module.PublicSeat(black, 3, 6),
    )
    table = table_module.TradeTable(seats, orange, own_points=2)
    targets = (nodes[(2, 2)], nodes[(1, 7)])
    production = Counter()
    for node in targets:
        production.update(board.map.node_production[node])
    plan = plan_module.LandPlan(orange, hand, board, table, production)
    scores = [plan.score(Action(orange, T.BUILD_CITY, node)) for node in targets]
    choice = max(range(len(scores)), key=scores.__getitem__)
    print(
        f"  First-city locations: 4/5/8 scores {scores[0]:.3f}; 9/10 scores {scores[1]:.3f}.",
        f"Chosen {targets[choice]}, filmed {targets[0]}.",
    )


def second_turn(game, nodes):
    # Public dice log and Black's first paid road, 6:45–7:13. Colonist's
    # unfilled wildcard offers have no equivalent in the four-player engine.
    for i, dice in enumerate(((2, 6), (2, 2), (5, 3), (2, 4), (2, 2), (1, 1))):
        roll = next(a for a in game.playable_actions if a.action_type == T.ROLL)
        game.execute(roll, action_record=ActionRecord(roll, dice))
        if i == 3:
            road = tuple(sorted((nodes[(-3, 1)], nodes[(-4, 2)])))
            game.execute(
                next(
                    a
                    for a in game.playable_actions
                    if a.action_type == T.BUILD_ROAD and a.value == road
                )
            )
        if i < 5:
            game.execute(next(a for a in game.playable_actions if a.action_type == T.END_TURN))
    actor = game.state.current_color()
    assert tuple(get_player_freqdeck(game.state, actor)) == (1, 0, 5, 0, 0)
    decision = game.state.current_player().decide(game, game.playable_actions)
    print(
        "  Second turn, before negotiating: chose",
        decision.action_type.value,
        decision.value,
        "; film offered one wood for one wheat, then one sheep for one wheat.",
    )

    # Replay the documented deal. Red's counter offered sheep for Drew's
    # wood. The other seats made no deal; enforce sequential resolution.
    sheep_for_wheat = (0, 0, 1, 0, 0, 0, 0, 0, 1, 0)
    wood_for_sheep = (1, 0, 0, 0, 0, 0, 0, 1, 0, 0)
    game.execute(Action(actor, T.OFFER_TRADE, sheep_for_wheat))
    red = game.state.colors[0]
    while game.state.current_color() != actor:
        responder = game.state.current_color()
        if responder == red:
            game.execute(Action(red, T.COUNTER_TRADE, wood_for_sheep))
        else:
            game.execute(next(a for a in game.playable_actions if a.action_type == T.REJECT_TRADE))
    decision = game.state.current_player().decide(game, game.playable_actions)
    print("  Red's counter: chose", decision.action_type.value, "; film confirmed.")
    snapshot = pickle.dumps(game)
    game.execute(next(a for a in game.playable_actions if a.action_type == T.CONFIRM_TRADE))
    assert tuple(get_player_freqdeck(game.state, actor)) == (0, 0, 6, 0, 0)
    decision = game.state.current_player().decide(game, game.playable_actions)
    print(
        "  Six sheep after deal: chose",
        decision.action_type.value,
        decision.value,
        "; film eventually ported two sheep for ore after another offer.",
    )
    return snapshot


def world_continuation(task):
    (snapshot, recorded, preferred, inland), seed = task
    wins = []
    for node in (recorded, preferred, inland):
        game = pickle.loads(snapshot)
        actor = game.state.current_color()
        random.Random(seed).shuffle(game.state.development_listdeck)
        game.random = game.state.random = random.Random(seed + 1000000)
        game.execute(
            next(
                a
                for a in game.playable_actions
                if a.action_type == T.BUILD_SETTLEMENT and a.value == node
            )
        )
        # Each branch lets the same policy choose its road and every subsequent move.
        winner = game.play()
        if winner is None:
            raise RuntimeError(f"Unfinished world final continuation for seed {seed}, node {node}")
        wins.append(int(winner == actor))
    return wins


def continuation(task):
    snapshot, seed = task
    wins = []
    for label in ("decline", "accept", "accept and port"):
        game = pickle.loads(snapshot)
        actor = game.state.current_color()
        # No development cards have been drawn. All initial resource holdings
        # follow from the public placements, rolls and one road purchase.
        random.Random(seed).shuffle(game.state.development_listdeck)
        game.random = game.state.random = random.Random(seed + 1000000)
        kind = T.CANCEL_TRADE if label == "decline" else T.CONFIRM_TRADE
        game.execute(next(a for a in game.playable_actions if a.action_type == kind))
        if label == "accept and port":
            trade = ("SHEEP", "SHEEP", None, None, "ORE")
            game.execute(
                next(
                    a
                    for a in game.playable_actions
                    if a.action_type == T.MARITIME_TRADE and a.value == trade
                )
            )
        winner = game.play()
        if winner is None:
            raise RuntimeError(f"Unfinished continuation for seed {seed}, {label}")
        wins.append(int(winner == actor))
    return wins


def report_comparisons(names, rows):
    """Paired 95% intervals, with a conservative bound for small discordant counts."""
    n = len(rows)
    for first, second in combinations(range(len(names)), 2):
        differences = [row[first] - row[second] for row in rows]
        mean = sum(differences) / n
        half_width = (
            1.96 * sqrt(sum((d - mean) ** 2 for d in differences) / (n * (n - 1)))
            if sum(d != 0 for d in differences) >= 20
            else sqrt(2 * log(40) / n)
        )
        print(
            f"  {names[first]} minus {names[second]}: {mean:+.1%} [{max(-1, mean - half_width):+.1%}, {min(1, mean + half_width):+.1%}]"
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--policy", default="v_11", help="Git revision; use working for the working tree"
    )
    parser.add_argument(
        "--continuations",
        type=int,
        default=0,
        help="paired continuations of the second-turn counteroffer (three games each)",
    )
    parser.add_argument(
        "--world-continuations",
        type=int,
        default=0,
        help="paired continuations for two coastal and one inland final pick",
    )
    parser.add_argument("--workers", type=int, default=3)
    args = parser.parse_args()
    with TemporaryDirectory() as temp:
        if args.policy == "working":
            from bots.player import BotPlayer
        else:
            export_policy(temp, args.policy, "exam_candidate")
            sys.path.insert(0, temp)
            BotPlayer = import_module("exam_candidate.player").BotPlayer
        for film in (WORLD, SHEEP):
            print(film.name)
            if film == WORLD:
                world_snapshot = run(film, BotPlayer)
            else:
                snapshot = run(film, BotPlayer)
        if args.world_continuations:
            with ProcessPoolExecutor(args.workers) as pool:
                rows = list(
                    pool.map(
                        world_continuation,
                        ((world_snapshot, 391000 + i) for i in range(args.world_continuations)),
                    )
                )
            print(
                "Champion seat wins (recorded 6/2, preferred 8/4, inland 9/3/11):",
                [sum(column) for column in zip(*rows)],
                "each out of",
                len(rows),
                "paired outcomes:",
                dict(Counter(map(tuple, rows))),
            )
            report_comparisons(("6/2", "8/4", "inland"), rows)
        if args.continuations:
            with ProcessPoolExecutor(args.workers) as pool:
                rows = list(
                    pool.map(continuation, ((snapshot, 289000 + i) for i in range(args.continuations)))
                )
            print(
                "Drew seat wins (decline, accept, accept and port):",
                [sum(column) for column in zip(*rows)],
                "each out of",
                len(rows),
            )
            report_comparisons(("decline", "accept", "accept and port"), rows)
