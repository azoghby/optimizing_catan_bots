"""Auction V2 fallback for tables that consistently refuse one-for-two exchanges."""

from collections import Counter

from catanatron import state_functions as sf

from bots.endgame import rates
from .goal_opposition import history, valuation
from .goal_rmarket import Supplier, bonus, market
from .goal_v2sites import Candidate as Sites
from .goal_v2threat import posterior


def parity_accepted(events, hero):
    """Require some evidence that a rival will trade at parity on another turn."""
    parity = set()
    for event in events:
        if event['type'] == 'tradeProposed' and event.get('counterTo') is None:
            if sum(event['offering'].values()) == sum(event['requesting'].values()) == 1:
                parity.add(event['tradeId'])
        elif (event['type'] == 'tradeAccepted' and event['player'] != hero
              and event['tradeId'] in parity):
            return True
    return False


def resistant(events, hero, buyers):
    """Use all public first replies, excluding responses made by our own seat."""
    rivals = [b for name, b in buyers.items() if name != hero]
    return (len(rivals) == 3 and all(b.replies >= 24 and not b.accepts for b in rivals)
            and parity_accepted(events, hero))


def premium(terms):
    return sum(terms[:5]) == 1 and sum(terms[5:]) == 2


def reserve(choices, suppliers, bank):
    """Preserve order without escalating payment to two or three cards."""
    for score, terms in choices:
        if sum(terms[:5]) != 1:
            continue
        if not premium(terms) or bonus(score, terms, suppliers, bank) > .10:
            return terms
    # No worthwhile price remains. The caller can still build or use a port.
    return None


class Candidate(Sites):
    LABEL = "Auction V2 premium resistance"

    def observe_openhex(self, game, events):
        super().observe_openhex(game, events)
        self._reserve_game = game

    def rank(self, state, hero, choices):
        top = max(choices)[1]
        game = getattr(self, '_reserve_game', None)
        if (game is None or game.state is not state or not premium(top)
                or sf.get_actual_victory_points(state, hero) >= 8
                or len(history(state, hero)) < 3):
            return top
        buyers = market(self._messages)
        if not resistant(self._messages, hero.name.lower(), buyers):
            return top
        worlds = posterior(game, hero, getattr(self, '_observed', None))
        if not worlds:
            return top
        suppliers = {
            c: Supplier(buyers[c.name.lower()], sf.get_visible_victory_points(state, c),
                        rates(state.board, c), Counter(map(tuple, samples)), valuation(state, c))
            for c, samples in worlds.items()
        }
        # A skipped price cannot pull a weaker quote beyond the original
        # remaining menu into this decision.
        cap = self.limit if self.limit is not None else 12
        remaining = max(0, cap - len(history(state, hero)))
        window = sorted(choices, reverse=True)[:remaining]
        return reserve(window, suppliers, state.resource_freqdeck)
