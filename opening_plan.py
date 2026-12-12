"""Opening draft search using public terrain, snake order and independent rival preferences."""
from functools import cached_property, lru_cache

import numpy as np
from catanatron.models.enums import RESOURCES


def build_capacity(income, ratios, recipe):
    """Repeatable build bundles per 36 rolls, after paying their export costs."""
    production = 36 * income
    low = np.zeros(production.shape[:-1])
    high = production.sum(axis=-1) / sum(recipe)
    for _ in range(10):
        middle = (low + high) / 2
        balance = production - middle[..., None] * recipe
        funded = (np.maximum(balance, 0) / ratios).sum(axis=-1) >= np.maximum(-balance, 0).sum(axis=-1)
        low = np.where(funded, middle, low)
        high = np.where(funded, high, middle)
    return low


PORT_CAPACITY_WEIGHT = 0.12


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
        self.expansion_rows = {}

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
        # Match the local-production component of the real return pick. Each
        # row discounts resources the first settlement already produces.
        local_weights = np.array([1.02, 1., .85, 1.35, 1.26]) * (
            1 + .24 * (12 - tile_supply) / np.maximum(8, tile_supply))
        new_numbers = ~numbers[:, None, :] & numbers[None, :, :]
        self.local_return = (local_weights / (1 + 3.5 * rates)) @ rates.T
        self.local_return += .09 * (new_numbers * pips).sum(axis=2) / 36
        self.local_return += .013 * (rates[:, [0, 1, 3]] > 0).sum(axis=1)[None, :]
        surplus = np.maximum(0, income - .08)
        self.local_return += (surplus * (1 / exports - 1 / port_rates[:, None, :])).sum(axis=2)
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

        # Compare the same pair with its ports and with ordinary bank access.
        # A wheat port can only export wheat left after the chosen builds.
        recipes = ((0, 0, 1, 3, 4), (2, 2, 1, 1, 0))
        with_port = np.maximum.reduce([build_capacity(income, exports, cost) for cost in recipes])
        with_bank = np.maximum.reduce([build_capacity(income, 4, cost) for cost in recipes])
        port_gain = with_port - with_bank
        # A plausible first city can turn concentration into an export engine.
        # Discount this branch by the opening hand's projected city shortfall.
        city_balance = starting[None, :, :] + 12 * income - (0, 0, 0, 2, 3)
        imports = np.maximum(0, -city_balance).sum(axis=-1)
        exports_available = (np.maximum(0, city_balance) / exports).sum(axis=-1)
        city_weight = .5 * np.exp(-np.maximum(0, imports - exports_available))
        upgrade = np.where((self.first[:, None] >= self.first[None, :])[..., None],
                           rates[:, None, :], rates[None, :, :])
        upgraded = income + upgrade
        city_ports = np.maximum.reduce([build_capacity(upgraded, exports, cost) for cost in recipes])
        city_bank = np.maximum.reduce([build_capacity(upgraded, 4, cost) for cost in recipes])
        self.pair += PORT_CAPACITY_WEIGHT * ((1 - city_weight) * port_gain
                                             + city_weight * (city_ports - city_bank))

        # Alternate opponent models for uncertain future picks. Some players
        # maximize raw pips; others favor the ore/wheat/dev-card economy.
        raw = rates.sum(axis=1)
        self.styles = (
            (self.first, self.pair),
            (raw, raw[:, None] + raw[None, :] + .025 * variety),
            (self.first + .6 * rates[:, 3:].sum(axis=1),
             self.pair + .6 * income[:, :, 3:].sum(axis=2)),
        )


    def expansion_chance(self, first, rolls, roads):
        """Probability of funding the whole route by this roll for each return pick."""
        key = (first, rolls, roads)
        if key not in self.expansion_rows:
            income = self.futures[:, rolls - 1]
            hand = self.starting + income + income[:, first:first + 1]
            balance = hand - (1 + roads, 1 + roads, 1, 1, 0)
            ratios = np.minimum(self.port_rates[first], self.port_rates)
            imports = np.maximum(-balance, 0).sum(axis=-1)
            exports = (np.maximum(balance, 0) // ratios).sum(axis=-1)
            self.expansion_rows[key] = (exports >= imports).mean(axis=0)
        return self.expansion_rows[key]

    def early_build_readiness(self, first, seat, players, paid_roads=1):
        """Value each return site at the first three opportunities to build."""
        key = (first, seat, players, paid_roads)
        if key in self.tempo_rows:
            return self.tempo_rows[key]
        score = np.zeros(len(self.first))
        ratios = np.minimum(self.port_rates[first], self.port_rates)
        goals = (((0, 0, 0, 2, 3), 1.), ((1 + paid_roads, 1 + paid_roads, 1, 1, 0), .90), ((0, 0, 1, 1, 1), .38))
        for turn, weight in ((seat, .42), (seat + players, .36), (seat + 2 * players, .22)):
            income = self.futures[:, turn]
            hand = income[:, first:first + 1] + income + self.starting
            readiness = np.zeros(hand.shape[:2])
            for cost, value in goals:
                balance = hand - np.asarray(cost, dtype=np.int16)
                shortage = np.maximum(-balance, 0).sum(axis=-1)
                exports = (np.maximum(balance, 0) // ratios).sum(axis=-1)
                missing = np.maximum(0, shortage - exports)
                # A complete build can be made against a table refusing every
                # domestic offer. Fractional progress still values flexible pairs.
                ready = value / (1 + missing) + .18 * value * (missing == 0)
                readiness = np.maximum(readiness, ready)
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

    @cached_property
    def scenarios(self):
        # Infer each seat separately from its first public pick. Reconstruct the
        # alternatives it actually had rather than judging it against taken sites.
        order = self.snake[:len(self.snake)//2]
        legal = set(self.board.map.land_nodes)
        probabilities = {actor: np.array([.55, .25, .20]) for actor in order}
        observed = set()
        for node, (actor, _) in self.board.buildings.items():
            if actor in observed:
                break  # Only first picks reveal stand-alone preferences.
            observed.add(actor)
            scores = [first for first, _ in self.economy.styles]
            regret = [max(first[n] for n in legal) - first[node] for first in scores]
            weights = probabilities[actor] * np.exp(-np.array(regret) / .045)
            probabilities[actor] = weights / weights.sum()
            legal.difference_update({node, *self.board.buildable_subgraph[node]})
        # Stratified deterministic samples. Different strides allow two rivals
        # to value the same board differently within one simulated draft.
        return [tuple(min(2, int(np.searchsorted(probabilities[actor].cumsum(),
                           ((sample * (seat + 1) + 2 * seat) % 7 + .5) / 7)))
                      for seat, actor in enumerate(order)) for sample in range(7)]

    def ranking(self, color, placed, style):
        first, pair = self.economy.styles[style]
        if color not in placed:
            return first
        node = placed[color]
        return self.economy.local_return[node] + .32 * pair[node]

    def replies(self, start, remaining, placed, styles, until_own=True):
        for actor in self.snake[start:]:
            if until_own and actor == self.color:
                break
            if not remaining:
                break
            scores = self.ranking(actor, placed, styles[self.snake.index(actor)])
            pick = max(remaining, key=lambda n: (scores[n], -n))
            placed[actor] = pick
            remaining = remaining - self.excludes[pick]
        return remaining

    def return_options(self, node):
        """Best surviving second settlement in each simulated intervening draft."""
        seat = self.snake.index(self.color)
        score = (self.economy.local_return[node] + .32 * (self.economy.pair[node]
                 + .85 * self.economy.early_build_readiness(node, seat, len(self.snake)//2)))
        options = []
        for styles in self.scenarios:
            available = self.replies(len(self.board.buildings) + 1,
                                     self.available - self.excludes[node],
                                     {**self.first, self.color: node}, styles)
            if available:
                pick = max(available, key=lambda n: (score[n], -n))
                options.append((pick, score[pick]))
        return options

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

    def expansion_roads(self, node):
        """Paid roads needed after choosing a return site and its free road.

        Price a second paid road when all direct corridors are closed. The
        forecast is capped at two; future setup picks can still close a site.
        """
        board = self.board
        sites = self.available - self.excludes[node]
        if sites.intersection(board.buildable_node_ids(self.color)):
            return 0
        if any(sites.intersection(edge) for edge in board.buildable_edges(self.color)):
            return 1
        for middle in board.buildable_subgraph[node]:
            if middle in board.buildings or board.get_edge_color((node, middle)):
                continue
            if any(end in sites and not board.get_edge_color((middle, end))
                   for end in board.buildable_subgraph[middle]):
                return 1
        return 2

    def funded_expansion(self, node):
        # Project a third settlement through either starting network. Value
        # alternate sites by the best single build we can actually reach.
        first = self.first[self.color]
        sites = self.available - self.excludes[node]
        direct = sites.intersection(self.board.buildable_node_ids(self.color))
        one_road = {end for edge in self.board.buildable_edges(self.color) for end in edge if end in sites}
        for middle in self.board.buildable_subgraph[node]:
            if middle in self.board.buildings or self.board.get_edge_color((node, middle)):
                continue
            one_road.update(end for end in self.board.buildable_subgraph[middle]
                            if end in sites and self.board.get_edge_color((middle, end)) is None)
        best = 0.
        for roads, targets in ((0, direct), (1, one_road - direct)):
            if targets:
                # The smaller of the two marginal values discounts a resource
                # already well supplied by either of our initial settlements.
                value = max(min(self.economy.local_return[first, end],
                                self.economy.local_return[node, end]) for end in targets)
                chance = self.economy.expansion_chance(first, 8, roads)[node]
                best = max(best, value * chance)
        return best

    def site_score(self, node):
        seat = self.snake.index(self.color)
        if self.color in self.first:
            first = self.first[self.color]
            return (self.economy.pair[first, node]
                    + .85 * self.economy.early_build_readiness(
                        first, seat, len(self.snake) // 2, self.expansion_roads(node))[node]
                    + .65 * self.expansion_denial(node)
                    + .35 * self.funded_expansion(node))
        options = self.return_options(node)
        if not options:
            return self.economy.first[node]
        # Convert the real return-pick utility back to the first-pick scale.
        return (.24 * self.economy.first[node]
                + sum(value for _, value in options) / (.55 * len(options)))

    @cached_property
    def surviving_sites(self):
        return [self.replies(len(self.board.buildings), self.available, self.first.copy(), styles, False)
                for styles in self.scenarios]

    def road_score(self, edge, land):
        # The opening road always touches a settlement. Its next road must
        # reach a legal intersection after the rest of the placement draft.
        for end in set(edge) - land.network - self.board.buildings.keys():
            candidates = {n for n in self.board.buildable_subgraph[end]
                          if n in self.available and n not in land.network
                          and self.board.get_edge_color((end, n)) is None}
            if candidates:
                baseline = max(land.site(n) for n in candidates)
                surviving = self.surviving_sites
                forecast = sum(max((land.site(n) for n in candidates & sites), default=0.)
                               for sites in surviving) / len(surviving)
                # A model can miss a rival's return pick. Give the best
                # unblocked route a small prior even if all drafts close it.
                return .8 * forecast + .2 * baseline
        return 0.
