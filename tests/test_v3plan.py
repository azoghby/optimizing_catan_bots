from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from catanatron.models.enums import Action, ActionType as T
from catanatron.state_functions import player_key

from bots.land_strategy import CITY, ROAD_SETTLEMENT
from evaluations.goal_v3plan import Candidate, Frozen, forecast, outcomes, projects, reserve
from tests.test_trades import opening

EMPTY = (0,) * 5
FULL = (19,) * 5


class PlanTests(TestCase):
    def test_discard_depends_on_order(self):
        # Seven before income is safe. Income before a seven is a forced discard.
        law = (((), 6), (((0, 1, 1, True),), 30))
        seven = (7, 0, 0, 0, 0)
        paths = outcomes(law, seven, FULL, 7, rolls=2)
        self.assertEqual(sum(paths.values()), 36**2 - 30 * 6)
        self.assertEqual(sum(outcomes(law, EMPTY, FULL, 7, rolls=2).values()), 36**2)
        self.assertEqual(sum(outcomes((((), 36),), (8, 0, 0, 0, 0), FULL, 7).values()), 30**4)

    def test_censored_forecast_falls_back(self):
        with patch("evaluations.goal_v3plan.monotonic", side_effect=[1., 1., 2.]):
            self.assertIsNone(forecast((((), 36),), EMPTY, FULL, 7, (4,)*5, (CITY,), deadline=2.))
        with patch("evaluations.goal_v3plan.monotonic", side_effect=[1., 1., 1., 1., 2.]):
            self.assertIsNone(forecast((((), 36),), EMPTY, FULL, 7, (4,)*5, (CITY,), deadline=2.))

    def test_lone_claimant_and_public_shortage(self):
        stock = (1, 0, 0, 0, 0)
        for lone, gained in ((True, 1), (False, 0)):
            law = (((), 6), (((0, 2, 3, lone),), 30))
            paths = outcomes(law, EMPTY, stock, 7, rolls=1)
            self.assertEqual(sum(w * cards[0] for (cards, _), w in paths.items()), 30 * gained)

    def test_legal_linked_expansion_and_no_double_spending(self):
        s = opening().state
        hero = s.colors[s.current_turn_index]
        self.assertIn(ROAD_SETTLEMENT, tuple(projects(s, hero)))
        hand = (2, 2, 1, 1, 0)
        result = forecast((((), 36),), hand, FULL, 7, (4,) * 5, (ROAD_SETTLEMENT,))
        self.assertEqual(result.building, 1)
        result = forecast((((), 36),), (2, 1, 1, 1, 0), FULL, 7, (4,) * 5, (ROAD_SETTLEMENT,))
        self.assertEqual(result.building, 0)
        with patch("evaluations.goal_v3plan.connected", return_value=False):
            self.assertNotIn(ROAD_SETTLEMENT, tuple(projects(s, hero)))

    def test_reserve_is_legal_bounded_and_uses_only_own_hand(self):
        g = opening()
        s = g.state
        hero = s.colors[s.current_turn_index]
        for card, n in zip(("WOOD", "BRICK", "SHEEP", "WHEAT", "ORE"), (3, 0, 1, 5, 0)):
            s.player_state[player_key(s, hero) + "_" + card + "_IN_HAND"] = n
        s.action_records = []
        s.resource_freqdeck = list(FULL)
        move = Action(hero, T.MARITIME_TRADE, ("WHEAT",) * 4 + ("ORE",))
        end = Action(hero, T.END_TURN, None)
        with patch("evaluations.goal_v3plan.production", return_value=(((), 36),)), \
             patch("evaluations.goal_v3plan.rates", return_value=(4,)*5), \
             patch.object(Frozen, "decide", return_value=end):
            self.assertEqual(Candidate(hero).decide(g, [end, move]), move)
            self.assertIsNone(reserve(s, hero, [end, move], 0))
            self.assertIsNone(reserve(s, hero, [end], float("inf")))
            s.action_records.append(SimpleNamespace(action=move))
            self.assertIsNone(reserve(s, hero, [move], float("inf")))

    def test_ready_city_is_not_sacrificed(self):
        g = opening()
        s = g.state
        hero = s.colors[s.current_turn_index]
        move = Action(hero, T.MARITIME_TRADE, ("WHEAT",) * 4 + ("WOOD",))
        with patch("evaluations.goal_v3plan.get_player_freqdeck", return_value=(0,0,0,4,3)), \
             patch("evaluations.goal_v3plan.projects", return_value=(CITY,)):
            self.assertIsNone(reserve(s, hero, [move], float("inf")))
