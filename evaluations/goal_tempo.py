"""Balance early city funding against a settlement that can actually be reached."""

from functools import cached_property

import numpy as np
from catanatron.models.enums import RESOURCES, ActionType as T

from bots.practice import Expert
from evaluations.goal_access import Access


def funded(hand, cost, ratios):
    """Reserve building materials before counting whole port exchanges."""
    surplus = hand - np.asarray(cost, dtype=np.int16)
    return (np.maximum(0, surplus) // ratios).sum(axis=-1) >= np.maximum(0, -surplus).sum(axis=-1)


def forecasts(layout, seat):
    """Use common fair-dice samples for all choices at the same seat.

    One third stop on our second turn and two thirds on our fourth. Use
    only the starting sites' ports. No steals, discards or domestic deals.
    """
    rng = np.random.default_rng(140213)
    size = max(layout.land_nodes) + 1
    n = 108
    # Each column contains three copies of every outcome of two fair dice.
    # Shuffle columns independently to retain variation between sequences.
    rolls = np.array([i + j for i in range(1, 7) for j in range(1, 7)] * 3)
    dice = np.stack([rng.permutation(rolls) for _ in range(13 + seat)], axis=1)
    dice[:n // 3, 5 + seat:] = 0
    production = np.zeros((size, 13, 5), dtype=np.int16)
    ratios = np.full((size, 5), 4, dtype=np.int16)
    for node in layout.land_nodes:
        for tile in layout.adjacent_tiles[node]:
            if tile.resource:
                production[node, tile.number, RESOURCES.index(tile.resource)] += 1
    for resource, nodes in layout.port_nodes.items():
        if resource is None:
            ratios[list(nodes)] = 3
        else:
            ratios[list(nodes), RESOURCES.index(resource)] = 2
    payout = production[:, dice].sum(axis=2, dtype=np.int16)
    # Only the return settlement grants starting resources.
    return payout, payout + production.sum(axis=1, keepdims=True, dtype=np.int16), ratios


def build_value(city, expansion, additional, site):
    """A city and settlement competing for the same cards are alternatives."""
    # Credit a city even if a rival takes the last expansion corridor.
    # An unfunded third settlement earns no production or port credit.
    return 5.5 * city + (4.5 * additional + .10 * site * expansion if site else 0.)


class Tempo(Access):
    @cached_property
    def forecast(self):
        return forecasts(self.board.map, self.order.index(self.hero))

    @cached_property
    def rows(self):
        return {}

    def chances(self, first):
        if first not in self.rows:
            income, with_setup, ratios = self.forecast
            hand = income[first] + with_setup
            rates = np.minimum(ratios[first], ratios)[:, None, :]
            city = funded(hand, (0, 0, 0, 2, 3), rates)
            expand = funded(hand, (2, 2, 1, 1, 0), rates)
            self.rows[first] = np.stack([city, expand, expand & ~city], axis=-1).mean(axis=1)
        return self.rows[first]

    @cached_property
    def replies(self):
        # Rivals returning after us have all placed their first settlement.
        # Predict a balanced and a city-focused return for each.
        earlier = self.order[:self.order.index(self.hero)][::-1]
        return [[sorted(self.legal, reverse=True, key=lambda n: (
                    self.pair(self.first[c], n) + weight * sum(self.rates[n][3:]), -n))
                 for c in earlier] for weight in (0., .45)]

    def road(self, actions):
        # When the whole plan needs a third site, prefer a corridor with a
        # fallback across rival drafts over a rich but fragile destination.
        futures = [self.project(self.homes[0], style, finish=True) for style in self.styles]
        board = self.board
        known = {n for e in board.buildable_edges(self.hero) for n in e if n in self.legal}

        def score(action):
            sites = {n for mid in set(action.value) - board.buildings.keys()
                     for n in board.buildable_subgraph[mid] if n in self.legal
                     and board.get_edge_color((mid, n)) is None}
            values = {n: self.destination(n, self.homes) * (.4 if n in known else 1.)
                      for n in sites}

            def opportunity(remaining):
                scores = sorted((values[n] for n in sites & remaining), reverse=True)
                return sum(v * w for v, w in zip(scores, (1., .2)))

            options = list(map(opportunity, futures))
            return .6 * sum(options) / len(options) + .3 * min(options) + .1 * opportunity(self.legal)

        return max(actions, key=score)

    def best_return(self, first, remaining):
        chances = self.chances(first)
        best = (float("-inf"), None)
        for second in remaining:
            city, expansion, extra = chances[second]
            base = self.pair(first, second)
            if base + build_value(city, expansion, extra, self.max_gain) < best[0]:
                continue
            available = remaining - self.exclude[second]
            sites = (self.routes(first) | self.routes(second)) & available
            values = {n: self.destination(n, (first, second)) for n in sites}
            gain = 0.
            for order in self.replies:
                left = available
                for choices in order:
                    pick = next((n for n in choices if n in left), None)
                    if pick is None:
                        break
                    left = left - self.exclude[pick]
                site = max((v for n, v in values.items() if n in left), default=0.)
                gain += build_value(city, expansion, extra, site)
            best = max(best, (base + gain / len(self.replies), second))
        return best


class Candidate(Expert):
    LABEL = "Expert opening tempo"

    def decide(self, game, playable_actions):
        state = game.state
        if state.is_initial_build_phase and len(state.colors) == 4 and game.vps_to_win == 10:
            self.last_search = None
            draft = Tempo(state, self.color)
            if playable_actions[0].action_type == T.BUILD_SETTLEMENT:
                return draft.settlement(playable_actions)
            if playable_actions[0].action_type == T.BUILD_ROAD:
                return draft.road(playable_actions)
        return super().decide(game, playable_actions)
