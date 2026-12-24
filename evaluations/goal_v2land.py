"""Auction return-pick experiment. Distinguish synchronized and blockable income."""
from catanatron.models.enums import ActionType as T, RESOURCES

from bots.intelligence import production_rates
from bots.land_strategy import LandPlan
from bots.trade_policy import PublicSeat, TradeTable
from .goal_auction import Candidate as Auction


def return_adjustment(first, second):
    """Return a small correction to Auction's prior, measured in cards per roll."""
    # The second settlement pays immediately, including duplicated resources.
    # Price a guaranteed opening card at about one extra pip of production.
    value = 1.25 * (len(second) - 3)
    for tile in second:
        pips = 6 - abs(7 - tile.number)
        if tile in first:
            # One robber now disables two of our payouts. The prior already
            # discounts repeated resources, so charge only part of this risk.
            value -= .4 * pips
        elif any(other.number == tile.number for other in first):
            # Different hexes can pay together without that double exposure.
            # Offset the variety bonus and give a small premium for a burst.
            value += .24 * pips
    return value / 36


class Candidate(Auction):
    LABEL = "Auction return settlement"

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

        def yields(node):
            return tuple(t for t in s.board.map.adjacent_tiles[node] if t.resource)

        first = yields(next(iter(land.own)))
        return max(playable_actions, key=lambda a: land.score(a) + return_adjustment(first, yields(a.value)))
