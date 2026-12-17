import unittest
from unittest.mock import patch

from catanatron import Game, Color
from catanatron.models.actions import generate_playable_actions
from catanatron.models.enums import ActionType as T, RESOURCES
from catanatron.serialization import state_to_json
from catanatron.state_functions import player_key

from bots.v20 import Fast
from bots.v20_3 import Fast23
from bots.v20_2 import Expert22, winning_line


class ClosingSearchTests(unittest.TestCase):
    def setUp(self):
        game = self.game = Game([Fast(c) for c in Color], seed=577)
        state = game.state
        while state.is_initial_build_phase:
            game.execute(game.playable_actions[0])
        self.hero = state.current_color()
        self.key = player_key(state, self.hero)
        self.ps = state.player_state
        self.ps[self.key + "_HAS_ROLLED"] = True
        self.ps[self.key + "_ACTUAL_VICTORY_POINTS"] = 9
        for r, n in zip(RESOURCES, [0, 0, 0, 2, 2]):
            self.ps[self.key + "_" + r + "_IN_HAND"] = n
        game.playable_actions = generate_playable_actions(state)

    def test_year_of_plenty_into_city(self):
        self.ps[self.key + "_YEAR_OF_PLENTY_IN_HAND"] = 1
        self.ps[self.key + "_YEAR_OF_PLENTY_OWNED_AT_START"] = True
        game = self.game
        game.playable_actions = generate_playable_actions(game.state)
        before, rng = state_to_json(game), game.random.getstate()
        line = winning_line(game)
        self.assertEqual([a.action_type for a in line], [T.PLAY_YEAR_OF_PLENTY, T.BUILD_CITY])
        self.assertEqual(before, state_to_json(game))
        self.assertEqual(rng, game.random.getstate())
        for a in line:
            self.assertEqual(Expert22(self.hero).decide(game, game.playable_actions), a)
            self.assertEqual(Fast23(self.hero).decide(game, game.playable_actions), a)
            game.execute(a)
        self.assertEqual(game.winning_color(), self.hero)

    def test_never_peek_at_development_draw(self):
        self.ps[self.key + "_SHEEP_IN_HAND"] = 1
        self.game.state.development_listdeck[-1] = "VICTORY_POINT"
        self.game.playable_actions = generate_playable_actions(self.game.state)
        self.assertTrue(any(a.action_type == T.BUY_DEVELOPMENT_CARD for a in self.game.playable_actions))
        self.assertFalse(winning_line(self.game))

    def test_expired_search_uses_parent(self):
        self.ps[self.key + "_ORE_IN_HAND"] = 3
        game = self.game
        game.playable_actions = generate_playable_actions(game.state)
        self.assertTrue(winning_line(game))
        self.assertFalse(winning_line(game, nodes=0))
        self.assertFalse(winning_line(game, deadline=0))
        with patch.object(Expert22, "budget", 0), patch.object(Fast, "decide", return_value=game.playable_actions[0]) as parent:
            Expert22(self.hero).decide(game, game.playable_actions)
            parent.assert_called_once()
