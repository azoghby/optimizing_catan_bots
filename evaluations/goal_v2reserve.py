"""Sites experiment. Price exposure until the next chance to spend a hand."""
from collections import Counter
from functools import lru_cache
from math import comb

from catanatron import state_functions as sf
from catanatron.models.enums import ActionType as T

from bots.endgame import rates
from bots.land_strategy import CITY, DEVELOPMENT, SETTLEMENT
from bots.player import unseen_development
from bots.turn_search import fund
from bots.v23 import exchange
from .goal_opposition import history
from .goal_v2sites import Candidate as Sites
from .goal_v2threat import playable_count

ZERO = (0,) * 5


@lru_cache(maxsize=8192)
def discard_loss(cards, rolls, payouts):
    """Expected first discard before spending, with a fixed board and robber."""
    if not rolls:
        return 0.
    # A harmless seven leaves the current hand exposed to later rolls.
    seven = cards // 2 if cards > 7 else discard_loss(cards, rolls - 1, payouts)
    return (6 * seven + sum(weight * discard_loss(cards + count, rolls - 1, payouts)
                            for count, weight in payouts)) / 36


def payout_weights(board, hero):
    """One entry per payout size, weighted by dice combinations other than seven."""
    income = Counter()
    blocked = board.map.land_tiles[board.robber_coordinate]
    for node, (owner, kind) in board.buildings.items():
        if owner == hero:
            for tile in board.map.adjacent_tiles[node]:
                if tile.resource and tile != blocked:
                    income[tile.number] += 2 if kind == "CITY" else 1
    totals = Counter()
    for n in range(2, 13):
        if n != 7:
            totals[income[n]] += 6 - abs(7 - n)
    return tuple(sorted(totals.items()))


def exposure(state, hero):
    """Return a common waiting window for both sides of a proposed exchange."""
    order = state.colors
    start = state.current_turn_index
    distance = (order.index(hero) - start) % len(order) or len(order)
    payouts = payout_weights(state.board, hero)
    rivals = [order[(start + i) % len(order)] for i in range(distance)]
    slots = sum(playable_count(state, c, sf.get_dev_cards_in_hand(state, c))
                for c in rivals if c != hero)
    unseen = unseen_development(state, hero)
    pool = sum(unseen)
    probability = (1 - comb(pool - unseen[3], slots) / comb(pool, slots)
                   if 0 < slots <= pool else 0.)

    def risk(hand):
        # Holding a Monopoly does not imply it gets played against this stack.
        concentration = .5 * probability * max(0, max(hand) - 1)
        return discard_loss(sum(hand), distance, payouts) + concentration

    return risk


def projects(state, hero):
    """Immediate point or draw, with piece limits and legal settlement access."""
    buildings = [kind for c, kind in state.board.buildings.values() if c == hero]
    if "SETTLEMENT" in buildings and buildings.count("CITY") < 4:
        yield T.BUILD_CITY, CITY, 1.55
    if buildings.count("SETTLEMENT") < 5 and state.board.buildable_node_ids(hero):
        yield T.BUILD_SETTLEMENT, SETTLEMENT, 1.40
    if state.development_listdeck:
        yield T.BUY_DEVELOPMENT_CARD, DEVELOPMENT, .84


def purchase(state, hero, hand):
    """Only count purchases funded in full. Discount cards lost to the bank."""
    prices = rates(state.board, hero)
    best = (0., None, None)
    for kind, cost, value in projects(state, hero):
        payment = fund(cost, hand, state.resource_freqdeck, prices, ZERO)
        if payment:
            lost = sum(hand) - sum(payment[0]) - sum(cost)
            score = value - .12 * lost
            if score > best[0]:
                best = score, kind, payment[2]
    return best


def spend(board, actions, plan):
    _, build, trade = plan
    if trade:
        return next((a for a in actions if a.action_type == T.MARITIME_TRADE and a.value == trade), None)
    options = [a for a in actions if a.action_type == build]
    if build == T.BUY_DEVELOPMENT_CARD:
        return next(iter(options), None)
    return max(options, key=lambda a: sum(board.map.node_production[a.value].values()), default=None)


def reserve(game, actions, move):
    """Review only outgoing prices, off-turn replies and an unspent pass."""
    s, hero = game.state, move.color
    kind = move.action_type
    replying = kind in (T.ACCEPT_TRADE, T.COUNTER_TRADE)
    if (not replying and kind not in (T.OFFER_TRADE, T.END_TURN)
            or s.is_initial_build_phase or len(s.colors) != 4 or game.vps_to_win != 10
            or s.discard_limit != 7 or sf.get_actual_victory_points(s, hero) >= 8):
        return move
    own_turn = s.colors[s.current_turn_index] == hero
    if own_turn == replying or s.current_color() != hero:
        return move
    hand = tuple(sf.get_player_freqdeck(s, hero))
    if replying:
        after = exchange(hand, move.value[5:10], move.value[:5])
        if sum(after) < 6 and max(after) < 4:
            return move
        risk = exposure(s, hero)
        increase = risk(after) - risk(hand)
        if risk(after) < .55 or increase < 0:
            return move
        progress = purchase(s, hero, after)[0] - purchase(s, hero, hand)[0]
        margin = .55 * (sum(after) - sum(hand)) + 1.25 * progress - increase
        if margin < -.15:
            return next((a for a in actions if a.action_type == T.REJECT_TRADE), move)
        return move

    if sum(hand) < 6 and max(hand) < 4:
        return move
    # The winning-offer and Monopoly layers act before this window. Do not
    # interrupt the first two bids, any confirmation, or any card play.
    if kind == T.OFFER_TRADE and len(history(s, hero)) < 2:
        return move
    plan = purchase(s, hero, hand)
    if not plan[1]:
        return move
    if kind == T.OFFER_TRADE:
        after = exchange(hand, move.value[:5], move.value[5:10])
        if plan[0] <= purchase(s, hero, after)[0] + .20:
            return move
    if exposure(s, hero)(hand) < .75:
        return move
    return spend(s.board, actions, plan) or move


class Candidate(Sites):
    LABEL = "Auction V2 reserve"

    def decide(self, game, playable_actions):
        move = super().decide(game, playable_actions)
        return reserve(game, playable_actions, move)
