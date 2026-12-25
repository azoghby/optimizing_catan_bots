from unittest import TestCase
from unittest.mock import patch
from evaluations.goal_rlink import Candidate, linked
from evaluations.goal_auctionv22 import Candidate as Frozen
from tests.test_trades import opening

HAND = (2, 1, 0, 1, 1)
ORE = (0, 0, 0, 0, 1)
GAIN = (0, 1, 1, 0, 0)


class LinkedTests(TestCase):
    def setUp(self):
        self.state = opening().state
        self.hero = self.state.colors[self.state.current_turn_index]
        self.args = self.state, self.hero, HAND, ORE, GAIN

    def test_exact_build_and_frozen_veto(self):
        self.assertTrue(linked(*self.args))
        with patch('evaluations.goal_rlink.costly', return_value=True), \
             patch('evaluations.goal_rfund.costly', return_value=True):
            self.assertTrue(Frozen.veto(*self.args))
            self.assertFalse(Candidate.veto(*self.args))

    def test_requires_new_funding_and_own_turn(self):
        self.assertFalse(linked(*self.args[:-1], (0, 0, 1, 0, 0)))
        self.assertFalse(linked(self.state, self.hero, (2, 2, 1, 1, 1), ORE, GAIN))
        self.state.current_turn_index = (self.state.current_turn_index + 1) % 4
        self.assertFalse(linked(*self.args))

    def test_requires_connected_legal_new_site(self):
        with patch('evaluations.goal_rlink.connected', return_value=False):
            self.assertFalse(linked(*self.args))
        self.state.board.board_buildable_ids.clear()
        self.assertFalse(linked(*self.args))

    def test_does_not_double_spend_or_overdraw_bank(self):
        with patch('evaluations.goal_rlink.rates', return_value=(4,) * 5):
            hand = (6, 1, 0, 1, 1)
            self.state.resource_freqdeck[1] = 1
            self.assertTrue(linked(self.state, self.hero, hand, ORE, (0, 0, 1, 0, 0)))
            self.state.resource_freqdeck[1] = 0
            self.assertFalse(linked(self.state, self.hero, hand, ORE, (0, 0, 1, 0, 0)))
