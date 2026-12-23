"""Auction opening experiment. Model the table that will supply the first build."""

from functools import cached_property

import numpy as np
from catanatron.models.enums import ActionType as T, RESOURCES

from bots.intelligence import production_rates
from bots.land_strategy import CITY, DEVELOPMENT, ROAD_SETTLEMENT, LandPlan
from bots.opening_plan import OpeningDraft
from bots.trade_policy import PublicSeat, TradeTable
from .goal_auction import Candidate as Auction


def readiness(hand, rivals, ratios, cost):
    """Forecast a recipe after bank sales and at most one plausible domestic deal.

    Leading dimensions are completed drafts and common dice samples. Keep the
    bank lots intact. To import a missing card, we need the SAME rival to have a
    duplicate of it and to lack at least one of our uncommitted exports.
    """
    balance = hand - np.asarray(cost, dtype=np.int16)
    surplus = np.maximum(balance, 0)
    missing = np.maximum(-balance, 0).sum(axis=-1) - (surplus // ratios).sum(axis=-1)
    spare = surplus % ratios > 0
    buys = ((rivals == 0) & spare[..., None, :]).any(axis=-1)
    sells = ((rivals >= 2) & (balance < 0)[..., None, :]).any(axis=-1)
    partners = (buys & sells).sum(axis=-1)
    # A compatible hand need not translate to acceptance. Discount alternative
    # suppliers too, since dice, prior purchases and rival needs are correlated.
    return np.where(missing <= 0, 1., np.where(missing == 1, .55 * (partners > 0)
                                               + .15 * (partners > 1), 0.))


class MarketDraft(OpeningDraft):
    @cached_property
    def seat(self):
        return self.snake.index(self.color)

    @cached_property
    def homes(self):
        return tuple(n for n, (c, _) in self.board.buildings.items() if c == self.color)

    @cached_property
    def contested(self):
        return set().union(*(sites.keys() for sites in self.rival_expansions))

    @cached_property
    def known(self):
        # During setup these are public settlements in chronological order.
        return tuple(self.board.buildings)

    def complete(self, choice, styles):
        """Project all eight sites. Make our return pick before seeing later replies."""
        sequence = list(self.known)
        remaining = self.available
        placed = self.first.copy()
        for i in range(len(sequence), 8):
            actor = self.snake[i]
            if actor == self.color and choice is not None:
                n, choice = choice, None
            else:
                if actor == self.color:
                    first = placed[actor]
                    economy = self.economy
                    scores = economy.local_return[first] + .32 * (
                        economy.pair[first] + .85 * economy.early_build_readiness(first, self.seat, 4))
                else:
                    scores = self.ranking(actor, placed, styles[self.snake.index(actor)])
                n = max(remaining, key=lambda site: (scores[site], -site))
            sequence.append(n)
            remaining = remaining - self.excludes[n]
            placed[actor] = n
        return tuple(sequence), remaining

    def paths(self, home, edge=None):
        """Sites requiring one paid road, following the actual or proposed free road."""
        board = self.board
        exits = board.buildable_subgraph[home]
        fixed = [n for n in exits if board.get_edge_color((home, n)) == self.color]
        if edge and home in edge:
            fixed = [n for n in edge if n != home]
        return {target for n in fixed or exits if n not in board.buildings
                and board.get_edge_color((home, n)) in (None, self.color)
                for target in board.buildable_subgraph[n] if target in self.available
                and board.get_edge_color((n, target)) is None}

    def growth(self, first, second, remaining, edge):
        """Marginal income of an accessible third site, including a fallback."""
        sites = (self.paths(first, edge) | self.paths(second, edge)) & remaining
        values = self.economy.local_return
        gains = sorted((min(values[first, n], values[second, n])
                        * (.55 if n in self.contested else 1.) for n in sites), reverse=True)
        return sum(w * gain for w, gain in zip((1., .12), gains))

    def projection(self, actions):
        """Score every candidate against the same rival styles and dice sequences."""
        roads = actions[0].action_type == T.BUILD_ROAD
        drafts = {}
        rows, gains = [], []
        for action in actions:
            for styles in self.scenarios:
                seq, remaining = self.complete(None if roads else action.value, styles)
                rows.append(drafts.setdefault(seq, len(drafts)))
                gains.append(self.growth(seq[self.seat], seq[7 - self.seat], remaining,
                                         action.value if roads else None))

        # Each row has the four first sites and four second sites in player order.
        picks = np.asarray(list(drafts))
        first, second = picks[:, :4], picks[:, 7:3:-1]
        a, b = first[:, self.seat], second[:, self.seat]
        economy = self.economy
        ratios = np.minimum(economy.port_rates[a], economy.port_rates[b])[:, None, :]
        gain = np.asarray(gains)[:, None]
        value = np.zeros(len(rows))
        for turn, weight in ((1, .58), (3, .42)):
            # These are independent affordability snapshots, not accumulative
            # purchases. Roll index zero is the first seat's first roll.
            income = economy.futures[:, self.seat + 4 * turn].transpose(1, 0, 2)
            hands = income[first] + income[second] + economy.starting[second, None, :]
            own = hands[:, self.seat]
            rivals = np.delete(hands, self.seat, axis=1).swapaxes(1, 2)
            city = readiness(own, rivals, ratios, CITY)[rows]
            develop = readiness(own, rivals, ratios, DEVELOPMENT)[rows]
            expand = readiness(own, rivals, ratios, ROAD_SETTLEMENT)[rows]
            # A city doubles an existing site. A settlement yields only if a
            # corridor survived the draft. Developments are a cheaper fallback.
            upgrade = np.maximum(economy.first[a], economy.first[b])[rows, None]
            best = np.maximum.reduce((city * (.50 + 1.35 * upgrade),
                                      expand * (.50 * (gain > 0) + 1.45 * gain), .42 * develop))
            value += weight * best.mean(axis=1)
        # Reward a viable corridor even on futures where an earlier city wins.
        value += .35 * gain[:, 0]
        return value.reshape(len(actions), len(self.scenarios)).mean(axis=1)

    def choose(self, actions, land):
        # Preserve Auction's terrain, port and draft-denial priors. Screen out
        # dominated settlements before simulating the market for close calls.
        roads = actions[0].action_type == T.BUILD_ROAD
        prior = {a: land.score(a) for a in actions}
        shortlist = sorted(actions, key=prior.get, reverse=True)[:12]
        values = self.projection(shortlist)
        weight = .65 if roads else .30 if self.homes else .22
        return max(zip(shortlist, values), key=lambda pair: prior[pair[0]] + weight * pair[1])[0]


class Candidate(Auction):
    LABEL = "Auction opening market"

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
        draft = land.draft = MarketDraft(s.board, self.color, seats)
        return draft.choose(playable_actions, land)
