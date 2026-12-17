import unittest
from unittest.mock import patch

from catanatron import Color, Game
from catanatron.game import is_valid_action
from catanatron.models.actions import generate_playable_actions
from catanatron.models.enums import ActionPrompt, ActionType as T, RESOURCES
from catanatron.state_functions import player_key

from bots.v20_counter import CounterPlayer, negotiate


class CounterTests(unittest.TestCase):
    def setUp(self):
        game = self.game = Game([CounterPlayer(c) for c in Color], seed=992)
        state = game.state
        state.current_player_index = 1
        state.current_turn_index = 0
        state.current_prompt = ActionPrompt.DECIDE_TRADE
        state.current_trade = (1, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0)
        self.proposer, self.hero, self.other, _ = state.colors
        self.key = player_key(state, self.proposer)
        self.ps = state.player_state
        self.ps[self.key+"_VICTORY_POINTS"] = 6
        for seat, r in ((self.proposer, "WOOD"), (self.hero, "BRICK"),
                        (self.proposer, "ORE"), (self.other, "SHEEP")):
            self.ps[player_key(state, seat)+"_"+r+"_IN_HAND"] += 1
            state.resource_freqdeck[RESOURCES.index(r)] -= 1
        self.actions = generate_playable_actions(state)
        self.reject, self.accept = self.actions

    def respond(self, base, scores):
        with patch("bots.v20_counter.outlook", side_effect=scores):
            return negotiate(self.game, self.actions, base)

    def test_leader_compensation_legal_and_blind_to_private_payment(self):
        result = self.respond(self.accept, [.2, .21, .22, .6])
        self.assertEqual(result.action_type, T.COUNTER_TRADE)
        self.assertEqual(result.value, (1, 0, 0, 0, 1, 0, 1, 0, 0, 0))
        self.assertTrue(is_valid_action(self.actions, self.game.state, result))
        for key, change in ((self.key, 1), (player_key(self.game.state, self.other), -1)):
            self.ps[key+"_ORE_IN_HAND"] -= change
            self.ps[key+"_SHEEP_IN_HAND"] += change
        self.assertEqual(result, self.respond(self.accept, [.2, .21, .22, .6]))

    def test_worthwhile_acceptance_survives(self):
        self.assertEqual(self.respond(self.accept, [.2, .35]), self.accept)

    def test_decline_when_proposer_cannot_add_a_card(self):
        self.ps[self.key+"_ORE_IN_HAND"] = 0
        self.assertEqual(self.respond(self.accept, [.2, .21]), self.reject)

    def test_apply_build_guard_even_to_a_nonleader_counter(self):
        self.ps[self.key+"_VICTORY_POINTS"] = 2
        counter = self.accept._replace(action_type=T.COUNTER_TRADE,
                                       value=(0, 0, 1, 0, 0, 0, 1, 0, 0, 0))
        self.assertEqual(self.respond(counter, [.5, .3]), self.reject)
        self.assertEqual(self.respond(counter, [.2, .3]), counter)
        self.assertEqual(self.respond(self.accept, []), self.accept)
