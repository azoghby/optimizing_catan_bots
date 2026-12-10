"""Opening draft search using public terrain, snake order and independent rival preferences."""
from functools import cached_property, lru_cache

import numpy as np
from catanatron.models.enums import RESOURCES


class OpeningEconomy:
    """Precompute both settlements' production and the starting hand for each ordered pair."""

    def __init__(self, game_map):
        nodes = sorted(game_map.land_nodes)
        size = max(nodes) + 1
        rates = np.zeros((size, 5))
        starting = np.zeros_like(rates)
        port_rates = np.full_like(rates, 4)
        numbers = np.zeros((size, 13), dtype=bool)
        for n in nodes:
            for tile in game_map.adjacent_tiles[n]:
                if tile.resource:
                    i = RESOURCES.index(tile.resource)
                    rates[n, i] += (6 - abs(7 - tile.number)) / 36
                    starting[n, i] += 1
                    numbers[n, tile.number] = True
        for resource, intersections in game_map.port_nodes.items():
            if resource:
                port_rates[list(intersections), RESOURCES.index(resource)] = 2
            else:
                port_rates[list(intersections)] = 3

        # Rows are first settlements. Columns receive the free second-settlement
        # cards. Match spare income to shortages at this pair's actual port rates.
        income = rates[:, None, :] + rates[None, :, :]
        exports = np.minimum(port_rates[:, None, :], port_rates[None, :, :])
        pips = np.maximum(0, 6 - np.abs(7 - np.arange(13)))
        variety = ((numbers[:, None, :] | numbers[None, :, :]) * pips).sum(axis=-1) / 36
        tile_supply = np.zeros(5)
        for tile in game_map.land_tiles.values():
            if tile.resource:
                tile_supply[RESOURCES.index(tile.resource)] += 6 - abs(7 - tile.number)
        scarcity = np.clip((tile_supply.mean() + 2) / (tile_supply + 2), .7, 1.5)
        weights = np.array([1., .95, .95, 1.45, 1.72]) * (.8 + .2 * scarcity)
        self.first = rates @ weights + .04 * (numbers * pips).sum(axis=-1) / 36
        self.pair = income @ weights + .055 * variety

        # Evaluate complementary build paths. An opening with fast cities can
        # succeed with weak brick; a road empire still needs wheat and sheep.
        for rolls, cost, weight in ((12, (0, 0, 0, 2, 3), .09),
                                    (12, (2, 2, 1, 1, 0), .06),
                                    (24, (0, 0, 2, 4, 5), .12),
                                    (24, (3, 3, 2, 2, 0), .05)):
            balance = starting[None, :, :] + rolls * income - cost
            shortage = np.maximum(0, -balance).sum(axis=-1)
            exchange = (np.maximum(0, balance) / exports).sum(axis=-1)
            self.pair += weight * np.exp(-.9 * np.maximum(0, shortage - exchange))

        # Alternate opponent models for uncertain future picks. Some players
        # maximize raw pips; others favor the ore/wheat/dev-card economy.
        raw = rates.sum(axis=1)
        self.styles = (
            (self.first, self.pair),
            (raw, raw[:, None] + raw[None, :] + .025 * variety),
            (self.first + .6 * rates[:, 3:].sum(axis=1),
             self.pair + .6 * income[:, :, 3:].sum(axis=2)),
        )


@lru_cache(maxsize=24)
def terrain_economy(game_map):
    # Immutable map data only. Seats never cache another seat's observations.
    return OpeningEconomy(game_map)


class OpeningDraft:
    def __init__(self, board, color, seats):
        self.economy = terrain_economy(board.map)
        self.board = board
        self.color = color
        self.snake = tuple(s.color for s in seats) + tuple(s.color for s in reversed(seats))
        self.first = {c: n for n, (c, _) in board.buildings.items()}
        self.available = frozenset(board.board_buildable_ids)
        self.excludes = {n: frozenset(board.buildable_subgraph[n]) | {n} for n in self.available}

    def ranking(self, color, placed, style):
        first, pair = self.economy.styles[style]
        return pair[placed[color]] if color in placed else first

    def replies(self, start, remaining, placed, style, until_own=True):
        for actor in self.snake[start:]:
            if until_own and actor == self.color:
                break
            if not remaining:
                break
            scores = self.ranking(actor, placed, style)
            pick = max(remaining, key=lambda n: (scores[n], -n))
            placed[actor] = pick
            remaining = remaining - self.excludes[pick]
        return remaining

    def site_score(self, node):
        if self.color in self.first:
            return self.economy.pair[self.first[self.color], node]
        values = []
        for style in range(len(self.economy.styles)):
            remaining = self.replies(len(self.board.buildings) + 1,
                                     self.available - self.excludes[node],
                                     {**self.first, self.color: node}, style)
            if remaining:
                values.append(max(self.economy.pair[node, n] for n in remaining))
        if not values:
            return self.economy.first[node]
        # Credit stand-alone value because opponents may make different replies.
        return .24 * self.economy.first[node] + sum(values) / len(values)

    @cached_property
    def surviving_sites(self):
        return [self.replies(len(self.board.buildings), self.available, self.first.copy(), style, False)
                for style in range(len(self.economy.styles))]

    def road_score(self, edge, land):
        # The opening road always touches a settlement. Its next road must
        # reach a legal intersection after the rest of the placement draft.
        for end in set(edge) - land.network - self.board.buildings.keys():
            candidates = set(self.board.buildable_subgraph[end]) & self.available
            candidates.difference_update(land.network)
            if candidates:
                value = sum(max((land.site(n) for n in candidates & surviving), default=0)
                            for surviving in self.surviving_sites) / len(self.surviving_sites)
                return .7 * value + .3 * land.road_value(edge)
        return land.road_value(edge)
