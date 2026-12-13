"""Compare the first changed purchase per fresh board against frozen v_17."""
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict
import json
import os
import sys
from tempfile import TemporaryDirectory

from catanatron import Color, Game
from catanatron.game import TURNS_LIMIT
from eval_midgame_corpus import stable_seed
from experiments.midgame_world import branch_wins
from route_candidate import BotPlayer as Challenger, compare
from versions import export_policy


def audit(seed):
    from route_reference.player import BotPlayer
    game = Game([BotPlayer(c) for c in Color], seed=seed)
    while not game.winning_color() and game.state.num_turns < TURNS_LIMIT:
        actor = game.state.current_player()
        old = actor.decide(game, game.playable_actions)
        if old.action_type.name in ("BUILD_ROAD", "BUILD_SETTLEMENT", "BUILD_CITY", "BUY_DEVELOPMENT_CARD"):
            probe = Challenger(actor.color)
            # Rebuild the observation history independently on the same board.
            observed = []
            def inspect(*inputs):
                observed.append(inputs)
                return Challenger.select_move(*inputs)
            probe.select_move = inspect
            new = probe.decide(game, game.playable_actions)
            if new != old:
                color, hand, board, actions, offered, table = observed[0]
                plans = compare(color, hand, board, actions, table, old)
                if new not in plans or old not in plans or plans[new].score + 3 >= plans[old].score:
                    raise RuntimeError(f"Unexplained divergence on {seed}")
                move = len(game.state.action_records) + 1
                counters = Counter(tuple(branch_wins(game, [old, new],
                    stable_seed("route-study", seed, move, i), policy_cls=BotPlayer)) for i in range(8))
                return dict(seed=seed, move=move, actor=color.name, points=table.own_points, hand=hand,
                            old=old.action_type.name, new=new.action_type.name,
                            before=asdict(plans[old]), after=asdict(plans[new]),
                            both=counters[1, 1], lost=counters[1, 0], gained=counters[0, 1])
        game.execute(old)
    if not game.winning_color():
        raise RuntimeError(f"Unfinished board {seed}")


if __name__ == "__main__":
    if os.environ.get("PYTHONHASHSEED") != "0":
        os.execve(sys.executable, [sys.executable, *sys.argv], {**os.environ, "PYTHONHASHSEED": "0"})
    with TemporaryDirectory() as root:
        export_policy(root, "v_17", "route_reference")
        sys.path.insert(0, root)
        with ProcessPoolExecutor(3) as pool:
            for row in pool.map(audit, range(951000, 951060)):
                if row:
                    print(json.dumps(row), flush=True)
