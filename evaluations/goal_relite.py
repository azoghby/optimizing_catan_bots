"""First-pick experiment, using the paired road income seen in top OpenHex drafts."""
from catanatron.models.enums import ActionType as T, RESOURCES

from bots.land_strategy import LandPlan
from bots.trade_policy import PublicSeat, TradeTable
from .goal_v2sites import Candidate as Sites


def expansion_credit(rates):
    """A road consumes one of each. A second source of the same card is less flexible."""
    wood, brick = rates["WOOD"], rates["BRICK"]
    return .40 * min(wood, brick) + .10 * (wood + brick) + .08 * rates["SHEEP"]


class Candidate(Sites):
    LABEL = "Auction V2 paired opening"

    def decide(self, game, playable_actions):
        s = game.state
        if (not s.is_initial_build_phase or len(s.colors) != 4 or game.vps_to_win != 10
                or playable_actions[0].action_type != T.BUILD_SETTLEMENT
                or len(s.board.buildings) >= 4
                or any(owner == self.color for owner, _ in s.board.buildings.values())):
            return super().decide(game, playable_actions)

        self.last_search = None
        seats = tuple(PublicSeat(c, 0, 0) for c in s.colors)
        table = TradeTable(seats, self.color, initial=True)
        land = LandPlan(self.color, (0,) * 5, s.board, table, dict.fromkeys(RESOURCES, 0))
        return max(playable_actions, key=lambda a: land.score(a) +
                   expansion_credit(s.board.map.node_production[a.value]))
