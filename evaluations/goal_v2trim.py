"""Skip redundant premium asks without ending the rest of Auction's negotiation."""
from collections import defaultdict

from catanatron.models.enums import ActionType as T
from catanatron.state_functions import get_actual_victory_points

from bots.v23 import exchange
from .goal_auction import Candidate as Auction
from .goal_opposition import history, valuation

MESSAGES = frozenset((T.OFFER_TRADE, T.ACCEPT_TRADE, T.COUNTER_TRADE,
                      T.REJECT_TRADE, T.CANCEL_TRADE))


def refusals(state, hero):
    """Evidence expires on spending, building, stealing or any other material move."""
    recent = []
    for record in reversed(state.action_records):
        if record.action.action_type not in MESSAGES:
            break
        recent.append(record.action)
    declined = defaultdict(set)
    active = None
    for action in reversed(recent):
        kind = action.action_type
        if kind == T.OFFER_TRADE:
            active = tuple(action.value[:10]) if action.color == hero else None
        elif kind == T.CANCEL_TRADE:
            active = None
        elif active is not None:
            if kind in (T.ACCEPT_TRADE, T.COUNTER_TRADE):
                # A counter is interest even if no deal eventually executes.
                declined.pop(action.color, None)
            elif kind == T.REJECT_TRADE and tuple(action.value[:10]) == active:
                declined[action.color].add(active)
    return declined


def exhausted(rejected, give, ask, hand):
    """A strictly better price was refused, or two related bundles failed."""
    similar = 0
    for previous in rejected:
        if previous[:5] != give:
            continue
        requested = previous[5:]
        if any(n > h for n, h in zip(requested, hand)):
            # This world explains the refusal by inability alone.
            continue
        if sum(requested) == 1 and all(x <= y for x, y in zip(requested, ask)):
            return True
        if any(x and y for x, y in zip(requested, ask)):
            similar += 1
    return similar >= 2


def stale(terms, rejected, hands, values):
    """Preserve the price if any feasible supplier could benefit or is untested."""
    give, ask = terms[:5], terms[5:]
    if sum(give) != 1 or sum(ask) != 2:
        return False
    supplier = False
    for color, samples in hands.items():
        for hand in samples:
            if any(h < n for h, n in zip(hand, ask)):
                continue
            supplier = True
            if not exhausted(rejected.get(color, ()), give, ask, hand):
                return False
            value = values[color]
            if value(exchange(hand, ask, give)) >= value(hand):
                return False
    return supplier


class Candidate(Auction):
    LABEL = "Auction selective premium bids"

    def observe_openhex(self, game, events):
        super().observe_openhex(game, events)
        self._trim_game = game

    def rank(self, state, hero, choices):
        """Filter only the existing price window. Leave fallback and closing intact."""
        game = getattr(self, "_trim_game", None)
        memory = getattr(self, "_observed", None)
        if (game is None or game.state is not state or not memory or not memory.matches(game)
                or memory.index != len(state.action_records) or not memory.worlds
                or get_actual_victory_points(state, hero) >= 8):
            return max(choices)[1]
        rejected = refusals(state, hero)
        if not rejected:
            return max(choices)[1]
        hands = {c: {tuple(w[c]) for w in memory.worlds} for c in state.colors if c != hero}
        values = {c: valuation(state, c) for c in hands}
        # Skipping an offer should not buy a new slot for an even weaker one.
        cap = self.limit if self.limit is not None else 12
        remaining = max(0, cap - len(history(state, hero)))
        for _, terms in sorted(choices, reverse=True)[:remaining]:
            if not stale(terms, rejected, hands, values):
                return terms
