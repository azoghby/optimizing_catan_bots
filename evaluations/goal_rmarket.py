"""Experimental Auction V2 seller. Promote plausible premium asks within the existing menu."""

from collections import Counter, defaultdict
from dataclasses import dataclass, field
from typing import Callable, NamedTuple

from catanatron import state_functions as sf
from catanatron.models.enums import RESOURCES

from bots.endgame import rates
from bots.v23 import exchange
from .goal_opposition import valuation
from .goal_v2margin import price
from .goal_v2sites import Candidate as Sites
from .goal_v2threat import posterior

NAMES = tuple(r.lower() for r in RESOURCES)
CAP = .32


@dataclass
class Buyer:
    wanted: set = field(default_factory=set)
    offered: set = field(default_factory=set)
    replies: int = 0
    accepts: int = 0

    def clear(self):
        self.wanted.clear()
        self.offered.clear()

    def interest(self, give, ask, benefit):
        # A missing card can explain many rejections. Shrink towards neutral,
        # and let one actual premium acceptance outweigh several refusals.
        willingness = min(1.25, max(.70, (1 + self.accepts) / (1 + .015 * self.replies)))
        reciprocal = bool(self.wanted & give and self.offered & ask)
        return willingness * (.72 * (benefit > .01) + .28 * reciprocal)


def market(events):
    """Use only public original responses. Cancellations censor undecided seats."""
    buyers = defaultdict(Buyer)
    premiums = set()
    answered = set()
    for e in events:
        kind, who = e['type'], e.get('player')
        if kind == 'tradeProposed':
            buyers[who].wanted.update(e['requesting'])
            buyers[who].offered.update(e['offering'])
            parent = e.get('counterTo')
            if parent is None:
                if sum(e['offering'].values()) == 1 and sum(e['requesting'].values()) == 2:
                    premiums.add(e['tradeId'])
                continue
            tid = parent
        elif kind in ('tradeAccepted', 'tradeRejected'):
            tid = e['tradeId']
        elif kind in ('tradeExecuted', 'bankTradeExecuted', 'diceRolled'):
            buyers[who].clear()
            if kind == 'tradeExecuted':
                buyers[e['partner']].clear()
            continue
        else:
            continue
        if tid in premiums and (tid, who) not in answered:
            answered.add((tid, who))
            buyers[who].replies += 1
            buyers[who].accepts += int(kind == 'tradeAccepted')
    return buyers


class Supplier(NamedTuple):
    buyer: Buyer
    points: int
    prices: tuple
    hands: Counter
    value: Callable


def bonus(gain, terms, suppliers, bank):
    """Bound the premium by relative surplus and the best single buyer's support."""
    pay, ask = terms[:5], terms[5:]
    resource = pay.index(1)
    give = {NAMES[resource]}
    take = {r for r, n in zip(NAMES, ask) if n}
    best = 0.
    for who, (buyer, points, prices, hands, value) in suppliers.items():
        # If the exact two cards buy the same resource at a port, we are
        # competing with an exchange that gives no opponent a free card.
        if bank[resource] and any(n == rate for n, rate in zip(ask, prices)):
            continue
        weight, delta = 0, 0.
        for hand, count in hands.items():
            if all(h >= a for h, a in zip(hand, ask)):
                weight += count
                delta += count * (value(exchange(hand, ask, pay)) - value(hand))
        if not weight:
            continue
        benefit = delta / weight
        margin = price(gain, 1, points, benefit, True)
        if margin <= .01:
            continue
        interest = buyer.interest(give, take, benefit)
        # Another plausible supplier has recently offered our resource and
        # wants some of this buyer's payment. Discount our pricing power.
        if any(other != who and rival.buyer.offered & give and rival.buyer.wanted & take
               and any(h[resource] for h in rival.hands)
               for other, rival in suppliers.items()):
            interest *= .7
        best = max(best, weight / sum(hands.values()) * interest * min(CAP, margin))
    return min(CAP, best)


class Candidate(Sites):
    LABEL = "Auction V2 buyer-aware premium"

    def observe_openhex(self, game, events):
        super().observe_openhex(game, events)
        self._market_game = game

    def rank(self, state, hero, choices):
        current = max(choices)
        game = getattr(self, '_market_game', None)
        if (game is None or game.state is not state or len(choices) < 2
                or sf.get_actual_victory_points(state, hero) >= 8):
            return current[1]
        viable = [(s, t) for s, t in choices if s + CAP >= current[0]
                  and sum(t[:5]) == 1 and sum(t[5:]) == 2]
        if not viable or (len(viable) == 1 and viable[0] == current):
            return current[1]
        worlds = posterior(game, hero, getattr(self, '_observed', None))
        if not worlds:
            return current[1]
        buyers = market(self._messages)
        suppliers = {
            c: Supplier(buyers[c.name.lower()], sf.get_visible_victory_points(state, c),
                        rates(state.board, c), Counter(map(tuple, samples)), valuation(state, c))
            for c, samples in worlds.items()
        }
        for gain, terms in viable:
            uplift = bonus(gain, terms, suppliers, state.resource_freqdeck)
            current = max(current, (gain + uplift, terms))
        return current[1]
