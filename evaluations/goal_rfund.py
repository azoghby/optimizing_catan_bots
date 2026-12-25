"""Auction V2 research. Protect scarce city inputs using public production."""
from collections import Counter, defaultdict
from functools import lru_cache

from catanatron import state_functions as sf
from catanatron.models.enums import ActionType as T, RESOURCES

from bots.endgame import rates
from bots.land_strategy import CITY, DEVELOPMENT, SETTLEMENT
from bots.v23 import exchange, shortage
from .goal_opposition import history
from .goal_v2sites import Candidate as Sites
from .goal_v2threat import wins_now


def production(board, hero):
    """Group each die total's simultaneous claims, preserving shared numbers."""
    claims = defaultdict(lambda: defaultdict(Counter))
    for pos, tile in board.map.land_tiles.items():
        if pos == board.robber_coordinate or not tile.resource:
            continue
        resource = RESOURCES.index(tile.resource)
        for node in tile.nodes.values():
            if node in board.buildings:
                owner, piece = board.buildings[node]
                claims[tile.number][resource][owner] += 1 + (piece == "CITY")
    law = Counter()
    for total in range(2, 13):
        payments = tuple((i, seats[hero], sum(seats.values()), len(seats) == 1)
                         for i, seats in sorted(claims[total].items()))
        law[payments] += 6 - abs(7 - total)
    return tuple(law.items())


@lru_cache(maxsize=64)
def distribution(law, stock, rolls=4):
    """Fixed board and ports, no future spending, discards or robber changes."""
    states = {((0,) * 5, stock): 1}
    for _ in range(rolls):
        following = Counter()
        for (received, bank), mass in states.items():
            for claims, weight in law:
                cards, left = list(received), list(bank)
                for i, ours, total, sole in claims:
                    # OpenHex pays a lone claimant up to available stock.
                    if total <= left[i] or sole:
                        cards[i] += min(ours, left[i])
                        left[i] -= min(total, left[i])
                following[tuple(cards), tuple(left)] += mass * weight
        states = following
    return tuple((income, bank, mass / 36 ** rolls)
                 for (income, bank), mass in states.items())


@lru_cache(maxsize=4096)
def probability(hand, cost, prices, law, stock):
    """Chance every required card can be sourced at the horizon, ports included."""
    total = 0.
    for income, bank, mass in distribution(law, stock):
        cards = tuple(x + y for x, y in zip(hand, income))
        if not shortage(cards, cost, prices, bank):
            total += mass
    return total


def costly(state, hero, hand, pay, take):
    """Screen a city-input sale, allowing competing projects and late tactics."""
    if (not any(pay[3:]) or sum(hand) < 4
            or sf.get_actual_victory_points(state, hero) >= 7):
        return False
    board = state.board
    pieces = Counter(piece for owner, piece in board.buildings.values() if owner == hero)
    if not pieces['SETTLEMENT'] or pieces['CITY'] >= 4:
        return False
    prices, bank = tuple(rates(board, hero)), tuple(state.resource_freqdeck)
    after = exchange(hand, pay, take)
    if shortage(hand, CITY, prices, bank) > 2 or not shortage(after, CITY, prices, bank):
        return False

    # Never stop a deal that unlocks an immediate alternative purchase.
    competing = []
    if state.development_listdeck:
        competing.append(DEVELOPMENT)
    if pieces['SETTLEMENT'] < 5 and board.buildable_node_ids(hero):
        competing.append(SETTLEMENT)
    for cost in competing:
        if shortage(hand, cost, prices, bank) and not shortage(after, cost, prices, bank):
            return False

    law = production(board, hero)

    def change(cost):
        return (probability(after, cost, prices, law, bank)
                - probability(hand, cost, prices, law, bank))

    # Charge only for a large loss in city funding. Credit a better alternate
    # plan and retain a premium for receiving more cards than we surrender.
    loss = -change(CITY)
    hurdle = .15 + .04 * max(0, sum(take) - sum(pay))
    # At eight cards, a seven on just the next roll costs four cards. Use
    # the original per-card hand bonus and skip this adjustment when a
    # competing purchase can immediately bring the hand back under eight.
    if (sum(hand) == 7 and sum(after) == 8
            and all(shortage(after, cost, prices, bank) for cost in competing)):
        hurdle -= .095 * 4 / 6
    if loss <= hurdle:
        return False
    alternative = max((change(cost) for cost in competing), default=0.)
    return loss > hurdle + .6 * max(0., alternative)


class Candidate(Sites):
    LABEL = "Auction V2 city funding"

    @staticmethod
    def veto(state, hero, hand, pay, take):
        return costly(state, hero, hand, pay, take)

    def rank(self, state, hero, choices):
        hand = tuple(sf.get_player_freqdeck(state, hero))
        cap = self.limit if self.limit is not None else 12
        remaining = max(0, cap - len(history(state, hero)))
        for _, terms in sorted(choices, reverse=True)[:remaining]:
            if not self.veto(state, hero, hand, terms[:5], terms[5:10]):
                return terms
        return None

    def decide(self, game, playable_actions):
        move = super().decide(game, playable_actions)
        if move.action_type not in (T.CONFIRM_TRADE, T.ACCEPT_TRADE, T.COUNTER_TRADE):
            return move
        state, hero = game.state, self.color
        confirming = move.action_type == T.CONFIRM_TRADE
        if confirming and sf.player_can_play_dev(state, hero, "MONOPOLY"):
            return move
        pay, take = move.value[:5], move.value[5:10]
        if not confirming:
            pay, take = take, pay
        if self.veto(state, hero, tuple(sf.get_player_freqdeck(state, hero)), pay, take):
            if confirming and wins_now(game, move):
                return move
            fallback = T.CANCEL_TRADE if confirming else T.REJECT_TRADE
            return next((a for a in playable_actions if a.action_type == fallback), move)
        return move
