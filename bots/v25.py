"""Experimental market-aware Expert replies. Only public evidence enters the model."""
from dataclasses import dataclass, replace

from catanatron.models.enums import ActionType as T
from .v24 import AdaptiveExpert


def covers(cards, price):
    return all(h >= n for h, n in zip(cards, price, strict=True))


@dataclass(frozen=True)
class Market:
    original: tuple
    hands: tuple
    competition: float

    def fill_factor(self, terms):
        # Conditional on holding the advertised cards, can they pay the premium?
        if not self.hands:
            return 1.
        possible = sum(covers(h, terms[:5]) for h in self.hands)
        # A small prior keeps sparse particles from ruling out a legal price.
        supply = (possible + 1) / (len(self.hands) + 1)
        premium = sum(terms[:5]) > sum(self.original[:5])
        return supply * (1 - .6 * self.competition if premium else 1.)


def market(state, hero, worlds):
    original = tuple(state.current_trade[:10])
    proposer = state.colors[state.current_turn_index]
    pending = set(state.colors[state.current_player_index + 1:]) - {proposer, hero}
    hands = []
    competition = 0
    for i, cards in enumerate(worlds.get(proposer, ())):
        if not covers(cards, original[:5]):
            continue
        hands.append(cards)
        competition += any(covers(worlds[c][i], original[5:]) for c in pending)
    # A visible yes is stronger evidence than a seat merely able to pay.
    pressure = 1. if any(state.acceptees) else .5 * competition / max(1, len(hands))
    return Market(original, tuple(hands), pressure)


class MarketExpert(AdaptiveExpert):
    def decide(self, game, playable_actions):
        self._reply = game.state if any(a.action_type == T.REJECT_TRADE for a in playable_actions) else None
        try:
            return super().decide(game, playable_actions)
        finally:
            self._reply = None

    def select_move(self, color, hand, board, actions, offered, table):
        if self._reply is not None and self._from_setup:
            sizes = {s.color: s.hand_size for s in table.seats}
            worlds = self._hand_memory.posterior(hand, sizes, True)[2]
            table = replace(table, market=market(self._reply, color, worlds))
        return super().select_move(color, hand, board, actions, offered, table)
