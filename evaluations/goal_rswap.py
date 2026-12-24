"""Swap two surplus cards for a complete purchase before a costly port exchange."""
from collections import Counter

from catanatron.game import is_valid_action
from catanatron.models.enums import Action, ActionType as T
from catanatron.state_functions import get_player_freqdeck, get_visible_victory_points

from bots.land_strategy import CITY, SETTLEMENT, DEVELOPMENT
from bots.v23 import exchange
from .goal_opposition import bundles, history, valuation
from .goal_v2sites import Candidate as Sites
from .goal_v2threat import posterior


def packages(s, hero):
    pieces = Counter(k for c, k in s.board.buildings.values() if c == hero)
    if pieces["SETTLEMENT"] and pieces["CITY"] < 4:
        yield CITY
    if pieces["SETTLEMENT"] < 5 and s.board.buildable_node_ids(hero):
        yield SETTLEMENT
    if s.development_listdeck:
        yield DEVELOPMENT


def terms(hand, costs, seen):
    for cost in costs:
        need = tuple(max(0, n-h) for n,h in zip(cost, hand))
        if sum(need) != 2:
            continue
        extra = tuple(max(0, h-n) for n,h in zip(cost, hand))
        for payment in bundles(extra, 2):
            if payment + need not in seen:
                yield payment, need


def swap(game, hero, memory, limit):
    s = game.state
    hand = tuple(get_player_freqdeck(s, hero))
    if sum(hand) < 4:
        return
    seen = history(s, hero)
    if len(seen) >= min(12, limit if limit is not None else 12) or any(
            sum(t[:5]) == sum(t[5:]) == 2 for t in seen):
        return
    menu = list(terms(hand, packages(s, hero), seen))
    if not menu:
        return
    worlds = posterior(game, hero, memory)
    mine = valuation(s, hero)
    best, score = None, .09
    for rival, samples in worlds.items():
        value = valuation(s, rival)
        pressure = max(0, get_visible_victory_points(s, rival) - 4)
        for payment, need in menu:
            gain = mine(exchange(hand, payment, need)) - mine(hand)
            if gain <= score:
                continue
            benefit = 0.
            for cards, count in Counter(map(tuple, samples)).items():
                if any(n>h for n,h in zip(need, cards)):
                    continue
                partner = value(exchange(cards, need, payment)) - value(cards)
                if partner > .02:
                    benefit += count * max(0., gain - (.1 + .10 * pressure) * partner)
            if benefit > score * len(samples):
                best, score = payment + need, benefit / len(samples)
    if best:
        return Action(hero, T.OFFER_TRADE, best)


class Candidate(Sites):
    def decide(self, game, playable_actions):
        move = super().decide(game, playable_actions)
        if move.action_type not in (T.END_TURN, T.OFFER_TRADE, T.MARITIME_TRADE) or self.limit == 0:
            return move
        s = game.state
        if move.action_type == T.OFFER_TRADE and len(history(s,self.color)) < 4:
            return move
        offer = swap(game, self.color, getattr(self, "_hand_memory", None), self.limit)
        return offer if offer and is_valid_action(playable_actions,s,offer) else move
