"""Offline paired review of completed private saves. Emit only public choices and outcomes."""

import argparse
import json
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from pathlib import Path
from random import Random

from catanatron import Color
from catanatron.game import TURNS_LIMIT, is_valid_action
from catanatron.models.enums import ActionRecord
from catanatron.models.enums import ActionType as T
from catanatron.serialization import (
    action_record_from_json,
    action_to_json,
    state_from_json,
    state_to_json,
)
from catanatron.state_functions import get_visible_victory_points

from bots.v21 import V21, immediate
from browser.engine import Normal, restore

from .v21_learn import context

TRADE = {
    T.CONFIRM_TRADE,
    T.ACCEPT_TRADE,
    T.COUNTER_TRADE,
    T.OFFER_TRADE,
    T.REJECT_TRADE,
    T.CANCEL_TRADE,
}
BUILD = {
    T.BUILD_SETTLEMENT,
    T.BUILD_ROAD,
    T.BUILD_CITY,
    T.BUY_DEVELOPMENT_CARD,
    T.MARITIME_TRADE,
    T.END_TURN,
}


def alternative(game, chosen):
    legal = game.playable_actions
    policy = V21(chosen.color)
    other = policy.decide(game, legal)
    if other != chosen:
        return other, "v21"
    # Older saves may predate a shipped change. In that case the recorded
    # action can match V21 and the alternative is today's Normal policy.
    live = Normal(chosen.color).decide(game, legal)
    if live != chosen:
        return live, "live"
    if chosen.action_type in TRADE:
        fallback = (T.REJECT_TRADE, T.CANCEL_TRADE, T.END_TURN, T.ACCEPT_TRADE)
    elif chosen.action_type == T.MOVE_ROBBER:
        rivals = [a for a in legal if a.value[1] and a.value[1] != chosen.value[1]]
        if rivals:
            return max(
                rivals, key=lambda a: get_visible_victory_points(game.state, a.value[1])
            ), "other victim"
        return None, None
    else:
        fallback = (
            T.BUILD_CITY,
            T.BUILD_SETTLEMENT,
            T.BUY_DEVELOPMENT_CARD,
            T.END_TURN,
        )
    return next(
        (
            a
            for kind in fallback
            for a in legal
            if a.action_type == kind and kind != chosen.action_type
        ),
        None,
    ), "legal alternative"


def screen(doc, limit=5, moves=()):
    if restore(doc).winning_color() is None:
        raise ValueError("Review requires a completed offline save")
    game = restore(doc, "0")
    rows = []
    for number, raw in enumerate(doc["head"]["action_records"], 1):
        record = action_record_from_json(raw)
        a = record.action
        if a.action_type == T.BUY_DEVELOPMENT_CARD:
            a = a._replace(value=None)
        s = game.state
        if (
            a.color != Color.RED
            and not s.is_initial_build_phase
            and (not moves or number in moves)
            and a.action_type in TRADE | BUILD | {T.MOVE_ROBBER}
            and is_valid_action(game.playable_actions, s, a)
        ):
            other, reason = alternative(game, a)
            if other and is_valid_action(game.playable_actions, s, other):
                category = (
                    "trade"
                    if a.action_type in TRADE
                    else "robber"
                    if a.action_type == T.MOVE_ROBBER
                    else "build"
                )
                win = immediate(game, [other]) is not None
                urgency = max(get_visible_victory_points(s, c) for c in s.colors)
                priority = (win, reason in ("v21", "live"), urgency, number)
                rows.append((priority, number, category, a, other, reason))
        game.execute(record.action, validate_action=False, action_record=record)
    selected = []
    for row in sorted(rows, reverse=True):
        if moves or not any(x[2] == row[2] for x in selected):
            selected.append(row)
    if not moves:
        selected.extend(
            row for row in sorted(rows, reverse=True) if row not in selected
        )
    for _, number, category, a, other, reason in selected[
        : len(moves) if moves else limit
    ]:
        before = restore(doc, str(number - 1))
        yield number, category, a, other, reason, state_to_json(before)


