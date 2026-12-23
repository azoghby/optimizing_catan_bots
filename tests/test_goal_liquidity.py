"""Off-turn trade decisions with controlled seat-visible beliefs."""
import unittest

from catanatron.models.enums import Action, ActionType as T
from catanatron.state_functions import get_player_freqdeck

from bots.card_memory import HandMemory
from bots.practice import Expert
from evaluations.goal_finishline import Candidate as Finish
from evaluations.goal_liquidity import Candidate, extra_draw, finances_draw
from .test_trades import opening, set_hand, set_public_points

WHEAT = (0, 0, 0, 1, 0)
SHEEP = (0, 0, 1, 0, 0)
READY = (0, 0, 0, 2, 1)
BANK = (19,) * 5
PRICES = (4,) * 5


class Combined(Candidate, Finish):
    pass


class Liquidity(unittest.TestCase):
    def setUp(self):
        self.game = opening()
        self.state = self.game.state
        self.proposer, self.hero = self.state.colors[:2]

    def offer(self, hand=SHEEP, price=WHEAT):
        set_hand(self.game, self.proposer, READY)
        set_hand(self.game, self.hero, hand)
        self.game.execute(Action(self.proposer, T.OFFER_TRADE, price + SHEEP))
        self.actions = self.game.playable_actions
        self.accept = next(a for a in self.actions if a.action_type == T.ACCEPT_TRADE)

    def player(self, policy, proposed=READY):
        bot = policy(self.hero)
        memory = bot._hand_memory = HandMemory(self.game, self.hero)
        memory.read(self.game)
        # Supply a deterministic public-history posterior for this fixture.
        world = {c: get_player_freqdeck(self.state, c) for c in self.state.colors}
        world[self.proposer] = proposed
        memory.worlds = [world]
        return bot

    def test_decline_spare_swap_only_when_it_unlocks_a_draw(self):
        self.offer()
        self.assertEqual(self.player(Expert).decide(self.game, self.actions), self.accept)
        for cls in (Candidate, Combined):
            move = self.player(cls).decide(self.game, self.actions)
            self.assertEqual(move.action_type, T.REJECT_TRADE)
            self.assertIn(move, self.actions)
            self.assertEqual(self.player(cls, (1, 0, 0, 2, 0)).decide(self.game, self.actions), self.accept)

    def test_our_purchase_moves_one_card_closer(self):
        self.offer((0, 0, 3, 0, 0))
        self.assertEqual(self.player(Candidate).decide(self.game, self.actions), self.accept)

    def test_our_purchase_now_funded(self):
        self.offer((0, 0, 2, 0, 1))
        self.assertEqual(self.player(Candidate).decide(self.game, self.actions), self.accept)

    def test_preserve_premium(self):
        self.offer(price=(0, 0, 0, 2, 0))
        self.assertFalse(finances_draw(self.game, self.accept, self.player(Candidate)._hand_memory))

    def test_preserve_late_game(self):
        self.offer()
        set_public_points(self.game, self.hero, 8)
        self.assertFalse(finances_draw(self.game, self.accept, self.player(Candidate)._hand_memory))

    def test_no_deck_or_no_memory(self):
        self.offer()
        self.assertFalse(finances_draw(self.game, self.accept, None))
        self.state.development_listdeck.clear()
        self.assertFalse(finances_draw(self.game, self.accept, self.player(Candidate)._hand_memory))

    def test_deck_and_available_ports(self):
        two_draws = (0, 0, 1, 3, 2)
        self.assertFalse(extra_draw([two_draws], WHEAT, SHEEP, PRICES, BANK, 1))
        self.assertTrue(extra_draw([two_draws], WHEAT, SHEEP, PRICES, BANK, 2))
        rich = (0, 0, 0, 3, 1)
        port = (4, 4, 4, 2, 4)
        self.assertFalse(extra_draw([rich], WHEAT, SHEEP, port, BANK, 4))
        self.assertTrue(extra_draw([rich], WHEAT, SHEEP, port, (19, 19, 0, 19, 19), 4))

    def test_uncertain_or_incompatible_samples_do_not_force_rejection(self):
        self.assertFalse(extra_draw([READY, (0, 0, 0, 0, 3)], WHEAT, SHEEP, PRICES, BANK, 3))
        self.assertFalse(extra_draw([], WHEAT, SHEEP, PRICES, BANK, 3))

    def test_unseen_cards_do_not_change_an_identical_public_belief(self):
        bystander = self.state.colors[2]
        set_hand(self.game, bystander, (1, 0, 0, 0, 0))
        self.offer()
        bot = self.player(Combined)
        move = bot.decide(self.game, self.actions)
        bank = tuple(self.state.resource_freqdeck)
        set_hand(self.game, self.proposer, (1, 0, 0, 2, 0))
        set_hand(self.game, bystander, (0, 0, 0, 0, 1))
        self.assertEqual(bank, tuple(self.state.resource_freqdeck))
        self.assertEqual(move.action_type, T.REJECT_TRADE)
        self.assertEqual(move, bot.decide(self.game, self.actions))
