import unittest
from catanatron import Color
from catanatron.serialization import state_to_json
from browser.review import compare, play_line
from evaluations.decision_audit import opening, report
from experiments.midgame_world import sampled_game


class DecisionTests(unittest.TestCase):
    def test_independent_of_hidden_deck_and_game_rng(self):
        game, (first, _) = opening(30000000, 3)
        self.assertEqual(first.color, Color.RED)
        before = state_to_json(game)
        result = compare(game, first, samples=2, horizon=3)
        self.assertEqual(state_to_json(game), before)
        game.state.development_listdeck.reverse()
        game.random.seed(551)
        self.assertEqual(result, compare(game, first, samples=2, horizon=3))

    def test_order_independent_futures(self):
        game, moves = opening(30000000, 3)
        root = sampled_game(game, 54)
        a,b = [play_line(root, m, 54, 3) for m in moves]
        self.assertEqual([b,a], [play_line(root, m, 54, 3) for m in reversed(moves)])
        self.assertEqual(a["rolls"], 3)

    def test_sign_test_uses_only_changed_results(self):
        data = report([[0,1]]*4+[[1,1],[0,0]])
        self.assertEqual(data["wins"], [1,5])
        self.assertEqual(data["two_sided_sign_p"], .125)
        self.assertEqual(report([[0,0]])["two_sided_sign_p"],1)
