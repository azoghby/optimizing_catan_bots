"""Public draft experiment favoring productive pairs and reachable third sites."""

from functools import cached_property

from catanatron.models.enums import ActionType as T, RESOURCES

from bots.practice import Expert


class Access:
    def __init__(self, state, hero):
        board = self.board = state.board
        self.hero = hero
        self.order = tuple(state.colors)
        self.snake = self.order + self.order[::-1]
        self.first = {c: n for n, (c, _) in board.buildings.items()}
        self.homes = [n for n, (c, _) in board.buildings.items() if c == hero]
        self.legal = frozenset(board.board_buildable_ids)
        self.exclude = {n: frozenset(board.buildable_subgraph[n]) | {n}
                        for n in board.map.land_nodes}
        self.rates = {}
        self.numbers = {}
        self.cards = {}
        self.ports = {n: r for r, nodes in board.map.port_nodes.items() for n in nodes}
        for n in board.map.land_nodes:
            tiles = [t for t in board.map.adjacent_tiles[n] if t.resource]
            self.rates[n] = tuple(sum(6 - abs(7 - t.number) for t in tiles
                                      if t.resource == r) for r in RESOURCES)
            self.numbers[n] = frozenset(t.number for t in tiles)
            self.cards[n] = {t.resource for t in tiles}
        self.total = {n: sum(p) for n, p in self.rates.items()}
        self.racing = {n for c in self.order if c != hero
                       for e in board.buildable_edges(c) for n in e if n in self.legal}
        # Upper bound on any expansion gain. A new site can fill missing
        # resources and export the entire paired income through its port.
        supply = [max(values) for values in zip(*self.rates.values())]
        def bound(n):
            r = self.ports.get(n)
            if r is None:
                return 1.65 * self.total[n] + 1.5
            i = RESOURCES.index(r)
            return 1.65 * self.total[n] + .65 * (2 * supply[i] + self.rates[n][i])
        self.max_gain = max(map(bound, self.legal), default=0.)
        self._rankings = {}
        self._pairs = {}
        self._routes = {}

    def pair(self, a, b):
        """Expected income, usable coverage, roll diversity and initial cards."""
        if (a, b) in self._pairs:
            return self._pairs[a, b]
        pips = tuple(x + y for x, y in zip(self.rates[a], self.rates[b]))
        wood, brick, sheep, wheat, ore = pips
        # A single dot contributes only partial coverage. Beyond two dots,
        # production and matching inputs carry most of the marginal value.
        coverage = sum(w * min(2, p) for w, p in
                       zip((1.15, 1.15, .9, 1.45, 1.1), pips))
        # Full access avoids depending on a willing counterparty even when
        # one hex is slow. This still lets high-output port openings compete.
        coverage += 1. if all(pips) else 0.
        paired = .24 * min(wood, brick) + .16 * min(wheat, ore)
        numbers = self.numbers[a] | self.numbers[b]
        dice = sum(6 - abs(7 - n) for n in numbers)
        ports = {self.ports[n] for n in (a, b) if n in self.ports}
        # Export only production beyond what can go into ordinary purchases.
        exchange = sum(max(0, p - 3) * (.38 if r in ports else .13 if None in ports else 0)
                       for r, p in zip(RESOURCES, pips))
        hand = .22 * len(self.cards[b]) + .82 * ({"WOOD", "BRICK"} <= self.cards[b])
        value = sum(pips) + .12 * wheat + .07 * ore + .15 * dice + .35 * len(numbers) + coverage
        self._pairs[a, b] = value + paired + exchange + hand
        return self._pairs[a, b]

    @cached_property
    def styles(self):
        # Distinct public rival models. Even at the same table a player may
        # chase development while another wants a road and early settlement.
        return [(0, 0, 0, 0), (1, 1, 1, 1), (2, 2, 2, 2),
                (0, 1, 2, 0), (1, 2, 0, 1), (2, 0, 1, 2)]

    def project(self, first, style, finish=False):
        """Advance the remaining snake picks, stopping at our own return."""
        remaining = self.legal - self.exclude[first]
        placed = {**self.first, self.hero: first}
        start = len(self.board.buildings) + int(not self.homes)
        for actor in self.snake[start:]:
            if not remaining:
                break
            if actor == self.hero:
                if not finish:
                    break
                chosen = self.best_return(first, remaining)[1]
            else:
                preference = style[self.order.index(actor)]

                def rank(n):
                    w, b, s, g, o = self.rates[n]
                    score = self.total[n] if actor not in placed else self.pair(placed[actor], n)
                    return score + (0, .45 * (o + g), .35 * (w + b))[preference], -n

                key = placed.get(actor), preference
                if key not in self._rankings:
                    self._rankings[key] = sorted(self.legal, key=rank, reverse=True)
                chosen = next(n for n in self._rankings[key] if n in remaining)
            placed[actor] = chosen
            remaining = remaining - self.exclude[chosen]
        return remaining

    def routes(self, home):
        """Endpoints one paid road beyond a free road, respecting existing roads."""
        if home not in self._routes:
            board = self.board
            exits = board.buildable_subgraph[home]
            fixed = [mid for mid in exits if board.get_edge_color((home, mid)) == self.hero]
            self._routes[home] = {
                end for mid in fixed or exits if mid not in board.buildings
                and board.get_edge_color((home, mid)) in (None, self.hero)
                for end in board.buildable_subgraph[mid] if end in self.legal
                and board.get_edge_color((mid, end)) is None
            }
        return self._routes[home]

    def destination(self, n, homes):
        gain = self.total[n]
        for i, pips in enumerate(self.rates[n]):
            rate = sum(self.rates[h][i] for h in homes)
            if not rate:
                gain += .65 * pips
            if self.ports.get(n) == RESOURCES[i]:
                gain += .65 * max(0, rate + pips - 3)
        if n in self.ports and self.ports[n] is None:
            gain += 1.5
        return gain * (.65 if n in self.racing else 1.)

    def best_return(self, first, remaining):
        # Compare every pair. Only compute expansion gains for pairs close
        # enough to win, using the upper bound computed from the actual map.
        bound = .1 * self.max_gain
        best = (float("-inf"), None)
        for base, second in sorted(((self.pair(first, n), n) for n in remaining), reverse=True):
            if base + bound < best[0]:
                break
            sites = ((self.routes(first) | self.routes(second)) & remaining) - self.exclude[second]
            gain = max((self.destination(n, (first, second)) for n in sites), default=0.)
            best = max(best, (base + .1 * gain, second))
        return best

    def settlement(self, actions):
        if self.homes:
            chosen = self.best_return(self.homes[0], {a.value for a in actions})[1]
            return next(a for a in actions if a.value == chosen)

        def score(action):
            first = action.value
            if self.hero == self.order[-1]:
                # Consecutive snake picks permit exhaustive ordered pairs.
                return self.best_return(first, self.legal - self.exclude[first])[0]
            sets = [self.project(first, style) for style in self.styles]
            values = {s: self.best_return(first, s)[0] for s in set(sets)}
            mean = sum(values[s] for s in sets) / len(sets)
            return .75 * mean + .25 * min(values.values()) + .22 * self.total[first]

        return max(actions, key=score)

    def road(self, actions):
        surviving = [self.project(self.homes[0], style, finish=True) for style in self.styles]
        board = self.board
        known = {n for e in board.buildable_edges(self.hero) for n in e if n in self.legal}
        value = {n: self.destination(n, self.homes) * (.4 if n in known else 1.)
                 for n in self.legal}

        def score(a):
            sites = {n for mid in set(a.value) - board.buildings.keys()
                     for n in board.buildable_subgraph[mid] if n in self.legal
                     and board.get_edge_color((mid, n)) is None}
            # Prefer a fallback if several equally strong routes survive.
            def best(available):
                gains = sorted((value[n] for n in sites & available), reverse=True)
                return sum(x * w for x, w in zip(gains, (1., .2)))
            return .25 * best(self.legal) + .75 * sum(map(best, surviving)) / len(surviving)

        return max(actions, key=score)


class Candidate(Expert):
    LABEL = "Expert opening access"

    def decide(self, game, playable_actions):
        state = game.state
        if state.is_initial_build_phase and len(state.colors) == 4 and game.vps_to_win == 10:
            self.last_search = None
            draft = Access(state, self.color)
            if playable_actions[0].action_type == T.BUILD_SETTLEMENT:
                return draft.settlement(playable_actions)
            if playable_actions[0].action_type == T.BUILD_ROAD:
                return draft.road(playable_actions)
        return super().decide(game, playable_actions)
