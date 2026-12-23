"""Pay two for one only when the second copy buys meaningful progress."""

from catanatron.game import is_valid_action
from catanatron.models.enums import Action, ActionType as T
from catanatron.state_functions import get_actual_victory_points, get_player_freqdeck

from bots.endgame import rates
from bots.land_strategy import DEVELOPMENT
from bots.practice import Expert
from bots.trade_policy import PublicSeat
from bots.v23 import exchange, routes, shortage


def reprice(game, actions, move):
    """Screen speculative identical pairs in opening bids and off-turn accepts."""
    state, hero = game.state, move.color
    incoming = move.action_type == T.ACCEPT_TRADE
    if not incoming and move.action_type != T.OFFER_TRADE:
        return move
    give, get = move.value[:5], move.value[5:10]
    if incoming:
        give, get = get, give
    if sum(give) != 2 or max(give) != 2 or sum(get) != 1:
        return move
    points = get_actual_victory_points(state, hero)
    if len(state.colors) != 4 or game.vps_to_win != 10 or points >= 8:
        return move
    hand = tuple(get_player_freqdeck(state, hero))
    if sum(hand) > state.discard_limit:
        return move  # Shrinking a large hand can prevent a costly discard.
    after = exchange(hand, give, get)
    prices = rates(state.board, hero)
    bank = state.resource_freqdeck
    seat = PublicSeat(hero, points, sum(hand), has_road=state.board.road_color == hero)
    deck = len(state.development_listdeck)
    costs = [c for c, *_ in routes(state.board, seat, deck, game.vps_to_win, cached=True)]
    if deck >= 2:
        costs.append(tuple(2 * n for n in DEVELOPMENT))
    for cost in costs:
        gap = shortage(after, cost, prices, bank)
        # Off-turn, allow one missing card until our next roll. On our turn
        # preserve even a redundant purchase to avoid losing a planned chain.
        if gap == 0 or (incoming and gap == 1 and shortage(hand, cost, prices, bank) > gap):
            return move
    if incoming:
        return next((a for a in actions if a.action_type == T.REJECT_TRADE), move)
    # Try an even price only on the first offer. Preserve any later concessions,
    # including after a declined offer, and keep the existing confirmation logic.
    for record in reversed(state.action_records):
        previous = record.action
        if previous.action_type in (T.ROLL, T.END_TURN):
            break
        if previous.color == hero and previous.action_type == T.OFFER_TRADE:
            return move
    bid = Action(hero, T.OFFER_TRADE, tuple(n // 2 for n in give) + tuple(get))
    return bid if is_valid_action(actions, state, bid) else move


class Candidate(Expert):
    def decide(self, game, playable_actions):
        return reprice(game, playable_actions, super().decide(game, playable_actions))


def pricing_report():
    """Offline diagnostic using completed replays, never invoked from play."""
    from collections import Counter
    import json
    from pathlib import Path

    from .goal_dependencies import audit
    from .hexbridge.replay import BUILD_COSTS

    counts = Counter()
    for path in Path(".local/ladder/ranked").glob("*.json"):
        replay = json.loads((Path(".local/openhex") / path.name).read_text())
        offers = {e["tradeId"]: e for e in replay["events"] if e["type"] == "tradeProposed"}
        for record in audit(replay):
            event = offers[record["trade"]]
            group = ("ours" if record["own_offer"] else "theirs",
                     "counter" if event.get("counterTo") is not None else "original")
            pay, receive = event["offering"], event["requesting"]
            if not record["own_offer"]:
                pay, receive = receive, pay
            counts[group, "deals"] += 1
            counts[group, "net"] += sum(receive.values()) - sum(pay.values())
            if (sum(pay.values()), sum(receive.values())) == (2, 1):
                price = "pair" if max(pay.values()) == 2 else "mixed"
                use = record["hero"][0]
                counts[group, price] += 1
                counts[group, price, "buy" if use in BUILD_COSTS else use] += 1
    for key in sorted(counts):
        print(*key, counts[key])


if __name__ == "__main__":
    pricing_report()
