"""Value Catan building sites, expansion paths and the next affordable build."""
from functools import cached_property, lru_cache

from catanatron.models.enums import ActionType as T, RESOURCES

from .opening_plan import OpeningDraft
from .production_forecast import RoundForecast
from .intelligence import finish_features, finish_probability

CITY = (0, 0, 0, 2, 3)
SETTLEMENT = (1, 1, 1, 1, 0)
DEVELOPMENT = (0, 0, 1, 1, 1)
ROAD_SETTLEMENT = (2, 2, 1, 1, 0)
ROAD = (1, 1, 0, 0, 0)


@lru_cache(maxsize=32)
def terrain_weights(game_map):
    pips = dict.fromkeys(RESOURCES, 0)
    for tile in game_map.land_tiles.values():
        if tile.resource:
            pips[tile.resource] += 6 - abs(7 - tile.number)
    # A bottleneck on this island makes a reliable source more valuable.
    return {r: weight * (1 + .24 * (12 - pips[r]) / max(8, pips[r]))
            for r, weight in zip(RESOURCES, (1.103, 1.08, 0.875, 1.325, 1.225))}


class LandPlan:
    def __init__(self, color, hand, board, table, production):
        self.color = color
        self.hand = hand
        self.board = board
        self.table = table
        self.production = production
        self.own = {n: kind for n, (c, kind) in board.buildings.items() if c == color}
        self.settlements = sum(b == "SETTLEMENT" for b in self.own.values())
        self.cities = len(self.own) - self.settlements
        self.ports = board.get_player_port_resources(color)
        self.sites = board.buildable_node_ids(color)
        self._site_values = {}
        self._road_awards = {}
        self._capture_boards = {}
        self._retake_risks = {}
        self._followups = {}
        self.initial = getattr(table, "initial", False)

    @cached_property
    def network(self):
        return set(self.own).union(*self.board.find_connected_components(self.color))

    @cached_property
    def rival_sites(self):
        return {n for s in self.table.seats if s.color != self.color
                for n in self.board.buildable_node_ids(s.color)}

    @cached_property
    def dice(self):
        return {t.number for n in self.own for t in self.board.map.adjacent_tiles[n] if t.resource}

    def port_gain(self, node):
        rates = self.board.map.node_production[node]
        for resource, nodes in self.board.map.port_nodes.items():
            if node not in nodes or resource in self.ports:
                continue
            # Discount the first copy: it is more likely to go into a build.
            surplus = {r: max(0., self.production[r] + rates[r] - .08) for r in RESOURCES}
            if resource:
                old_rate = 3 if None in self.ports else 4
                return surplus[resource] * (1 / 2 - 1 / old_rate)
            return sum(n / 12 for r, n in surplus.items() if r not in self.ports)
        return 0.

    def site(self, node):
        if node not in self._site_values:
            rates = self.board.map.node_production[node]
            weights = terrain_weights(self.board.map)
            value = sum(weights[r] * p / (1 + 3.5 * self.production[r]) for r, p in rates.items())
            numbers = {t.number for t in self.board.map.adjacent_tiles[node] if t.resource}
            value += .09 * sum(6 - abs(7 - n) for n in numbers - self.dice) / 36
            self._site_values[node] = value + self.port_gain(node)
        return self._site_values[node]

    @cached_property
    def draft(self):
        return OpeningDraft(self.board, self.color, self.table.seats)

    @cached_property
    def blocked_income(self):
        # Discount congested high-pip hexes more heavily: those hexes
        # suppress several cards when rivals move the robber.
        costs = {}
        for coord, tile in self.board.map.land_tiles.items():
            if not tile.resource:
                continue
            pips = 6 - abs(7-tile.number)
            own = shared = 0
            for node in tile.nodes.values():
                building = self.board.buildings.get(node)
                if building:
                    units = 2 if building[1] == "CITY" else 1
                    if building[0] == self.color:
                        own += units
                    else:
                        shared += units
            targeted = min(.46,.05 * pips * (own + .5 + .25 * shared))
            if coord == self.board.robber_coordinate:
                targeted += .24
            costs[tile] = targeted * pips / 36
        return costs

    @cached_property
    def defensive_sites(self):
        """Value closing a rival's last direct settlement when it could end the game."""
        if self.table.target_points != 10 or len(self.table.seats) != 4 or self.initial:
            return {}
        seats = list(self.table.seats)
        order = [s.color for s in seats]
        if self.color not in order:
            return {}
        result = {}
        army_target = max([3] + [s.knights + 1 for s in seats if s.has_army])
        for seat in seats:
            forecast = seat.forecast
            if seat.color == self.color or seat.points + min(seat.dev_count, 5) < 9 or not forecast:
                continue
            if not any(cost == SETTLEMENT for cost, _ in forecast.routes):
                continue
            sites = self.board.buildable_node_ids(seat.color)
            if not sites:
                continue
            # To remove the route, every alternative must disappear under the
            # distance rule. Occupying a rival's second-choice site alone buys no time.
            banned = set.intersection(*({n, *self.board.buildable_subgraph[n]} for n in sites))
            if not banned:
                continue
            ready = 1 / (1 + forecast.delay(forecast.hand, SETTLEMENT) / 4)
            alternatives = [cost for cost, _ in forecast.routes if cost != SETTLEMENT]
            # A rival can still buy a road and head for a different site.
            alternatives.append(ROAD_SETTLEMENT)
            fallback = max(1 / (1 + forecast.delay(forecast.hand, cost) / 4) for cost in alternatives)
            if fallback >= ready:
                continue
            distance = (order.index(seat.color) - order.index(self.color)) % len(seats)
            chance = finish_probability(finish_features(seat, army_target, distance))
            for node in banned:
                result[node] = max(result.get(node, 0.), chance * (ready - fallback))
        return result

    def building_gain(self, kind, node):
        income = self.site(node) - (self.port_gain(node) if kind == T.BUILD_CITY else 0)
        if kind == T.BUILD_SETTLEMENT:
            income += self.defensive_sites.get(node, 0.)
        return income - .85 * sum(self.blocked_income.get(t, 0.) for t in self.board.map.adjacent_tiles[node])

    @cached_property
    def competing_builds(self):
        # A single wheat can commit this turn to either project. Forecast the
        # next purchase only when both are legal and they cannot both be paid.
        return (not self.initial and 4 <= self.table.own_points <= self.table.target_points - 3
                and self.sites and 0 < self.settlements < 5 and self.cities < 4
                and all(h >= max(c, s) for h, c, s in zip(self.hand, CITY, SETTLEMENT))
                and any(h < c + s for h, c, s in zip(self.hand, CITY, SETTLEMENT)))

    def followup_chance(self, kind, node):
        if not self.competing_builds:
            return 0.
        key = kind, node
        if key not in self._followups:
            board = self.board.copy()
            if kind == T.BUILD_CITY:
                board.build_city(self.color, node)
                cost, next_cost = CITY, SETTLEMENT
                # A rival settling on or beside every available site can
                # prevent the follow-up even if the required cards arrive.
                access = .4 if all(self.contested(n) for n in self.sites) else 1.
            else:
                board.build_settlement(self.color, node)
                cost, next_cost, access = SETTLEMENT, CITY, 1.
            hand = tuple(h - n for h, n in zip(self.hand, cost))
            rolls = max(1, len(self.table.seats))
            self._followups[key] = access * RoundForecast(board, self.color, rolls).chance(hand, next_cost)
        return self._followups[key]

    def road_retake(self, board):
        """Estimate whether a rival can pay for a legal one- or two-road reply."""
        roads = frozenset(e for e, c in board.roads.items() if c == self.color and e[0] < e[1])
        blockers = frozenset(n for n, (c, _) in board.buildings.items() if c == self.color)
        key = board.road_length, roads, blockers
        if key in self._retake_risks:
            return self._retake_risks[key]
        worst = 0.
        for rival in self.table.seats:
            if rival.color == self.color or rival.hand_size < 2 or not rival.holdings:
                continue
            used = sum(c == rival.color for c in board.roads.values()) // 2
            if used + 2 <= board.road_length or used >= 15:
                continue
            material = min(rival.holdings[:2])
            if material <= 0:
                continue
            seconds = []
            # Joined components can add several edges to the trail in one
            # move. Check every first edge before spending a bounded second layer.
            for edge in sorted(board.buildable_edges(rival.color)):
                trial = board.copy()
                trial.build_road(rival.color, edge)
                if trial.road_color == rival.color:
                    worst = max(worst, min(1., material))
                    break
                if used == 14 or material <= 1.:
                    continue
                network = set().union(*trial.find_connected_components(rival.color))
                length = trial.road_lengths[rival.color]
                for following in trial.buildable_edges(rival.color):
                    joins = all(n in network for n in following)
                    if joins or length >= board.road_length:
                        seconds.append((joins, length, following, trial))
            else:
                seconds.sort(key=lambda x: (-x[0], -x[1], x[2]))
                for _, _, edge, trial in seconds[:64]:
                    attempt = trial.copy()
                    attempt.build_road(rival.color, edge)
                    if attempt.road_color == rival.color:
                        worst = max(worst, min(1., material - 1.))
                        break
        self._retake_risks[key] = worst
        return worst

    def opening_site(self, node):
        # Anchor the forecast to the immediate production we can secure. As
        # additional seats pick before us, their replies become less certain.
        local = self.site(node)
        if self.own:
            resources = {t.resource for t in self.board.map.adjacent_tiles[node]}
            local += .013 * len(resources.intersection(("WOOD", "BRICK", "WHEAT")))
            return local + .32 * self.draft.site_score(node)
        picks = max(0, 2 * (len(self.table.seats) - 1 - len(self.board.buildings)))
        return local + self.draft.site_score(node) / (1.5 + .35 * picks)

    def contested(self, node):
        # Settling on either the target or a neighboring intersection can cut it off.
        return node in self.rival_sites or any(n in self.rival_sites
                                              for n in self.board.buildable_subgraph[node])

    @cached_property
    def extra_road_discount(self):
        # If another legal edge already reaches a site, compare paying for a
        # house through each corridor after one more round of production.
        # Some future value remains beyond that horizon even with no trade.
        if self.sites or self.expansion_cost() != ROAD_SETTLEMENT:
            return 1.
        forecast = RoundForecast(self.board, self.color, max(1, len(self.table.seats)))
        soon = forecast.chance(self.hand, ROAD_SETTLEMENT)
        later = forecast.chance(self.hand, (3, 3, 1, 1, 0))
        return .25 + .75 * (.1 + later) / (.1 + soon)

    def road_value(self, edge, paid=False):
        best = 0.
        for end in set(edge) - self.network - self.board.buildings.keys():
            if end in self.board.board_buildable_ids:
                best = max(best, self.site(end) * (.78 if self.contested(end) else 1))
            for nxt in self.board.buildable_subgraph[end]:
                if (nxt in self.network or nxt not in self.board.board_buildable_ids
                        or self.board.get_edge_color((end, nxt)) is not None):
                    continue
                survival = .56 * (self.extra_road_discount if paid else 1.)
                if self.contested(nxt):
                    survival *= .55
                if self.initial:
                    # More settlement placements remain after an early first road.
                    remaining = 2 * len(self.table.seats) - len(self.board.buildings)
                    survival /= 1 + remaining * self.site(nxt) * .13
                best = max(best, survival * self.site(nxt))
        return best

    @cached_property
    def roads_used(self):
        return sum(c == self.color for c in self.board.roads.values()) // 2

    @cached_property
    def race(self):
        points = max([self.table.own_points] +
                     [s.points for s in self.table.seats if s.color != self.color])
        return points >= self.table.target_points - 3

    def can_join_roads(self, edge):
        # A bridge can add several existing roads to the same trail. The
        # bridge may be the second free road rather than the first.
        if all(n in self.network for n in edge):
            return True
        return any(n in self.network and n not in edge and
                   self.board.get_edge_color((end, n)) is None
                   for end in set(edge) - self.network - self.board.buildings.keys()
                   for n in self.board.buildable_subgraph[end])

    def road_distance(self, edge):
        """How many further roads to capture the award: zero, one, or unknown."""
        board = self.board
        target = max(5, board.road_length + 1)
        current = board.road_lengths.get(self.color, 0)
        if (board.road_color == self.color or self.roads_used + 2 < target
                or (current + 2 < target and not self.can_join_roads(edge))):
            return None
        if edge not in self._road_awards:
            trial = board.copy()
            trial.build_road(self.color, edge)
            distance = None
            if trial.road_color == self.color:
                self._capture_boards[edge] = trial
                distance = 0
            elif self.roads_used < 14:
                near_award = trial.road_lengths[self.color] >= target - 1
                for following in trial.buildable_edges(self.color):
                    if not near_award and not (set(following).intersection(edge)
                            and all(n in self.network or n in edge for n in following)):
                        continue
                    attempt = trial.copy()
                    attempt.build_road(self.color, following)
                    if attempt.road_color == self.color:
                        self._capture_boards[edge] = attempt
                        distance = 1
                        break
            self._road_awards[edge] = distance
        return self._road_awards[edge]

    @cached_property
    def award_line(self):
        """A shortest verified one- or two-edge capture and its resulting board."""
        target = max(5, self.board.road_length + 1)
        if (self.board.road_color == self.color or self.roads_used >= 15
                or self.roads_used + 2 < target):
            return None
        two_roads = None
        for edge in sorted(self.board.buildable_edges(self.color)):
            distance = self.road_distance(edge)
            if distance == 0:
                return ROAD, self._capture_boards[edge]
            if distance == 1 and two_roads is None:
                two_roads = (2, 2, 0, 0, 0), self._capture_boards[edge]
        return two_roads

    @property
    def award_cost(self):
        return self.award_line[0] if self.award_line else None

    def road_award(self, edge):
        return 2 if self.road_distance(edge) == 0 else 0

    def expansion_cost(self):
        """Only include settlement paths that connect to an open intersection."""
        if self.roads_used >= 15:
            return None
        reachable_in_two = False
        for edge in self.board.buildable_edges(self.color):
            for end in set(edge) - self.network - self.board.buildings.keys():
                if end in self.board.board_buildable_ids:
                    return ROAD_SETTLEMENT
                if not reachable_in_two and self.roads_used < 14:
                    reachable_in_two = any(
                        n in self.board.board_buildable_ids and n not in self.network
                        and self.board.get_edge_color((end, n)) is None
                        for n in self.board.buildable_subgraph[end])
        return (3, 3, 1, 1, 0) if reachable_in_two else None

    @cached_property
    def goals(self):
        unseen = self.table.unseen_development
        rival_cards = sum(s.dev_count for s in self.table.seats if s.color != self.color)
        deck_available = not unseen or sum(unseen) > rival_cards
        options = [(DEVELOPMENT, 1.)] if deck_available else []
        if self.settlements and self.cities < 4:
            site_yield = max(sum(self.board.map.node_production[n].values()) for n, b in self.own.items() if b == "SETTLEMENT")
            options.append((CITY, 2.25 + (.25 if self.race else .8 * site_yield)))
        expansion = None
        if self.settlements < 5:
            if self.sites:
                expansion = SETTLEMENT
                urgency = .22 if any(self.contested(n) for n in self.sites) else 0
                options.append((SETTLEMENT, 2.1 + urgency))
            else:
                expansion = self.expansion_cost()
                if expansion:
                    options.append((expansion, 1.65 if self.race else 1.8))
        # When highways cannot reach another settlement, or the two award
        # points win immediately, price a verified capture in today's market.
        wins_with_award = self.table.own_points + 2 >= self.table.target_points
        consider_award = wins_with_award or expansion is None or not deck_available
        if not self.initial and consider_award and self.award_line:
            cost, board = self.award_line
            value = 3.5 if wins_with_award else 2.5 - 1.4 * self.road_retake(board)
            options.append((cost, value))
        # With no feasible build, hand valuation still prices useful reserves.
        return options or [((0, 0, 0, 0, 0), 1.)]

    @cached_property
    def goal(self):
        def turns_per_benefit(option):
            cost, benefit = option
            # Multiple missing resources accumulate in parallel.
            waits = [max(0, n-h) / (.09 + self.production[r])
                     for n, h, r in zip(cost, self.hand, RESOURCES)]
            return (.8 + max(waits) + .35 * sum(waits)) / benefit
        return min(self.goals, key=turns_per_benefit)[0]

    def score(self, action, free_road=False):
        kind, node = action.action_type, action.value
        if kind == T.BUILD_ROAD:
            if self.initial:
                return self.draft.road_score(node, self)
            value = self.road_value(node, paid=not free_road)
            distance = self.road_distance(node)
            if distance == 0:
                award = 2
                if self.table.own_points + award >= self.table.target_points:
                    return 100
                trial = self.board.copy()
                trial.build_road(self.color, node)
                return 26 - 10 * self.road_retake(trial) + value
            if distance == 1 and (free_road or self.race or self.hand[0] >= 2 and self.hand[1] >= 2):
                return 10 + value
            if not value or self.sites or self.settlements == 5:
                return -1 + value
            if self.goal == CITY and sum(self.hand) <= 7:
                return -.5 + value
            return 3 + value
        if self.initial:
            return self.opening_site(node)
        win = self.table.own_points + 1 >= self.table.target_points
        if kind == T.BUILD_CITY:
            # Upgrading an existing settlement doesn't acquire its port again.
            base = 21 + 5 * self.building_gain(kind, node)
        else:
            base = 20.5 + 5 * self.building_gain(kind, node) + 1.75 * self.contested(node)
        return base + 3 * self.followup_chance(kind, node) + (100 if win else 0)
