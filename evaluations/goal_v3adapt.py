"""Experimental public trade response estimates. No persistent player identifiers."""
from collections import Counter
from math import sqrt

from catanatron import state_functions as sf

from .goal_auctionv22 import Candidate as Champion
from .goal_opposition import history


# First explicit public responses in the first 21 archived elite games,
# by (cards offered, cards requested). Columns are accept, counter, reject.
COUNTS = {(1, 1): (307, 487, 4406), (1, 2): (23, 150, 3619),
          (2, 1): (143, 109, 1022), (3, 2): (6, 43, 597)}
OUTCOMES = ('accept', 'counter', 'reject')
STRENGTH = 16


def replies(events):
    """Yield one explicit reply per original and seat. Silence is censored."""
    originals, seen = {}, set()
    for event in events:
        kind = event['type']
        if kind == 'turnEnded':
            originals.clear()
            seen.clear()
            continue
        if kind not in ('tradeProposed', 'tradeAccepted', 'tradeRejected'):
            continue
        player, tid = event['player'], event['tradeId']
        if kind == 'tradeProposed':
            if event.get('counterTo') is None:
                originals[tid] = (player, (sum(event['offering'].values()), sum(event['requesting'].values())))
                continue
            tid, result = event['counterTo'], 'counter'
        else:
            result = 'accept' if kind == 'tradeAccepted' else 'reject'
        if tid in originals and (tid, player) not in seen:
            proposer, terms = originals[tid]
            if player != proposer:
                seen.add((tid, player))
                yield player, terms, result


def probabilities(player, terms, counts):
    """Shrink within-game evidence toward the anonymous term distribution."""
    prior = COUNTS[terms]
    row = [counts[player, terms, result] for result in OUTCOMES]
    return tuple((n + STRENGTH * base / sum(prior)) / (sum(row) + STRENGTH)
                 for n, base in zip(row, prior))


def rerank(choices, worlds, counts):
    """Tilt the offer order by support, preserving the incumbent's value scale.

    A counter can open a negotiation but rarely closes on the original terms.
    Use the best plausible supplier rather than treating responses as independent.
    """
    supply = {}
    weights = {}
    ranked = []
    for score, terms in choices:
        ask = terms[5:]
        price = sum(terms[:5]), sum(ask)
        if price not in COUNTS:
            return choices
        if ask not in supply:
            supply[ask] = {}
            for c, samples in worlds.items():
                if not samples:
                    continue
                feasible = sum(all(h >= n for h, n in zip(cards, ask)) for cards in samples)
                if feasible:
                    supply[ask][c.name.lower()] = feasible / len(samples)
        if not supply[ask]:
            return choices
        if (ask, price) not in weights:
            best = 0.
            for seat, mass in supply[ask].items():
                accept, counter, _ = probabilities(seat, price, counts)
                best = max(best, mass * (accept + .25 * counter))
            weights[ask, price] = best
        ranked.append((score, terms, weights[ask, price]))
    scale = max(weights.values())
    return [(score * (.5 + .5 * sqrt(weight / scale)), terms)
            for score, terms, weight in ranked]


class Population(Champion):
    LABEL = 'Auction V3 population response'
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
        return super().rank(state, hero, rerank(shortlist, worlds, counts))


class Candidate(Population):
    LABEL = 'Auction V3 anonymous response learning'
    adapt = True
