"""Track v_17 negotiation outcomes and skipped, immediately actionable offers."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import os
from random import Random
import sys
from tempfile import TemporaryDirectory

from catanatron import Color, Game
from catanatron.game import TURNS_LIMIT
from catanatron.models.enums import ActionRecord, ActionType as T
from eval_trade_styles import STYLES, styled_decision
from versions import export_policy


POINTS = {T.BUILD_CITY, T.BUILD_SETTLEMENT}
PURCHASES = POINTS | {T.BUILD_ROAD, T.BUY_DEVELOPMENT_CARD}


def available(actions):
    return {a.action_type for a in actions} & PURCHASES


def immediate(game, deal):
    trial = game.copy()
    trial.execute(deal)
    return available(trial.playable_actions)


def replay(current, first, seed, policy, styles):
    """Retain the actual hidden allocation so every binding counter remains feasible."""
    trial = current.copy()
    trial.state.players = [policy(c) for c in trial.state.colors]
    trial.random = trial.state.random = Random(seed)
    dice = Random(seed ^ 0x1245)
    move = first
    while trial.state.num_turns < TURNS_LIMIT:
        record = (ActionRecord(move, (dice.randint(1, 6), dice.randint(1, 6)))
                  if move.action_type == T.ROLL else None)
        trial.execute(move, action_record=record)
        winner = trial.winning_color()
        if winner is not None:
            return int(winner == first.color)
        actor = trial.state.current_player()
        move = styled_decision(styles[actor.color], actor, trial, trial.playable_actions)
    raise RuntimeError("Unfinished trade continuation")


def audit(task):
    from negotiation_reference.player import BotPlayer

    seed, mixed, worlds = task
    game = Game([BotPlayer(c) for c in Color], seed=seed)
    styles = {c: STYLES[(seed + i) % len(STYLES)] if mixed else "normal"
              for i, c in enumerate(game.state.colors)}
    totals = Counter()
    examples = []
    active = None
    follow = []

    def choose(player, current, legal):
        nonlocal active
        move = styled_decision(styles[player.color], player, current, legal)
        kind = move.action_type
        if kind == T.OFFER_TRADE:
            if active is not None:
                raise RuntimeError("Overlapping offers")
            totals["offers"] += 1
            active = dict(before=available(legal), responses={}, affordable=False,
                          index=len(current.state.action_records) + 1)
        elif kind in (T.ACCEPT_TRADE, T.REJECT_TRADE, T.COUNTER_TRADE):
            totals[kind.name] += 1
            active["responses"][player.color] = kind
            active["affordable"] |= any(a.action_type == T.ACCEPT_TRADE for a in legal)
            if len(active["responses"]) == 3:
                totals["payable_original"] += active["affordable"]
                kinds = set(active["responses"].values())
                totals["with_counter"] += T.COUNTER_TRADE in kinds
                totals["with_accept"] += T.ACCEPT_TRADE in kinds
                if kinds == {T.REJECT_TRADE}:
                    totals["all_rejected"] += 1
                    active = None
        elif kind in (T.CONFIRM_TRADE, T.CANCEL_TRADE):
            deals = [a for a in legal if a.action_type == T.CONFIRM_TRADE]
            totals["payable_reply"] += bool(deals)
            if kind == T.CONFIRM_TRADE:
                counter = active["responses"][move.value[-1]] == T.COUNTER_TRADE
                totals["confirmed_counter" if counter else "confirmed_original"] += 1
                opened = immediate(current, move) - active["before"]
                totals["new_point_available"] += bool(opened & POINTS)
                follow.append([player.color, opened, False, False, False])
            else:
                totals["cancelled"] += 1
                totals["cancelled_payable"] += bool(deals)
                for deal in deals:
                    new = (immediate(current, deal) - active["before"]) & POINTS
                    if new:
                        totals["skipped_point"] += 1
                        pairs = Counter()
                        for i in range(worlds):
                            key = (seed << 48) + (active["index"] << 32) + i
                            pairs[tuple(replay(current, action, key, BotPlayer, styles)
                                        for action in (move, deal))] += 1
                        examples.append((seed, active["index"], player.color.name,
                                         deal.value[-1].name, sorted(t.name for t in new),
                                         pairs[1, 1], pairs[1, 0], pairs[0, 1], pairs[0, 0]))
                        follow.append([player.color, new, True, False, False])
                        break
            active = None
        elif kind == T.END_TURN:
            follow.clear()
        elif kind in PURCHASES:
            for row in follow:
                actor, opened, skipped, purchased, converted = row
                if actor != player.color:
                    raise RuntimeError("Unexpected off-turn purchase")
                if not skipped and not purchased:
                    totals["followed_purchase"] += 1
                    row[3] = True
                if not converted and kind in POINTS & opened:
                    totals["skipped_recovered" if skipped else "followed_new_point"] += 1
                    row[4] = True
        return move

    if game.play(decide_fn=choose) is None:
        raise RuntimeError(f"No winner on {seed}")
    if active or totals["offers"] != sum(totals[k] for k in (
            "confirmed_original", "confirmed_counter", "cancelled", "all_rejected")):
        raise RuntimeError(f"Unresolved negotiations on {seed}")
    if totals["offers"] * 3 != sum(totals[k.name] for k in (
            T.ACCEPT_TRADE, T.REJECT_TRADE, T.COUNTER_TRADE)):
        raise RuntimeError(f"Missing responses on {seed}")
    return totals, examples


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start", type=int, default=938000)
    parser.add_argument("--boards", type=int, default=40)
    parser.add_argument("--workers", type=int, choices=[1, 2], default=2)
    parser.add_argument("--worlds", type=int, default=0, help="Paired continuations per skipped point")
    args = parser.parse_args()
    if args.boards < 1 or args.worlds < 0:
        parser.error("Require positive boards and nonnegative worlds")
    if os.environ.get("PYTHONHASHSEED") != "0":
        os.execve(sys.executable, [sys.executable, *sys.argv], {**os.environ, "PYTHONHASHSEED": "0"})
    with TemporaryDirectory() as directory:
        export_policy(directory, "v_17", "negotiation_reference")
        sys.path.insert(0, directory)
        with ProcessPoolExecutor(args.workers) as pool:
            for mixed in (False, True):
                total = Counter()
                examples = []
                for counts, cases in pool.map(audit, ((s, mixed, args.worlds) for s in range(
                        args.start, args.start + args.boards))):
                    total.update(counts)
                    examples.extend(cases)
                print("mixed" if mixed else "normal", args.boards, dict(sorted(total.items())),
                      "examples (seed, offer, proposer, partner, opened, both, cancel only, confirm only, neither)",
                      examples, flush=True)
