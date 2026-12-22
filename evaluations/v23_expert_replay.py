"""Compare both Expert policies at recorded bot negotiation decisions.

One position at a time, discard alternatives after scoring and continue the
original replay. Outputs contain counts and move indices only, never hands.
"""

import argparse
import json
from collections import Counter
from itertools import combinations
from pathlib import Path

from catanatron import Color
from catanatron.game import is_valid_action
from catanatron.models.enums import RESOURCES
from catanatron.models.enums import ActionType as T
from catanatron.serialization import action_record_from_json
from catanatron.state_functions import get_player_freqdeck, player_key

from bots.v23 import TradeExpert
from browser.engine import Expert, restore
from evaluations.v23_trades import PURCHASES

NEGOTIATIONS = {
    T.OFFER_TRADE,
    T.ACCEPT_TRADE,
    T.REJECT_TRADE,
    T.COUNTER_TRADE,
    T.CONFIRM_TRADE,
    T.CANCEL_TRADE,
}


def perturb(game):
    """Keep public totals and pending obligations fixed for a hidden-input probe.

    The alternate allocation need not fit all earlier public evidence. Its
    purpose is to detect direct dependencies on the underlying simulator.
    """
    trial = game.copy()
    s = trial.state
    s.development_listdeck = list(reversed(s.development_listdeck))
    spares = {}
    for idx, c in enumerate(s.colors):
        if c == s.current_color():
            continue
        required = (0,) * 5
        if s.is_resolving_trade:
            if idx == s.current_turn_index:
                required = s.current_trade[:5]
            elif s.acceptees[idx]:
                required = s.current_trade[5:10]
            elif s.counteroffers[idx]:
                required = s.counteroffers[idx][5:10]
        spares[c] = [
            r
            for r, h, n in zip(
                RESOURCES, get_player_freqdeck(s, c), required, strict=True
            )
            if h > n
        ]
    for a, b in combinations(spares, 2):
        for x in spares[a]:
            for y in spares[b]:
                if x == y:
                    continue
                for c, give, take in [(a, x, y), (b, y, x)]:
                    key = player_key(s, c)
                    s.player_state[f"{key}_{give}_IN_HAND"] -= 1
                    s.player_state[f"{key}_{take}_IN_HAND"] += 1
                return trial, True
    return trial, False


def decide(policy, game, worlds):
    p = policy(game.state.current_color())
    p.budget = float("inf")
    p.worlds = worlds
    move = p.decide(game, game.playable_actions)
    if not is_valid_action(game.playable_actions, game.state, move):
        raise ValueError(f"Illegal {policy.__name__} decision")
    return move, p.last_search


def outcome(records, index):
    """Classify what actually followed the logged decision in this negotiation."""
    original = records[index].action
    for j in range(index, len(records)):
        a = records[j].action
        if j > index and a.action_type not in {
            T.ACCEPT_TRADE,
            T.REJECT_TRADE,
            T.COUNTER_TRADE,
            T.CONFIRM_TRADE,
        }:
            break
        if a.action_type == T.CONFIRM_TRADE:
            if original.color not in (a.color, a.value[-1]):
                return "other_partner"
            for event in records[j + 1 :]:
                if event.action.action_type == T.END_TURN:
                    break
                if event.action.action_type in PURCHASES:
                    return "purchase_later_same_turn"
            return "no_purchase_same_turn"
    return "no_deal"


def audit(doc, worlds, candidate=TradeExpert):
    game = restore(doc, "0")
    records = list(map(action_record_from_json, doc["head"]["action_records"]))
    counts = Counter()
    changes = []
    for index, record in enumerate(records):
        a = record.action
        if a.color != Color.RED and a.action_type in NEGOTIATIONS:
            if game.state.current_color() != a.color:
                raise ValueError(f"Unexpected actor on move {index + 1}")
            counts[a.action_type.name] += 1
            alternate, swapped = perturb(game)
            counts["hand_swaps"] += swapped
            counts["deck_changes"] += (
                alternate.state.development_listdeck != game.state.development_listdeck
            )
            moves = []
            for policy in Expert, candidate:
                result = decide(policy, game, worlds)
                if result != decide(policy, alternate, worlds):
                    raise ValueError(
                        f"{policy.__name__} sensitive to hidden inputs on move {index + 1}"
                    )
                moves.append(result[0])
                counts[policy.__name__ + "_searches"] += bool(result[1])
            if moves[0] != moves[1]:
                changes.append(
                    {
                        "move": index + 1,
                        "baseline": moves[0].action_type.name,
                        "trial": moves[1].action_type.name,
                        "baseline_matches_log": moves[0] == a,
                        "trial_matches_log": moves[1] == a,
                        "observed": outcome(records, index),
                    }
                )
        game.execute(a, validate_action=False, action_record=record)
    if not game.winning_color():
        raise ValueError("Expected a finished game")
    return {"counts": counts, "changes": changes}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("saves", nargs="+", type=Path)
    parser.add_argument(
        "--worlds",
        type=int,
        default=2,
        help="Fixed paired worlds for active offers, no time cutoff",
    )
    parser.add_argument(
        "--adaptive", action="store_true", help="Compare V24 to published Expert"
    )
    args = parser.parse_args()
    candidate = TradeExpert
    if args.adaptive:
        from bots.v24 import AdaptiveExpert

        candidate = AdaptiveExpert
    if args.worlds < 2:
        parser.error("Use at least two worlds")
    seen = set()
    for i, path in enumerate(args.saves, 1):
        doc = json.loads(path.read_text())
        key = doc["base"]["game"]["id"]
        if key in seen:
            parser.error("Duplicate game")
        seen.add(key)
        print(
            json.dumps(
                {"game": i, "worlds": args.worlds, **audit(doc, args.worlds, candidate)}
            ),
            flush=True,
        )


if __name__ == "__main__":
    main()
