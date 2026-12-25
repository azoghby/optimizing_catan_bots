"""Try one unusual price only when it buys a whole project from a plausible buyer."""
from collections import Counter

from catanatron import state_functions as sf

from bots.v23 import exchange
from .goal_auctionv21 import Candidate as Champion
from .goal_opposition import bundles, history, valuation
from .goal_rswap import packages
from .goal_rtradelearn import snapshot
from .goal_v2margin import price
from .goal_v2threat import posterior
from .r_tradelearn import Book, predict


def menu(hand, costs):
    for cost in costs:
        ask = tuple(max(0, n-h) for n,h in zip(cost, hand))
        if sum(ask) not in (2, 3):
            continue
        extra = tuple(max(0, h-n) for n,h in zip(cost, hand))
        for n in ((2,) if sum(ask) == 2 else (1, 2)):
            for give in bundles(extra, n):
                yield give, ask


def bid(state, hero, worlds, book):
    hand = tuple(sf.get_player_freqdeck(state, hero))
    mine = valuation(state, hero)
    seen = history(state, hero)
    buyers = [(sf.get_visible_victory_points(state, c), valuation(state, c),
               Counter(map(tuple, samples))) for c, samples in worlds.items()]
    best, threshold = None, .003
    for give, ask in menu(hand, packages(state, hero)):
        if give + ask in seen:
            continue
        gain = mine(exchange(hand, give, ask)) - mine(hand)
        if gain < .1:
            continue
        signal = predict(snapshot(), book.features(hero.name.lower(), give, ask))
        for points, value, hands in buyers:
            income = 0.
            for cards, count in hands.items():
                if any(n > h for n,h in zip(ask, cards)):
                    continue
                benefit = value(exchange(cards, ask, give)) - value(cards)
                if benefit > 0:
                    income += count * max(0., price(gain, sum(ask)-sum(give), points, benefit, True))
            expected = signal * income / max(1, sum(hands.values()))
            if expected > threshold:
                best, threshold = give + ask, expected
    return best


class Candidate(Champion):
    LABEL = "One learned package price"

    def observe_openhex(self, game, events):
        super().observe_openhex(game, events)
        self._source = game

    def rank(self, state, hero, choices):
        default = max(choices)[1]
        game = getattr(self, "_source", None)
        if (game is None or state is not game.state or sf.get_actual_victory_points(state, hero) >= 7
                or len(history(state, hero)) != 2):
            return default
        worlds = posterior(game, hero, self._hand_memory)
        if not worlds:
            return default
        book = Book(c.name.lower() for c in state.colors)
        for event in self._messages:
            book.observe(event)
        return bid(state, hero, worlds, book) or default
