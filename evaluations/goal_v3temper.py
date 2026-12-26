"""Exploratory bid ordering with a discount on historically unclosed counters."""
from collections import Counter
from math import sqrt

from catanatron import state_functions as sf

from .goal_opposition import history
from .goal_v3adapt import COUNTS, Champion, replies, probabilities
from .goal_v3reply import responses, turns


def discount(seen, attempts, closed):
    """Retain full acceptance credit, shrink counter credit by own historical fills."""
    result = seen.copy()
    for (seat, price), n in attempts.items():
        key = seat, price, 'counter'
        factor = min(1., 4 * (2 + closed[seat, price]) / (8 + n))
        removed = seen[key] * (1 - factor)
        result[key] -= removed
        result[seat, price, 'reject'] += removed
    return result


def evidence(events, hero, seats):
    """Only resolved counterprices in earlier completed turns count as outcomes."""
    attempts, closed = Counter(), Counter()
    for turn in turns(events):
        if not any(e['type'] == 'tradeProposed' and e['player'] == hero for e in turn):
            continue
        for row in responses(turn, seats):
            if row.actor == hero and row.action == 'counter' and row.closed is not None:
                price = sum(row.original[:5]), sum(row.original[5:])
                attempts[row.supplier, price] += 1
                closed[row.supplier, price] += int(row.closed)
    return discount(Counter(replies(events)), attempts, closed)


def rerank(choices, worlds, counts, credit):
    # Match the incumbent's joint supplier support, menu fallback and scaling.
    supply, weights, rows = {}, {}, []
    for score, terms in choices:
        ask = terms[5:]
        size = sum(terms[:5]), sum(ask)
        if size not in COUNTS:
            return choices
        if ask not in supply:
            eligible = {}
            for c, samples in worlds.items():
                n = sum(all(a >= b for a, b in zip(h, ask)) for h in samples)
                if n:
                    eligible[c.name.lower()] = n / len(samples)
            if not eligible:
                return choices
            supply[ask] = eligible
        if (ask, size) not in weights:
            best = 0.
            for seat, mass in supply[ask].items():
                accept, counter, _ = probabilities(seat, size, counts)
                best = max(best, mass * (accept + credit * counter))
            weights[ask, size] = best
        rows.append((score, terms, weights[ask, size]))
    scale = max(weights.values(), default=1.)
    return [(score * (.5 + .5 * sqrt(weight / scale)), terms) for score, terms, weight in rows]


class Candidate(Champion):
    LABEL = 'V3 counter execution discount'
    credit = .10
    learned = False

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
        events = getattr(self, '_messages', ())
        counts = (evidence(events, hero.name.lower(), tuple(c.name.lower() for c in state.colors))
                  if self.learned else Counter(replies(events)))
        return super().rank(state, hero, rerank(shortlist, worlds, counts, self.credit))


class Learned(Candidate):
    LABEL = 'V3 prior counter execution evidence'
    credit = .25
    learned = True
