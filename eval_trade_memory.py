"""Test whether public replies predict each seat's next response on mixed tables."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import os
import sys
from tempfile import TemporaryDirectory

from catanatron import Color, Game
from catanatron.models.enums import ActionType as T
from card_memory import HandMemory
from eval_trade_styles import STYLES, styled_decision
from versions import export_policy


def audit(seed):
    from baseline.player import BotPlayer
    game = Game([BotPlayer(c) for c in Color], seed=seed)
    styles = {c: STYLES[(i+seed) % 4] for i,c in enumerate(game.state.colors)}
    memories = {c: HandMemory(game, c) for c in Color}
    counts = Counter()
    while not game.winning_color() and game.state.num_turns < 1000:
        player = game.state.current_player()
        actions = game.playable_actions
        action = styled_decision(styles[player.color], player, game, actions)
        accept = next((a for a in actions if a.action_type == T.ACCEPT_TRADE), None)
        if accept and sum(accept.value[:5]) <= sum(accept.value[5:10]):
            proposer = game.state.colors[game.state.current_turn_index]
            memory = memories[proposer]
            memory.read(game)
            estimates = {c: (3+w) / (6+w+u) for c,(w,u) in memory.trade_responses.items()
                         if c != proposer}
            personal = estimates[player.color]
            pooled = sum(estimates.values()) / len(estimates)
            actual = {T.ACCEPT_TRADE:1., T.COUNTER_TRADE:.35, T.REJECT_TRADE:0.}[action.action_type]
            counts["examples"] += 1
            counts["personal_error"] += (personal-actual)**2
            counts["pooled_error"] += (pooled-actual)**2
            counts[styles[player.color],"predicted"] += personal
            counts[styles[player.color],"actual"] += actual
            counts[styles[player.color],"examples"] += 1
        game.execute(action)
    if not game.winning_color():
        raise RuntimeError(f"Unfinished game {seed}")
    return counts


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--start", type=int, default=282000)
    p.add_argument("--boards", type=int, default=120)
    p.add_argument("--workers", type=int, default=4)
    args = p.parse_args()
    if min(args.boards, args.workers) < 1:
        p.error("boards and workers must be positive")
    if os.environ.get("PYTHONHASHSEED") != "0":
        os.execve(sys.executable, [sys.executable, *sys.argv], {**os.environ, "PYTHONHASHSEED":"0"})
    with TemporaryDirectory() as directory:
        export_policy(directory, "v_11", "baseline")
        sys.path.insert(0, directory)
        with ProcessPoolExecutor(args.workers) as pool:
            total = sum(pool.map(audit,range(args.start,args.start+args.boards)), Counter())
    print(total["examples"], "eligible ordinary-price replies, mean squared error pooled/personal",
          *(round(total[k]/total["examples"],4) for k in ("pooled_error","personal_error")))
    for style in STYLES:
        print(style, total[style,"examples"], "predicted/actual engagement",
              *(round(total[style,k]/total[style,"examples"],3) for k in ("predicted","actual")))
