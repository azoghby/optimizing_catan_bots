from unittest import TestCase
from types import SimpleNamespace
from catanatron.models.enums import Action, ActionType as T
from bots.land_strategy import ROAD_SETTLEMENT
from bots.production_forecast import RoundForecast
from bots.v20_5 import PlanningBoard
from evaluations.goal_v2horizon import Candidate as Horizon, progress
from evaluations.goal_v2sites import Candidate as Sites
from evaluations.goal_v2threat import plans
from .test_trades import opening, set_hand, set_public_points
from .test_v2integration import observed


class NextTurnTests(TestCase):
    def test_zero_extra_exposure_preserves_sites_acceptance(self):
        game = opening()
        state = game.state
        active, hero, other, last = state.colors
        brick, wood = (0, 3, 0, 0, 0), (1, 0, 0, 0, 0)
        set_public_points(game, active, 6)
        set_hand(game, active, brick)
        set_hand(game, hero, (1, 1, 0, 0, 0))
        for color in (other, last):
            set_hand(game, color, (0,) * 5)
        game.execute(Action(active, T.OFFER_TRADE, brick + wood))

        # The active seat trades its whole hand. Its scoring potential falls.
        forecast = RoundForecast(state.board, active, 4)
        routes = list(plans(PlanningBoard.snapshot(state.board), active, game.vps_to_win))
        self.assertLessEqual(progress(wood, forecast, routes, state.resource_freqdeck),
                             progress(brick, forecast, routes, state.resource_freqdeck))
        baseline = observed(game, Sites, hero).decide(game, game.playable_actions)
        self.assertEqual(baseline.action_type, T.ACCEPT_TRADE)
        # A negative change in our immediate build value cannot create exposure.
        self.assertEqual(observed(game, Horizon, hero).decide(game, game.playable_actions), baseline)

    def test_road_and_port(self):
        rates = [4] * 5
        f = SimpleNamespace(rates=rates, chance=lambda hand, cost: .25)
        routes = [(ROAD_SETTLEMENT, 1, 1)]
        def score(cards):
            return progress(cards, f, routes, (8,) * 5)
        self.assertEqual(score((1, 0, 0, 1, 0)), .25)
        self.assertGreater(score((1, 1, 0, 0, 0)), .25)
        self.assertEqual(score((1, 0, 0, 2, 0)), .25)
        rates[3] = 2
        self.assertGreater(score((1, 0, 0, 2, 0)), .25)
