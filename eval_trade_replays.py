"""Replay natural v_10 offers that v_11 would replace with a development purchase."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import os
import random
import sys
from tempfile import TemporaryDirectory

from catanatron import Color, Game
from catanatron.models.enums import ActionType as T
from catanatron.state_functions import get_player_freqdeck
from eval_trade_styles import styled_decision
from versions import export_policy


def branch(game, first, seed, styles):
    from buyer.player import BotPlayer
    from seller.player import BotPlayer as Rival
    trial = game.copy()
    trial.random = trial.state.random = random.Random(seed)
    actor = first.color
    trial.state.players = [(BotPlayer if c == actor else Rival)(c) for c in trial.state.colors]
    start = len(trial.state.action_records)
    trial.execute(first)
    winner = trial.play(decide_fn=lambda p, g, a: styled_decision(styles[p.color], p, g, a))
    if winner is None:
        raise RuntimeError(f"Unfinished continuation {game.seed} / {seed}")
    closed = False
    for record in trial.state.action_records[start:]:
        if record.action.action_type == T.END_TURN:
            break
        if record.action.action_type == T.CONFIRM_TRADE:
            closed = True
    return int(winner == actor), int(closed)


def funds_city(game, offer):
    """Can the unchanged original terms directly complete a buildable city?"""
    hand = get_player_freqdeck(game.state, offer.color)
    after = tuple(h - give + receive for h, give, receive in zip(hand, offer.value[:5], offer.value[5:10]))
    buildings = [kind for color, kind in game.state.board.buildings.values() if color == offer.color]
    return ("SETTLEMENT" in buildings and buildings.count("CITY") < 4
            and after[3] >= 2 and after[4] >= 3 and (hand[3] < 2 or hand[4] < 3))


def audit(task):
    from buyer.player import BotPlayer
    from seller.player import BotPlayer as Rival
    board, repetitions, city_only = task
    game = Game([Rival(c) for c in Color], seed=board)
    observers = {c: BotPlayer(c) for c in Color}
    while not game.winning_color() and game.state.num_turns < 1000:
        player = game.state.current_player()
        offer = player.decide(game, game.playable_actions)
        if offer.action_type == T.OFFER_TRADE and any(
                a.action_type == T.BUY_DEVELOPMENT_CARD for a in game.playable_actions):
            buy = observers[player.color].decide(game, game.playable_actions)
            if buy.action_type == T.BUY_DEVELOPMENT_CARD:
                buys_city = funds_city(game, offer)
                if buys_city or not city_only:
                    break
        game.execute(offer)
    else:
        return {}
    rivals = [c for c in game.state.colors if c != player.color]
    result = {}
    for mode in ("normal", "mixed"):
        styles = dict.fromkeys(Color, "normal")
        if mode == "mixed":
            rotated = ("premium", "reluctant", "cautious") * 2
            styles.update(zip(rivals, rotated[board % 3:]))
        counts = Counter()
        for rep in range(repetitions):
            seed = 1000003 * board + rep
            offered, closed = branch(game, offer, seed, styles)
            bought, _ = branch(game, buy, seed, styles)
            counts.update(pairs=1, offer=offered, buy=bought, closed=closed)
        result[mode] = counts
    return board, buys_city, result


def report(rows, label):
    rng = random.Random(14001)
    for mode in ("normal", "mixed"):
        samples = [row[2][mode] for row in rows]
        if not samples:
            continue
        total = sum(samples, Counter())
        differences = [(c["offer"] - c["buy"]) / c["pairs"] for c in samples]
        boot = sorted(sum(rng.choices(differences, k=len(rows))) / len(rows) for _ in range(4000))
        print(label, mode, "positions", len(rows), dict(total), "offer minus buy 95%",
              tuple(round(100*boot[i], 1) for i in (99,3899)), flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--start", type=int, default=280000)
    p.add_argument("--boards", type=int, default=160)
    p.add_argument("--repetitions", type=int, default=3)
    p.add_argument("--city-only", action="store_true", help="look for the first disagreement directly funding a city on each board")
    p.add_argument("--workers", type=int, default=4)
    args = p.parse_args()
    if min(args.boards, args.workers, args.repetitions) < 1:
        p.error("boards, workers and repetitions must be positive")
    if os.environ.get("PYTHONHASHSEED") != "0":
        os.execve(sys.executable, [sys.executable, *sys.argv], {**os.environ, "PYTHONHASHSEED":"0"})
    with TemporaryDirectory() as directory:
        export_policy(directory, "v_10", "seller")
        export_policy(directory, "v_11", "buyer")
        sys.path.insert(0, directory)
        with ProcessPoolExecutor(args.workers) as pool:
            rows = [r for r in pool.map(audit, ((s,args.repetitions,args.city_only) for s in
                        range(args.start,args.start+args.boards))) if r]
    if not rows:
        print("No matching positions on", args.boards, "boards")
    else:
        report(rows, "funds city" if args.city_only else "all")
        if not args.city_only:
            report([r for r in rows if r[1]], "funds city")
            report([r for r in rows if not r[1]], "other")
