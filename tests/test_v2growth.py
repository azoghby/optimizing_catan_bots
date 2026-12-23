"""One- and two-round income timing for Auction before a discretionary draw."""
from unittest import TestCase
from unittest.mock import patch

import numpy as np
from catanatron.models.enums import Action, ActionRecord, ActionType as T
from catanatron.state_functions import player_key

from bots.card_memory import HandMemory
from bots.land_strategy import CITY, ROAD_SETTLEMENT, SETTLEMENT
from evaluations.goal_auction import Candidate as Auction
from evaluations.goal_v2growth import (
    Candidate, acceleration, draw_balance, growth, growth_trade, stagnant_turns, targets,
)
from tests.test_trades import opening, set_hand, set_public_points


class GrowthTest(TestCase):
    def setUp(self):
        self.game = opening()
        self.state = self.game.state
        self.hero, self.rival, *_ = self.state.colors
        set_hand(self.game, self.hero, (0, 0, 1, 2, 1))
        self.buy = next(a for a in self.game.playable_actions if a.action_type == T.BUY_DEVELOPMENT_CARD)

    def test_reserve_and_release_after_idle_turns_with_fresh_players(self):
        game, hero, state = self.game, self.hero, self.state
        self.assertEqual(Auction(hero).decide(game, game.playable_actions), self.buy)
        rng = game.random.getstate()
        for idle in range(4):
            self.assertEqual(stagnant_turns(state, hero), idle)
            move = Candidate(hero).decide(game, game.playable_actions)
            self.assertEqual(move.action_type, T.END_TURN if idle < 2 else T.BUY_DEVELOPMENT_CARD)
            # Vary only how long we have waited. The seat and hand stay fixed.
            for kind in (T.END_TURN, T.ROLL):
                dice = (1, 2) if kind == T.ROLL else None
                state.action_records.append(ActionRecord(Action(hero, kind, dice), dice))
        self.assertEqual(rng, game.random.getstate())

    def test_offturn_sale_protects_ore_and_wheat_before_next_roll(self):
        set_hand(self.game, self.hero, (0, 0, 1, 0, 0))
        set_hand(self.game, self.rival, (0, 0, 0, 2, 2))
        # The active player wants our responder's second wheat for sheep.
        # The baseline sees a development card. The responder rolls next
        # and can finish a first city with just one ore.
        terms = (0, 0, 1, 0, 0, 0, 0, 0, 1, 0)
        self.game.execute(Action(self.hero, T.OFFER_TRADE, terms))
        self.assertEqual(self.state.current_color(), self.rival)
        actions = self.game.playable_actions
        self.assertEqual(Auction(self.rival).decide(self.game, actions).action_type, T.ACCEPT_TRADE)
        self.assertEqual(Candidate(self.rival).decide(self.game, actions).action_type, T.REJECT_TRADE)

    def test_next_seat_has_one_roll_before_building(self):
        payout = np.zeros((13, 5), dtype=int)
        payout[6, 4] = 1
        rolls = np.array([[2, 6, 2, 2, 2, 2, 2, 2]])
        args = ((0, 0, 0, 2, 2), (0, 0, 1, 1, 2), [(CITY, .25)], payout, [4] * 5, 7, rolls)
        self.assertAlmostEqual(acceleration(*args, until_turn=1), .5)
        self.assertAlmostEqual(acceleration(*args, until_turn=4), 1.5)

    def test_no_passing_in_army_race_or_close_game(self):
        def decide():
            return growth(self.game, self.game.playable_actions, self.buy, None, None)

        self.assertEqual(decide().action_type, T.END_TURN)
        key = player_key(self.state, self.hero)
        self.state.player_state[key + "_PLAYED_KNIGHT"] = 2
        self.assertEqual(decide(), self.buy)
        self.state.player_state[key + "_PLAYED_KNIGHT"] = 0
        set_public_points(self.game, self.rival, 7)
        self.assertEqual(decide(), self.buy)

    def test_paired_paths_charge_discard_only_before_completion(self):
        payout = np.zeros((13, 5), dtype=int)
        payout[6, 4] = 1
        payout[8, 0] = 5
        # First row can build a city on the first opportunity. A seven on
        # the second cycle cannot undo it. Second row discards before building.
        rolls = np.array([[6, 2, 2, 2, 8, 7, 2, 2], [6, 8, 7, 2, 2, 2, 2, 2]])
        gain = acceleration((0, 0, 1, 2, 2), (0, 0, 0, 1, 1),
                            [(CITY, .25)], payout, [4] * 5, 7, rolls)
        self.assertAlmostEqual(gain, .75)

    def test_bank_payment_and_draw_cost_are_both_paid(self):
        port = Action(self.hero, T.MARITIME_TRADE, ("WHEAT", "WHEAT", None, None, "ORE"))
        self.assertEqual(draw_balance((0, 0, 1, 3, 0), port), (0, 0, 0, 0, 0))
        self.assertIsNone(draw_balance((0, 0, 1, 2, 0), port))
        self.assertIsNone(draw_balance((0, 0, 1, 3, 1), port))

    def test_single_supplier_funds_city_and_offer_limit_is_respected(self):
        hand = (0, 0, 1, 2, 2)
        set_hand(self.game, self.hero, hand)
        set_hand(self.game, self.rival, (0, 0, 0, 0, 2))
        memory = HandMemory(self.game, self.hero)
        memory.read(self.game)
        memory.worlds = [{c: hand if c == self.hero else (0, 0, 0, 0, 2) if c == self.rival
                          else (0,) * 5 for c in self.state.colors}]
        bot = Candidate(self.hero)
        bot._hand_memory = memory
        with patch.object(Auction, "decide", return_value=self.buy):
            bot.limit = 0
            self.assertNotEqual(bot.decide(self.game, self.game.playable_actions).action_type, T.OFFER_TRADE)
            bot.limit = None
            offer = bot.decide(self.game, self.game.playable_actions)
            self.assertEqual(offer.value, (0, 0, 1, 0, 0, 0, 0, 0, 0, 1))
        self.state.action_records.append(ActionRecord(offer, None))
        self.assertIsNone(growth_trade(self.game, self.hero, memory, hand, [(CITY, .25)]))

    def test_two_ore_must_come_from_same_inferred_supplier(self):
        hand = (1, 0, 1, 2, 1)
        other, last = self.state.colors[2:]
        cards = {self.hero: hand, self.rival: (0, 0, 1, 0, 1),
                 other: (0, 0, 0, 1, 1), last: (0,) * 5}
        for color, resources in cards.items():
            set_hand(self.game, color, resources)
        memory = HandMemory(self.game, self.hero)
        memory.read(self.game)
        memory.worlds = [cards]
        self.assertIsNone(growth_trade(self.game, self.hero, memory, hand, [(CITY, .25)]))
        # Change hidden ownership without changing public counts, bank, or
        # observed belief. The offer must not suddenly become possible.
        set_hand(self.game, self.rival, (0, 0, 0, 0, 2))
        set_hand(self.game, other, (0, 0, 1, 1, 0))
        self.assertIsNone(growth_trade(self.game, self.hero, memory, hand, [(CITY, .25)]))
        memory.worlds = [{**cards, self.rival: (0, 0, 0, 0, 2), other: (0, 0, 1, 1, 0)}]
        offer = growth_trade(self.game, self.hero, memory, hand, [(CITY, .25)])
        self.assertEqual(offer.value, (1, 0, 1, 0, 0, 0, 0, 0, 0, 2))

    def test_path_stops_charging_for_access_road_once_built(self):
        board = self.state.board
        self.assertIn(ROAD_SETTLEMENT, dict(targets(board, self.hero)))
        self.assertNotIn(SETTLEMENT, dict(targets(board, self.hero)))
        edge = next(e for e in board.buildable_edges(self.hero) if set(e) & board.board_buildable_ids)
        board.build_road(self.hero, edge)
        self.assertIn(SETTLEMENT, dict(targets(board, self.hero)))
        site = board.buildable_node_ids(self.hero)[0]
        board.build_settlement(self.hero, site, False)
        self.assertEqual(set(dict(targets(board, self.hero))), {CITY})
