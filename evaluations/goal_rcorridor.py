"""Align Sites' first-pick forecast with its existing second-pick incentives."""

from catanatron.models.enums import ActionType as T, RESOURCES

from bots.land_strategy import LandPlan
from bots.opening_plan import OpeningDraft
from bots.trade_policy import PublicSeat, TradeTable
from .goal_v2land import return_adjustment
from .goal_v2sites import Candidate as Sites


class AlignedDraft(OpeningDraft):
    """Retain the rival model. Only our own predicted return picks get the correction."""

    def return_options(self, node):
        seat = self.snake.index(self.color)
        economy = self.economy
        score = economy.local_return[node] + .32 * (
            economy.pair[node] + .85 * economy.early_build_readiness(node, seat, len(self.snake)//2)
        )
        tiles = self.board.map.adjacent_tiles
        first = tuple(t for t in tiles[node] if t.resource)
        remaining = self.available - self.excludes[node]
        for target in remaining:
            second = tuple(t for t in tiles[target] if t.resource)
            score[target] += return_adjustment(first, second)
        options = []
        for styles in self.scenarios:
            available = self.replies(len(self.board.buildings) + 1, remaining,
                                     {**self.first, self.color: node}, styles)
            if available:
                pick = max(available, key=lambda n: (score[n], -n))
                options.append((pick, score[pick]))
        return options


class Candidate(Sites):
    LABEL = "Auction V2 aligned opening"

    def decide(self, game, playable_actions):
        state = game.state
        if (not state.is_initial_build_phase or len(state.colors) != 4 or game.vps_to_win != 10
                or playable_actions[0].action_type != T.BUILD_SETTLEMENT
                or len(state.board.buildings) >= 4
                or any(owner == self.color for owner, _ in state.board.buildings.values())):
            return super().decide(game, playable_actions)

        self.last_search = None
        seats = tuple(PublicSeat(c, 0, 0) for c in state.colors)
        table = TradeTable(seats, self.color, initial=True)
        land = LandPlan(self.color, (0,) * 5, state.board, table, dict.fromkeys(RESOURCES, 0))
        land.draft = AlignedDraft(state.board, self.color, seats)
        return max(playable_actions, key=land.score)
