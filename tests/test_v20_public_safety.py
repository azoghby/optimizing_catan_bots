"""Exercise the actual decision paths under indistinguishable private deals."""
from itertools import permutations
import unittest
from unittest.mock import patch

from catanatron import Color, Game
from catanatron.models.enums import ActionType as T, RESOURCES
from catanatron.state_functions import get_visible_victory_points, player_key

from bots.production_forecast import production_outcomes
from bots.v20 import Fast, candidates, search
from bots.v20_6 import Expert26
from bots.v20_7 import Fast27
from bots.v20_8 import Fast28
from bots.v20_9 import Fast29


def private_pair(game):
    """Swap two opponents' resources and exchange one hidden card with the deck."""
    original = game.copy()
    hero = original.state.current_color()
    keys = [player_key(original.state, c) for c in Color if c != hero]
    ps = original.state.player_state
    a, b, x, y = next((a, b, x, y) for a, b in permutations(keys, 2)
                      for x, y in permutations(RESOURCES, 2)
                      if ps[f"{a}_{x}_IN_HAND"] and ps[f"{b}_{y}_IN_HAND"])
    original.state.development_listdeck.remove("KNIGHT")
    ps[a+"_KNIGHT_IN_HAND"] += 1
    changed = original.copy()
    ps = changed.state.player_state
    for key, give, receive in ((a, x, y), (b, y, x)):
        ps[f"{key}_{give}_IN_HAND"] -= 1
        ps[f"{key}_{receive}_IN_HAND"] += 1
    changed.state.development_listdeck.remove("VICTORY_POINT")
    changed.state.development_listdeck.append("KNIGHT")
    ps[a+"_KNIGHT_IN_HAND"] -= 1
    ps[a+"_VICTORY_POINT_IN_HAND"] += 1
    ps[a+"_ACTUAL_VICTORY_POINTS"] += 1
    return original, changed


class PublicSafetyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        game = Game([Fast(c) for c in Color], seed=421)
        cls.positions = {}
        while not game.winning_color():
            legal = game.playable_actions
            kind = legal[0].action_type
            action = game.state.current_player().decide(game, legal)
            if (kind in (T.MOVE_ROBBER, T.DISCARD_RESOURCE) and kind not in cls.positions
                    and len(legal) > 1 and max(get_visible_victory_points(game.state, c) for c in Color) >= 4):
                cls.positions[kind] = private_pair(game)
            if "search" not in cls.positions and candidates(game, action):
                cls.positions["search"] = private_pair(game)
            if len(cls.positions) == 3:
                return
            game.execute(action)
        raise AssertionError("Missing strategic decision fixture")

    def test_robber_and_discard_actions_are_private_deal_invariant(self):
        for kind, policy in ((T.MOVE_ROBBER, Fast27), (T.DISCARD_RESOURCE, Fast28)):
            decisions = []
            for game in self.positions[kind]:
                hero = game.state.current_color()
                for cls in (policy, Fast29):
                    bot = cls(hero)
                    move = bot.decide(game, game.playable_actions)
                    self.assertIn(move, game.playable_actions)
                    if kind == T.MOVE_ROBBER:
                        self.assertEqual(set(bot.pressure), set(Color)-{hero})
                        self.assertEqual(max(bot.pressure.values()), 1.)
                    decisions.append(move)
            self.assertEqual(len(set(decisions)), 1)

    def test_sampled_search_is_private_deal_invariant(self):
        results = []
        for game in self.positions["search"]:
            base = Fast(game.state.current_color()).decide(game, game.playable_actions)
            choices = candidates(game, base)
            scores = search(game, choices, 2, 1, float("inf"), Expert26.evaluator)
            self.assertEqual(len(scores[0]), 2)
            results.append((base, scores))
        self.assertEqual(results[0], results[1])

    def test_own_seven_does_not_count_an_extra_roll(self):
        game = self.positions[T.DISCARD_RESOURCE][0].copy()
        hero = game.state.current_color()
        game.state.current_turn_index = game.state.colors.index(hero)
        with patch("bots.v20_8.production_outcomes", wraps=production_outcomes) as forecast:
            action = Fast29(hero).decide(game, game.playable_actions)
            self.assertIn(action, game.playable_actions)
            forecast.assert_not_called()