def recorded_reply(records, n):
    """Keep public replies through the human confirmation, never future dice or draws."""
    line = []
    for raw in records[n:]:
        a = action_record_from_json(raw).action
        if a.action_type not in (
            T.REJECT_TRADE,
            T.COUNTER_TRADE,
            T.ACCEPT_TRADE,
            T.CONFIRM_TRADE,
        ):
            break
        line.append(a)
        if a.action_type == T.CONFIRM_TRADE:
            return tuple(line) if a.color == Color.RED else ()
    return ()


def continuation(data, first, seed, replies=()):
    game = state_from_json(data, [Normal(c) for c in Color])
    game.random = game.state.random = Random(seed)
    dice = Random(seed ^ 0x21)
    move = first
    while game.state.num_turns < TURNS_LIMIT:
        roll = (
            ActionRecord(move, (dice.randint(1, 6), dice.randint(1, 6)))
            if move.action_type == T.ROLL
            else None
        )
        game.execute(move, action_record=roll)
        if game.winning_color():
            return game.winning_color()
        if (
            replies
            and replies[0].color == game.state.current_color()
            and is_valid_action(game.playable_actions, game.state, replies[0])
        ):
            move, replies = replies[0], replies[1:]
        else:
            replies = ()
            move = game.state.current_player().decide(game, game.playable_actions)
    raise RuntimeError("Unfinished continuation")


def pair(task):
    data, a, b, seed, replies = task
    return tuple(continuation(data, move, seed, replies).value for move in (a, b))


def review(doc, pool, worlds, limit=5, moves=(), follow=False):
    key = sha256(doc["head"]["game"]["id"].encode()).hexdigest()[:16]
    winner = restore(doc).winning_color().value
    for n, category, a, b, reason, data in screen(doc, limit, moves):
        seeds = (
            int(sha256(f"{key}/{n}/{i}".encode()).hexdigest()[:16], 16)
            for i in range(worlds)
        )
        replies = (
            recorded_reply(doc["head"]["action_records"], n)
            if follow
            and a.action_type in (T.ACCEPT_TRADE, T.COUNTER_TRADE, T.REJECT_TRADE)
            else ()
        )
        results = list(pool.map(pair, ((data, a, b, seed, replies) for seed in seeds)))
        actor = a.color.value
        label = None
        if reason == "v21":
            root = restore(doc, str(n - 1))
            if Normal(a.color).decide(root, root.playable_actions) == a:
                label = context(root, a, b)
        elif reason == "live":
            label = context(restore(doc, str(n - 1)), b, a)
        yield {
            "game": key,
            "context": label,
            "move": n,
            "followed_offer": bool(replies),
            "category": category,
            "reason": reason,
            "recorded": action_to_json(a),
            "alternative": action_to_json(b),
            "worlds": worlds,
            "gained": sum(x != actor and y == actor for x, y in results),
            "lost": sum(x == actor and y != actor for x, y in results),
            "recorded_winner": winner,
            "before": dict(Counter(x for x, _ in results)),
            "after": dict(Counter(y for _, y in results)),
        }


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("saves", type=Path, nargs="+")
    ap.add_argument("--worlds", type=int, default=16)
    ap.add_argument("--limit", type=int, default=5)
    ap.add_argument("--moves", nargs="+", type=int, help="One-based move numbers")
    ap.add_argument(
        "--follow-offer",
        action="store_true",
        help="Replay legal public replies through Red’s confirmation",
    )
    ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args()
    if min(args.worlds, args.limit, args.workers) < 1:
        ap.error("Use positive counts")
    with ProcessPoolExecutor(args.workers) as pool:
        for path in args.saves:
            for row in review(
                json.loads(path.read_text()),
                pool,
                args.worlds,
                args.limit,
                args.moves,
                args.follow_offer,
            ):
                print(json.dumps(row), flush=True)
