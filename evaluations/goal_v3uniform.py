"""V3 price prior with binary support for the whole requested bundle."""
from collections import Counter
from math import sqrt

from catanatron import state_functions as sf

from .goal_auctionv22 import Candidate as Champion
from .goal_opposition import history
from .goal_v3adapt import COUNTS, probabilities, replies


def suppliers(worlds, ask):
    """One feasible joint hand is sufficient. Never pool seats or particles."""
    return tuple(seat.name.lower() for seat, samples in worlds.items()
                 if any(all(h >= n for h, n in zip(cards, ask)) for cards in samples))


def uniform(shortlist, worlds, counts):
    """As in v3adapt, except every feasible seller receives unit weight."""
    eligible, weights, ranked = {}, {}, []
    for score, terms in shortlist:
        ask = terms[5:]
        price = sum(terms[:5]), sum(ask)
        if ask not in eligible:
            eligible[ask] = suppliers(worlds, ask)
        if not eligible[ask] or price not in COUNTS:
            return shortlist
        if (ask, price) not in weights:
            forecasts = (probabilities(seat, price, counts) for seat in eligible[ask])
            weights[ask, price] = max(a + .25 * c for a, c, _ in forecasts)
        ranked.append((score, terms, weights[ask, price]))
    scale = max(weights.values(), default=1.)
    return [(score * (.5 + .5 * sqrt(weight / scale)), terms)
            for score, terms, weight in ranked]


class Candidate(Champion):
    LABEL = 'Auction V3 uniform supplier prior'
    adapt = False

    def rank(self, state, hero, choices):
        cap = self.limit if self.limit is not None else 12
        remaining = max(0, cap - len(history(state, hero)))
        shortlist = sorted(choices, reverse=True)[:remaining]
        memory = getattr(self, '_hand_memory', None)
        if (len(shortlist) < 2 or not memory or not memory.worlds
                or memory.index != len(state.action_records)
                or sf.get_actual_victory_points(state, hero) >= 8):
            return super().rank(state, hero, shortlist)
        sizes = {c: sf.player_num_resource_cards(state, c) for c in state.colors}
        worlds = memory.posterior(sf.get_player_freqdeck(state, hero), sizes, True)[2]
        if not worlds:
            return super().rank(state, hero, shortlist)
        counts = Counter(replies(getattr(self, '_messages', ()))) if self.adapt else Counter()
        return super().rank(state, hero, uniform(shortlist, worlds, counts))
