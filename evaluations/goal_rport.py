"""Auction V2 return pick. Preserve both a city and an expansion option."""
from functools import lru_cache

import numpy as np
from catanatron.models.enums import ActionType as T, RESOURCES

from bots.intelligence import production_rates
from bots.land_strategy import CITY, LandPlan
from bots.trade_policy import PublicSeat, TradeTable
from .goal_v2land import return_adjustment
from .goal_v2sites import Candidate as Sites


@lru_cache(maxsize=1)
def roll_counts():
    """Use the same fair-dice paths at every candidate site, independent of game RNG."""
    dice = np.random.default_rng(518360).integers(1, 7, (1024, 24, 2)).sum(axis=-1)
    paths = np.stack([np.stack([(dice[:, :h] == n).sum(axis=1) for n in range(13)], axis=-1)
                      for h in (12, 24)]).astype(np.int16)
    paths.flags.writeable = False
    return paths


def funded(hand, cost, prices):
    """Pay for the recipe first. Only whole surplus lots can replace a missing card."""
    balance = hand - np.asarray(cost, dtype=np.int16)
    lots = (np.maximum(balance, 0) // prices).sum(axis=-1)
    return lots >= np.maximum(-balance, 0).sum(axis=-1)


def options(hand, prices, roads):
    """Measure freedom to choose either build from one hand, before spending."""
    city = funded(hand, CITY, prices)
    expansion = funded(hand, (1+roads, 1+roads, 1, 1, 0), prices)
    early = (city[0] | expansion[0]).mean()
    flexible = (city[1] & expansion[1]).mean()
    return float(early), float(flexible)


def forecast(land, node):
    first = next(iter(land.own))
    board = land.board
    payout = np.zeros((13, 5), dtype=np.int16)
    for site in (first, node):
        for tile in board.map.adjacent_tiles[site]:
            if tile.resource:
                payout[tile.number, RESOURCES.index(tile.resource)] += 1
    economy = land.draft.economy
    hand = economy.starting[node] + roll_counts() @ payout
    prices = np.minimum(economy.port_rates[first], economy.port_rates[node])
    return options(hand, prices, land.draft.expansion_roads(node))


def rank(land, actions):
    """Retain Sites' score, in pips. Skip alternatives outside the bonus bound."""
    def tiles(node):
        return tuple(t for t in land.board.map.adjacent_tiles[node] if t.resource)

    first = tiles(next(iter(land.own)))
    prior = {a: 36 * (land.score(a) + return_adjustment(first, tiles(a.value))) for a in actions}
    best = max(prior.values())
    scores = {}
    for action, score in prior.items():
        if score >= best - 6:
            early, flexible = forecast(land, action.value)
            scores[action] = score + 2 * early + 4 * flexible
    return max(scores, key=scores.get)


class Candidate(Sites):
    LABEL = "Auction V2 flexible return"

    def decide(self, game, playable_actions):
        s = game.state
        if (not s.is_initial_build_phase or len(s.colors) != 4 or game.vps_to_win != 10
                or playable_actions[0].action_type != T.BUILD_SETTLEMENT
                or not 4 <= len(s.board.buildings) < 8):
            return super().decide(game, playable_actions)

        self.last_search = None
        seats = tuple(PublicSeat(c, 0, 0) for c in s.colors)
        table = TradeTable(seats, self.color, initial=True)
        rates = dict(zip(RESOURCES, production_rates(s.board, s.colors)[self.color]))
        land = LandPlan(self.color, (0,) * 5, s.board, table, rates)
        if len(land.own) != 1:
            return super().decide(game, playable_actions)
        return rank(land, playable_actions)
