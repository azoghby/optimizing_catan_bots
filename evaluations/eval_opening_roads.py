"""Compare the expansion sites still reachable through a first road after the snake draft."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from itertools import repeat
import random
import sys
from tempfile import TemporaryDirectory

from catanatron import Color, Game
from bots.player import BotPlayer
from versions import export_policy


def surviving_options(game, road, tip):
    branch = game.copy()
    branch.random = branch.state.random = random.Random()
    branch.random.setstate(game.random.getstate())
    color = road.color
    branch.state.players = [type(p)(p.color) for p in game.state.players]
    branch.execute(road)
    while branch.state.is_initial_build_phase:
        branch.play_tick()
    board = branch.state.board
    if tip in board.buildings and board.buildings[tip][0] != color:
        return set(), False
    possible = set()
    already_reachable = set(board.buildable_node_ids(color))
    for edge in board.buildable_edges(color):
        if tip not in edge:
            continue
        target = next(node for node in edge if node != tip)
        if target in board.board_buildable_ids and target not in already_reachable:
            possible.add(target)
    ports = set().union(*board.map.port_nodes.values())
    return possible, bool(possible & ports)


def compare(seed, first):
    from frozen.player import BotPlayer as Frozen

    game = Game([Frozen(c) for c in Color], seed=seed)
    pick = (seed - first) % 4
    for _ in range(2 * pick + 1):
        game.play_tick()
    actor = game.state.current_player()
    settlement = game.state.action_records[-1].action.value
    old = actor.decide(game, game.playable_actions)
    new = BotPlayer(actor.color).decide(game, game.playable_actions)
    counts = Counter(boards=1, changed=int(old != new))
    old_sites, old_port = surviving_options(game, old, next(n for n in old.value if n != settlement))
    new_sites, new_port = (old_sites, old_port) if old == new else surviving_options(
        game, new, next(n for n in new.value if n != settlement))
    counts.update(old_open=bool(old_sites), new_open=bool(new_sites),
                  gained=bool(new_sites) and not old_sites, lost=bool(old_sites) and not new_sites,
                  old_port=old_port, new_port=new_port)
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", default="v_13")
    parser.add_argument("--start", type=int, default=492000)
    parser.add_argument("--boards", type=int, default=160)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    if args.boards < 1 or args.workers < 1:
        parser.error("boards and workers must be positive")
    with TemporaryDirectory() as temp:
        export_policy(temp, args.reference, "frozen")
        sys.path.insert(0, temp)
        with ProcessPoolExecutor(args.workers) as pool:
            rows = pool.map(compare, range(args.start, args.start + args.boards), repeat(args.start))
            counts = sum(rows, Counter())
        sys.path.remove(temp)
    for key in ("boards", "changed", "old_open", "new_open", "gained", "lost", "old_port", "new_port"):
        print(key, counts[key])


if __name__ == "__main__":
    main()
