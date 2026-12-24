"""Bounded return-pick reranking from an immutable, evaluated model snapshot."""
from functools import lru_cache
import json
from pathlib import Path

from catanatron.models.enums import ActionType as T, RESOURCES
from bots.intelligence import production_rates
from bots.land_strategy import LandPlan
from bots.trade_policy import PublicSeat, TradeTable
from .goal_v2land import return_adjustment
from .goal_v2sites import Candidate as Sites
from .r_learn import SCHEMA, features


@lru_cache(maxsize=1)
def weights():
    model = json.loads(Path(__file__).with_name("r_opening_1.json").read_text())
    if model["schema"] != SCHEMA:
        raise ValueError("Opening schema mismatch")
    return model["weights"]


def rerank(land, actions, model):
    first = next(iter(land.own))

    def tiles(node):
        return tuple(t for t in land.board.map.adjacent_tiles[node] if t.resource)

    prior = {a: 36 * (land.score(a) + return_adjustment(tiles(first), tiles(a.value)))
             for a in actions}
    original = max(prior, key=prior.get)
    def value(action):
        x = features(land.board.map, first, action.value)
        return sum(w * x[k] for k, w in model.items())

    reference = value(original)
    # One log-odds tenth can offset one pip. A noisy fit cannot replace
    # a pick more than two prior pips below the original recommendation.
    return max((a for a in actions if prior[a] >= prior[original] - 2),
               key=lambda a: prior[a] + 10 * (value(a) - reference))


class Candidate(Sites):
    LABEL = "Sites learned return 1"

    def decide(self, game, playable_actions):
        s = game.state
        if (not s.is_initial_build_phase or len(s.colors) != 4 or game.vps_to_win != 10
                or playable_actions[0].action_type != T.BUILD_SETTLEMENT
                or not 4 <= len(s.board.buildings) < 8):
            return super().decide(game, playable_actions)
        seats = tuple(PublicSeat(c, 0, 0) for c in s.colors)
        table = TradeTable(seats, self.color, initial=True)
        rates = dict(zip(RESOURCES, production_rates(s.board, s.colors)[self.color]))
        land = LandPlan(self.color, (0,) * 5, s.board, table, rates)
        self.last_search = None
        return rerank(land, playable_actions, weights())
