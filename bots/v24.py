"""Adaptive Expert trial. All simulated players are non-searching policies."""

from math import isfinite
from time import monotonic

from catanatron.models.enums import ActionType as T
from catanatron.state_functions import (
    get_actual_victory_points,
    get_visible_victory_points,
)

from .practice import tactical_rollout
from .v20 import search
from .v23 import InvestmentExpert, InvestmentNormal


class Negotiator(InvestmentNormal):
    forecast_replies = True


def negotiation_rollout(game, tree, path, rng):
    """Install branch-local V23 negotiators before any response or follow-up."""
    state = game.state
    if not isinstance(state.current_player(), Negotiator):
        state.players = [Negotiator(c) for c in state.colors]
    # Keep the inexpensive routine policy. Do not allow the generic UCT
    # generator to substitute an unpriced synthetic bid in later turns.
    return tactical_rollout(game, None, path, rng)


class AdaptiveExpert(InvestmentExpert):
    LABEL = "V24 Expert trial"
    forecast_replies = True
    budget = 1.6

    def search_settings(self, game, choices):
        state = game.state
        own = get_actual_victory_points(state, self.color)
        leader = max(
            get_visible_victory_points(state, c)
            for c in state.colors
            if c != self.color
        )
        kinds = {a.action_type for a, _ in choices}
        # A short, cheap pass for routine forks leaves the longest horizon
        # for possible finishes and deals that can change a points race.
        urgent = (
            own >= 7
            or leader >= 8
            or (T.OFFER_TRADE in kinds and max(own, leader) >= 6)
        )
        if urgent:
            return self.budget, self.rounds, negotiation_rollout
        if len(choices) >= 3 or T.OFFER_TRADE in kinds or max(own, leader) >= 6:
            return self.budget * 0.70, self.rounds, negotiation_rollout
        return self.budget * 0.375, 1, negotiation_rollout

    def compare(self, game, choices, started):
        budget, rounds, rollout = self.search_settings(game, choices)
        deadline = started + budget
        # With a clock, get a usable short comparison before extending
        # the horizon. Never mix estimates from different depths.
        if rounds < 2 or self.worlds < 4 or not isfinite(budget):
            return search(game, choices, self.worlds, rounds, deadline, rollout=rollout)
        begin = monotonic()
        shallow = search(game, choices, 2, 1, deadline, rollout=rollout)
        now = monotonic()
        if len(shallow[0]) < 2 or deadline - now < 2 * (now - begin):
            return shallow
        deep = search(game, choices, self.worlds - 2, rounds, deadline, rollout=rollout)
        return deep if len(deep[0]) >= 2 else shallow
