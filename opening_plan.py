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

        # Use identical fair-dice sequences for all candidate sites. Index 0
        # contains the first roll, when the first drafter gets its first turn.
        self.starting = starting.astype(np.int16)
        self.port_rates = port_rates.astype(np.int16)
        rng = np.random.default_rng(17437)
        dice = rng.integers(1, 7, (28, 16, 2)).sum(axis=-1)
        payouts = np.zeros((13, size, 5), dtype=np.int16)
        for node in nodes:
            for tile in game_map.adjacent_tiles[node]:
                if tile.resource:
                    payouts[tile.number, node, RESOURCES.index(tile.resource)] += 1
        self.futures = np.cumsum(payouts[dice], axis=1, dtype=np.int16)
        self.tempo_rows = {}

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


    def early_build_readiness(self, first, seat, players):
        """Value each return site at the first three opportunities to build."""
        key = (first, seat, players)
        if key in self.tempo_rows:
            return self.tempo_rows[key]
        score = np.zeros(len(self.first))
        ratios = np.minimum(self.port_rates[first], self.port_rates)
        goals = (((0, 0, 0, 2, 3), 1.), ((2, 2, 1, 1, 0), .90), ((0, 0, 1, 1, 1), .38))
        for turn, weight in ((seat, .42), (seat + players, .36), (seat + 2 * players, .22)):
            income = self.futures[:, turn]
            hand = income[:, first:first + 1] + income + self.starting
            readiness = np.zeros(hand.shape[:2])
            for cost, value in goals:
                balance = hand - np.asarray(cost, dtype=np.int16)
                shortage = np.maximum(-balance, 0).sum(axis=-1)
                exports = (np.maximum(balance, 0) // ratios).sum(axis=-1)
                missing = np.maximum(0, shortage - exports)
                readiness = np.maximum(readiness, value / (1 + missing))
            score += weight * readiness.mean(axis=0)
        self.tempo_rows[key] = score
        return score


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

    @cached_property
    def rival_expansions(self):
        """Third settlements reachable now or after one public road."""
        routes = []
        for rival in self.first:
            if rival == self.color:
                continue
            values = {}
            for edge in self.board.buildable_edges(rival):
                for end in self.available.intersection(edge):
                    values[end] = .7 * self.economy.first[end]
            for site in self.board.buildable_node_ids(rival):
                values[site] = self.economy.first[site]
            routes.append(values)
        return routes

    def expansion_denial(self, node):
        # At the last pick the rivals' starting roads are already on the board.
        # Credit a cutoff only to the extent it beats their best surviving site.
        if len(self.board.buildings) + 1 != len(self.snake):
            return 0.
        loss = 0.
        for values in self.rival_expansions:
            best = max(values.values(), default=0.)
            fallback = max((v for n, v in values.items() if n not in self.excludes[node]), default=0.)
            loss = max(loss, best - fallback)
        return loss

    def site_score(self, node):
        seat = self.snake.index(self.color)
        if self.color in self.first:
            first = self.first[self.color]
            return (self.economy.pair[first, node]
                    + .85 * self.economy.early_build_readiness(first, seat, len(self.snake) // 2)[node]
                    + .65 * self.expansion_denial(node))
        potential = self.economy.pair[node] + .85 * self.economy.early_build_readiness(node, seat, len(self.snake) // 2)
        values = []
        for style in range(len(self.economy.styles)):
            remaining = self.replies(len(self.board.buildings) + 1,
                                     self.available - self.excludes[node],
                                     {**self.first, self.color: node}, style)
            if remaining:
                values.append(max(potential[n] for n in remaining))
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
