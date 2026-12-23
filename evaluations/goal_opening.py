"""Experimental four-seat draft. Evaluate usable income and expansion corridors."""

from functools import cached_property

import numpy as np
from catanatron.models.enums import RESOURCES, ActionType as T

from bots.intelligence import production_rates
from bots.land_strategy import LandPlan
from bots.opening_plan import OpeningDraft, build_capacity
from bots.practice import Expert
from bots.trade_policy import PublicSeat, TradeTable


def usable_income(income, ratios):
    """Expected cards per 36 rolls that can fund complete build sequences.

    Reserve the cards needed for the plan before exchanging surplus. Treat
    income as repeatable here. The underlying draft separately simulates
    integer trades and the second settlement's payout for early purchases.
    """
    def volume(cost):
        return sum(cost) * build_capacity(income, ratios, cost)

    mixed = volume((2, 2, 2, 4, 4))  # Road, settlement, city, development
    cities = volume((0, 0, 2, 4, 5))  # City and two developments
    roads = volume((5, 5, 2, 2, 0))  # Three roads and two settlements
    return .55 * mixed + .45 * np.maximum(cities, roads)


class Draft(OpeningDraft):
    @cached_property
    def rates(self):
        return np.array([[self.board.map.node_production[n].get(r, 0.) for r in RESOURCES]
                         for n in range(len(self.economy.first))])

    def scores(self, homes):
        """Usable card flow after adding each legal or hypothetical next site."""
        income = self.rates + self.rates[list(homes)].sum(axis=0)
        ratios = self.economy.port_rates
        exports = np.minimum(ratios, ratios[list(homes)].min(axis=0))
        return usable_income(income, exports)

    def first_pick(self, actions, land):
        """Forecast our actual return strategy after the other snake picks."""
        ratios = self.economy.port_rates
        capacity = usable_income(self.rates[:, None] + self.rates[None, :],
                                 np.minimum(ratios[:, None], ratios[None, :]))
        seat = self.snake.index(self.color)

        def value(a):
            first = a.value
            economy = self.economy
            readiness = economy.early_build_readiness(first, seat, 4)
            scores = (economy.local_return[first] + .32 * (economy.pair[first] + .85 * readiness)
                      + .030 * capacity[first])
            picks = []
            for styles in self.scenarios:
                remaining = self.replies(len(self.board.buildings) + 1,
                                         self.available - self.excludes[first],
                                         {**self.first, self.color: first}, styles)
                if remaining:
                    picks.append(max(scores[n] for n in remaining))
            # Anchor the speculative return to production secured immediately.
            forecast = sum(picks) / len(picks) if picks else 0.
            return land.site(first) + (.24 * economy.first[first] + forecast / .55) / (
                1.5 + .7 * (3 - seat))

        return max(actions, key=value)

    def return_pick(self, actions, land):
        first = self.first[self.color]
        capacity = self.scores([first])

        def value(a):
            n = a.value
            direct, one = self.expansion_routes(n)
            # Credit a path to the missing resource or a useful port only
            # when this starting pair can actually pay for the expansion.
            extra = 0.
            if direct or one:
                later = self.scores([first, n])
                for roads, sites in enumerate((direct, one)):
                    if sites:
                        gain = max(later[s] for s in sites) - capacity[n]
                        chance = self.economy.expansion_chance(first, 16, roads)[n]
                        extra = max(extra, gain * chance)
            return land.score(a) + .030 * capacity[n] + .010 * extra

        return max(actions, key=value)

    def road(self, actions, land):
        income = self.scores(list(land.own))
        idx = list(land.own)
        current = usable_income(self.rates[idx].sum(axis=0),
                                self.economy.port_rates[idx].min(axis=0))
        existing = {n for edge in self.board.buildable_edges(self.color)
                    for n in edge if n in self.available}
        values = {n: .6 * land.site(n) + .025 * (income[n] - current)
                  for n in self.available}

        def value(a):
            new = {n for end in set(a.value) - land.network
                   for n in self.board.buildable_subgraph[end]
                   if n in self.available and n not in land.network
                   and self.board.get_edge_color((end, n)) is None}

            def best(sites):
                # Two roads leading to one destination still buy one site.
                return max((values[n] * (.35 if n in existing else 1.)
                            for n in new & sites), default=0.)

            survival = sum(map(best, self.surviving_sites)) / len(self.surviving_sites)
            return .8 * survival + .2 * best(self.available)

        return max(actions, key=value)


class Candidate(Expert):
    LABEL = "Expert opening portfolio"

    def decide(self, game, playable_actions):
        s = game.state
        if (not s.is_initial_build_phase or len(s.colors) != 4 or game.vps_to_win != 10
                or playable_actions[0].action_type not in (T.BUILD_SETTLEMENT, T.BUILD_ROAD)):
            return super().decide(game, playable_actions)
        self.last_search = None
        seats = tuple(PublicSeat(c, 0, 0) for c in s.colors)
        table = TradeTable(seats, self.color, initial=True)
        rates = dict(zip(RESOURCES, production_rates(s.board, s.colors)[self.color]))
        land = LandPlan(self.color, (0,) * 5, s.board, table, rates)
        draft = land.draft = Draft(s.board, self.color, seats)
        if playable_actions[0].action_type == T.BUILD_ROAD:
            return draft.road(playable_actions, land)
        if land.own:
            return draft.return_pick(playable_actions, land)
        return draft.first_pick(playable_actions, land)
