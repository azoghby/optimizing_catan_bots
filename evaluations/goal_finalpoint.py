"""OpenHex experiment: keep a city available as the tenth point after a road capture."""

from itertools import combinations_with_replacement

from catanatron.game import is_valid_action
from catanatron.models.enums import Action, ActionType as T
from catanatron.state_functions import (
    get_actual_victory_points, get_player_freqdeck, player_num_resource_cards,
)

from bots.endgame import rates
from bots.practice import Expert
from bots.turn_search import fund
from bots.v20_5 import PlanningBoard
from bots.v20_negotiation import possible


def capture(board, color, limit, budget=1200):
    """Shortest legal capture, preferring a longer chain at the same cost."""
    queue = [(PlanningBoard.snapshot(board), ())]
    for length in range(1, limit + 1):
        seen = set()
        following = []
        best = None
        for pos, path in queue:
            for edge in sorted(pos.buildable_edges(color)):
                steps = path + (edge,)
                key = frozenset(steps)
                if key in seen:
                    continue
                if not budget:
                    return best
                budget -= 1
                seen.add(key)
                trial = pos.copy()
                trial.build_road(color, edge)
                if trial.road_color == color:
                    candidate = (trial.road_length, steps)
                    best = max(best, candidate) if best else candidate
                elif length < limit and not best:
                    following.append((trial, steps))
        if best:
            return best
        queue = following


def exchanged(hand, terms):
    return tuple(h - p + r for h, p, r in zip(hand, terms[:5], terms[5:10]))


def finish_offer(game, hero, hand, cost, payment, memory):
    """Ask once for a feasible exchange that funds both purchases."""
    state = game.state
    if not memory or not memory.matches(game):
        return
    for record in reversed(state.action_records):
        if record.action.action_type == T.ROLL:
            break
        if record.action.color == hero and record.action.action_type == T.OFFER_TRADE:
            return
    sizes = {c: player_num_resource_cards(state, c) for c in state.colors}
    samples = memory.posterior(hand, sizes, True)[2]
    spare = [i for i, (h, n) in enumerate(zip(hand, cost)) if h > n]
    for size in (1, 2):
        offers = []
        for pair in combinations_with_replacement(spare, size):
            give = tuple(pair.count(i) for i in range(5))
            if any(h - p < n for h, p, n in zip(hand, give, cost) if p):
                continue
            choices = [i for i in range(5) if not give[i]]
            for bundle in combinations_with_replacement(choices, size):
                ask = tuple(bundle.count(i) for i in range(5))
                terms = give + ask
                if not possible(state, hero, hand, ask) or not payment(cost, exchanged(hand, terms)):
                    continue
                for worlds in samples.values():
                    # Reward suppliers with spare copies who lack our payment.
                    scores = [1 + sum(1 / (1 + w[i]) for i in pair)
                              + .1 * sum(w[i] - ask[i] for i in bundle)
                              for w in worlds if all(n <= h for n, h in zip(ask, w))]
                    if scores and 2 * len(scores) >= len(worlds):
                        offers.append((sum(scores) / len(worlds), terms))
        if offers:
            return Action(hero, T.OFFER_TRADE, max(offers)[1])


def city_and_road(game, actions, move, memory):
    state, color = game.state, move.color
    gap = game.vps_to_win - get_actual_victory_points(state, color)
    if gap not in (2, 3):
        return
    kinds = {a.action_type for a in actions}
    if not kinds.intersection((T.END_TURN, T.CONFIRM_TRADE)):
        return
    board = state.board
    if board.road_color in (None, color) or state.free_roads_available:
        return
    buildings = list(board.buildings.values())
    if gap == 3 and ((color, "SETTLEMENT") not in buildings or buildings.count((color, "CITY")) >= 4):
        return
    # Also recognize the same trade after the first upgrade has been paid.
    boxed_in = (not state.development_listdeck and not board.buildable_node_ids(color)
                and buildings.count((color, "CITY")) == 5 - gap
                and buildings.count((color, "SETTLEMENT")) == gap - 1)
    if gap == 2 and not boxed_in:
        return
    hand = tuple(get_player_freqdeck(state, color))
    used = sum(c == color for c in board.roads.values()) // 2
    lower = max(1, board.road_length + 1 - used)
    confirmations = [(a, exchanged(hand, a.value)) for a in actions
                     if a.action_type == T.CONFIRM_TRADE]
    size = max((sum(h) for _, h in confirmations), default=sum(hand))
    upper = min(4, 15 - used, size // 2)
    if upper < lower:
        return
    ratios = rates(board, color)

    def payment(cost, held):
        return fund(cost, held, state.resource_freqdeck, ratios, (0,) * 5)

    city = (0, 2, 3) if gap == 3 else (0, 0, 0)
    # Don't search hundreds of road layouts for ordinary small hands.
    for limit in range(upper, lower - 1, -1):
        cost = (limit, limit, *city)
        if confirmations:
            if any(payment(cost, held) for _, held in confirmations):
                break
        elif boxed_in:
            missing = sum(max(0, n - h) for n, h in zip(cost, hand))
            imports = sum(max(0, h - n) // r for h, n, r in zip(hand, cost, ratios))
            if missing - imports <= 2 or (gap == 3 and payment((limit, limit, 0, 0, 0), hand)):
                break
        elif payment(cost, hand):
            break
    else:
        return
    result = capture(board, color, limit)
    if not result:
        return
    _, path = result
    length = len(path)
    cost = (length, length, *city)
    if confirmations:
        return next((a for a, held in confirmations if payment(cost, held)), None)
    paid = payment(cost, hand)
    if not paid:
        # Avoid replacing other moves outside the specific dead end: two
        # upgrades left, no open sites, no additional development cards.
        if not boxed_in:
            return
        offer = finish_offer(game, color, hand, cost, payment, memory)
        if offer and is_valid_action(actions, state, offer):
            return offer
        if gap == 2:
            return
        # Take two points from a rival, leaving a city as our final point.
        # When carrying excess cards, spend bulky 4:1 piles first to keep
        # the port currency and reduce the risk of discarding on a seven.
        preserve = None
        if sum(hand) - 2 * length > state.discard_limit:
            preserve = min(range(5), key=ratios.__getitem__)
        paid = fund((length, length, 0, 0, 0), hand, state.resource_freqdeck,
                    ratios, (0,) * 5, preserve=preserve)
        if not paid:
            return
    target = (Action(color, T.MARITIME_TRADE, paid[2]) if paid[2]
              else Action(color, T.BUILD_ROAD, path[0]))
    return target if target in actions else None


class Candidate(Expert):
    def decide(self, game, playable_actions):
        move = super().decide(game, playable_actions)
        if move.action_type not in (
            T.BUILD_ROAD, T.MARITIME_TRADE, T.BUILD_CITY, T.OFFER_TRADE,
            T.END_TURN, T.CONFIRM_TRADE, T.CANCEL_TRADE,
        ):
            return move
        return city_and_road(game, playable_actions, move, getattr(self, "_hand_memory", None)) or move
