"""Evaluation-only opponents with multiple bids, reconstructed on every decision.

One aggressive seat and three moderate seats approximate the highly skewed
proposal volumes in the public sample. Rotate the hero across all four seats.
The local adapter serializes answers, so these approximate the range of prices
on the ladder rather than the timing of simultaneous offers.
"""
from functools import lru_cache
from itertools import combinations_with_replacement

from catanatron.game import is_valid_action
from catanatron.models.enums import Action, ActionType as T
from catanatron.state_functions import (
    get_player_freqdeck, get_visible_victory_points, player_num_resource_cards,
)

from bots.endgame import rates
from bots.land_strategy import CITY, DEVELOPMENT, ROAD, SETTLEMENT
from bots.practice import Normal
from bots.v20_negotiation import possible
from bots.v23 import exchange, shortage


def bundles(cards, count):
    for combo in combinations_with_replacement([i for i, n in enumerate(cards) if n], count):
        pack = tuple(combo.count(i) for i in range(5))
        if all(h >= n for h, n in zip(cards, pack)):
            yield pack


def history(state, hero, kind=T.OFFER_TRADE):
    seen = set()
    for rec in reversed(state.action_records):
        move = rec.action
        if move.action_type in (T.ROLL, T.END_TURN):
            break
        if move.color == hero and move.action_type == kind:
            seen.add(tuple(move.value[:10]))
    return seen


def valuation(state, hero):
    """Prioritize available builds, then next-turn progress and leftover cards."""
    board = state.board
    buildings = [kind for c, kind in board.buildings.values() if c == hero]
    costs = []
    if "SETTLEMENT" in buildings and buildings.count("CITY") < 4:
        costs.append((CITY, 1.48))
    if buildings.count("SETTLEMENT") < 5 and board.buildable_node_ids(hero):
        costs.append((SETTLEMENT, 1.42))
    if state.development_listdeck:
        costs.append((DEVELOPMENT, .89))
    if sum(c == hero for c in board.roads.values()) < 30 and board.buildable_edges(hero):
        costs.append((ROAD, .46))
    prices = rates(board, hero)

    @lru_cache(None)
    def value(hand):
        progress = [score / (1 + shortage(hand, cost, prices, state.resource_freqdeck)) ** 2
                    for cost, score in costs]
        return max(progress, default=0.) + .22 * sum(progress) + .095 * sum(hand)

    return value


def bid(game, hero, worlds, aggressive, *, rank=None, limit=None):
    state = game.state
    seen = history(state, hero)
    if len(seen) >= (limit if limit is not None else (12 if aggressive else 3)):
        return
    hand = tuple(get_player_freqdeck(state, hero))
    if not any(hand):
        return
    value = valuation(state, hero)
    before = value(hand)
    # Check joint affordability in a single supplier's public posterior. A pair
    # split across two different partners cannot fulfill the requested price.
    supply = set()
    for samples in worlds.values():
        for h in set(map(tuple, samples)):
            for n in (1, 2):
                supply.update(bundles(h, n))
    supply = [ask for ask in sorted(supply) if possible(state, hero, hand, ask)]
    choices = []
    for n in range(1, 4 if aggressive else 3):
        for give in bundles(hand, n):
            for ask in supply:
                if (n, sum(ask)) not in ((1, 1), (1, 2), (2, 1), (3, 2)):
                    continue
                if not aggressive and sum(ask) > 1:
                    continue
                if give + ask in seen or any(a and b for a, b in zip(give, ask)):
                    continue
                gain = value(exchange(hand, give, ask)) - before
                if gain > .025:
                    # At parity a deal is likelier to close. A table with
                    # several possible suppliers can justify a premium ask.
                    score = gain + (.12 if sum(ask) == n else 0.)
                    choices.append((score, give + ask))
    if choices:
        terms = rank(state, hero, choices) if rank else max(choices)[1]
        if terms:
            return Action(hero, T.OFFER_TRADE, terms)


def close(state, hero, actions, confirming):
    hand = tuple(get_player_freqdeck(state, hero))
    value = valuation(state, hero)
    active = state.colors[state.current_turn_index]
    options = []
    for move in actions:
        if move.action_type not in (T.ACCEPT_TRADE, T.CONFIRM_TRADE):
            continue
        give, ask = move.value[:5], move.value[5:10]
        partner = move.value[-1] if confirming else active
        if not confirming:
            give, ask = ask, give
        gain = value(exchange(hand, give, ask)) - value(hand)
        vp = get_visible_victory_points(state, partner)
        utility = gain - .005 * vp - .14 * max(0, vp - 6)
        if utility > .005:
            options.append((utility, move))
    if options:
        return max(options, key=lambda pair: pair[0])[1]


class Rival(Normal):
    """Use Normal's board decisions with a different public trade policy."""
    rank = None
    limit = None

    def style(self, state):
        return state.colors.index(self.color)

    def decide(self, game, playable_actions):
        state = game.state
        kinds = {m.action_type for m in playable_actions}
        if T.CANCEL_TRADE in kinds:
            return close(state, self.color, playable_actions, True) or next(
                a for a in playable_actions if a.action_type == T.CANCEL_TRADE)
        if T.REJECT_TRADE in kinds:
            accepted = close(state, self.color, playable_actions, False)
            if accepted:
                return accepted
            if self.style(state) != 2:
                return next(a for a in playable_actions if a.action_type == T.REJECT_TRADE)
            response = super().decide(game, playable_actions)
            if (response.action_type == T.COUNTER_TRADE
                    and tuple(response.value) in history(state, self.color, T.COUNTER_TRADE)):
                return next(a for a in playable_actions if a.action_type == T.REJECT_TRADE)
            return response
        move = super().decide(game, playable_actions)
        if T.END_TURN not in kinds or move.action_type not in (
                T.OFFER_TRADE, T.END_TURN, T.MARITIME_TRADE):
            return move
        memory = getattr(self, "_hand_memory", None)
        if memory and memory.matches(game):
            sizes = {c: player_num_resource_cards(state, c) for c in state.colors}
            hand = tuple(get_player_freqdeck(state, self.color))
            worlds = memory.posterior(hand, sizes, True)[2]
            offer = bid(game, self.color, worlds, self.style(state) == 0,
                        rank=self.rank, limit=self.limit)
            if offer and is_valid_action(playable_actions, state, offer):
                return offer
        if move.action_type == T.OFFER_TRADE:
            return next(a for a in playable_actions if a.action_type == T.END_TURN)
        return move
