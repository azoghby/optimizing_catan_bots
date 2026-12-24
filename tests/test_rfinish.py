"""Own-turn proofs must survive a fresh player at every action."""

from unittest import TestCase
from unittest.mock import patch

from catanatron import state_functions as sf
from catanatron.models.actions import generate_playable_actions
from catanatron.models.enums import Action, ActionType as T
from catanatron.serialization import state_to_json

from evaluations.goal_auction import Candidate as Auction
from evaluations.goal_rfinish import Candidate, Finisher, chances, finish, preserve
from evaluations.goal_v2sites import Candidate as Sites
from evaluations.goal_v2win import secure
from tests.test_trades import opening, set_hand, set_public_points
from tests.test_v2win import SHEEP_WOOD, answer, road_position

EMPTY = (0,) * 5


def give(game, hero, card, owned=True):
    key = sf.player_key(game.state, hero)
    game.state.player_state[f"{key}_{card}_IN_HAND"] = 1
    game.state.player_state[f"{key}_{card}_OWNED_AT_START"] = owned
    game.playable_actions = generate_playable_actions(game.state)


class ClosingLines(TestCase):
    def play(self, game, hero, *kinds):
        moves = []
        with patch.object(Auction, "decide", side_effect=AssertionError("unproven continuation")):
            for kind in kinds:
                move = Candidate(hero).decide(game, game.playable_actions)
                self.assertEqual(kind, move.action_type)
                self.assertIn(move, game.playable_actions)
                game.execute(move)
                moves.append(move)
        self.assertEqual(game.winning_color(), hero)
        return moves

    def test_three_paid_roads(self):
        game, hero, _ = road_position(extra=1)
        set_hand(game, hero, (3, 3, 0, 0, 0))
        self.assertIsNone(secure(Sites(hero), game, game.playable_actions))
        self.play(game, hero, *([T.BUILD_ROAD] * 3))

    def test_plenty_can_supply_two_matching_cards(self):
        game, hero, _ = road_position(extra=2)
        set_hand(game, hero, (0, 2, 0, 0, 0))
        give(game, hero, "YEAR_OF_PLENTY")
        moves = self.play(game, hero, T.PLAY_YEAR_OF_PLENTY, T.BUILD_ROAD, T.BUILD_ROAD)
        self.assertEqual(moves[0].value, ("WOOD", "WOOD"))

    def test_confirmation_enables_plenty(self):
        game, hero, rival = road_position(extra=2)
        give(game, hero, "YEAR_OF_PLENTY")
        game.execute(Action(hero, T.OFFER_TRADE, SHEEP_WOOD))
        answer(game, rival)
        self.play(game, hero, T.CONFIRM_TRADE, T.PLAY_YEAR_OF_PLENTY, T.BUILD_ROAD, T.BUILD_ROAD)

    def test_reject_pending_price_if_already_funded(self):
        game, hero, rival = road_position(extra=2)
        set_hand(game, hero, (0, 2, 1, 0, 0))
        give(game, hero, "YEAR_OF_PLENTY")
        game.execute(Action(hero, T.OFFER_TRADE, SHEEP_WOOD))
        answer(game, rival)
        self.play(game, hero, T.CANCEL_TRADE, T.PLAY_YEAR_OF_PLENTY, T.BUILD_ROAD, T.BUILD_ROAD)

    def test_new_or_already_spent_development_not_used(self):
        game, hero, _ = road_position(extra=2)
        set_hand(game, hero, EMPTY)
        give(game, hero, "ROAD_BUILDING", owned=False)
        self.assertIsNone(finish(game.state, hero, game.playable_actions, 2))
        give(game, hero, "ROAD_BUILDING")
        key = sf.player_key(game.state, hero)
        game.state.player_state[key + "_HAS_PLAYED_DEVELOPMENT_CARD_IN_TURN"] = True
        self.assertIsNone(finish(game.state, hero, game.playable_actions, 2))

    def test_cannot_take_two_from_empty_bank(self):
        game, hero, rival = road_position(extra=2)
        set_hand(game, hero, (0, 2, 0, 0, 0))
        set_hand(game, rival, (18, 0, 0, 0, 0))
        give(game, hero, "YEAR_OF_PLENTY")
        self.assertIsNone(finish(game.state, hero, game.playable_actions, 2))

    def test_road_building_then_two_paid_roads(self):
        game, hero, _ = road_position(extra=0)
        set_hand(game, hero, (2, 2, 0, 0, 0))
        give(game, hero, "ROAD_BUILDING")
        self.play(game, hero, T.PLAY_ROAD_BUILDING, *([T.BUILD_ROAD] * 4))

    def test_pre_roll_road_capture_requires_no_paid_steps(self):
        game, hero, _ = road_position(extra=2)
        set_hand(game, hero, EMPTY)
        game.state.player_state[sf.player_key(game.state, hero) + "_HAS_ROLLED"] = False
        give(game, hero, "ROAD_BUILDING")
        self.play(game, hero, T.PLAY_ROAD_BUILDING, T.BUILD_ROAD, T.BUILD_ROAD)
        game, hero, _ = road_position(extra=1)
        set_hand(game, hero, (1, 1, 0, 0, 0))
        game.state.player_state[sf.player_key(game.state, hero) + "_HAS_ROLLED"] = False
        give(game, hero, "ROAD_BUILDING")
        self.assertIsNone(finish(game.state, hero, game.playable_actions, 2))

    def test_monopoly_uses_aggregate_stock_and_leaves_rng_alone(self):
        game, hero, rival = road_position(extra=2)
        set_hand(game, hero, (0, 2, 0, 0, 0))
        set_hand(game, rival, (2, 0, 0, 0, 0))
        give(game, hero, "MONOPOLY")
        old, rng = state_to_json(game), game.random.getstate()
        first = Candidate(hero).decide(game, game.playable_actions)
        self.assertEqual(first, Action(hero, T.PLAY_MONOPOLY, "WOOD"))
        self.assertEqual(old, state_to_json(game))
        self.assertEqual(rng, game.random.getstate())
        set_hand(game, rival, EMPTY)
        set_hand(game, game.state.colors[3], (2, 0, 0, 0, 0))
        self.assertEqual(first, Candidate(hero).decide(game, game.playable_actions))
        self.play(game, hero, T.PLAY_MONOPOLY, T.BUILD_ROAD, T.BUILD_ROAD)

    def test_acquiring_wood_port_before_import(self):
        game, hero, _ = road_position(extra=0)
        set_hand(game, hero, (2, 2, 0, 0, 0))
        for edge in ((13, 34), (33, 34)):
            game.execute(Action(hero, T.BUILD_ROAD, edge))
        set_hand(game, hero, (3, 1, 1, 3, 2))
        self.assertIsNone(secure(Sites(hero), game, game.playable_actions))
        moves = self.play(game, hero, T.BUILD_SETTLEMENT, T.MARITIME_TRADE, T.BUILD_CITY)
        self.assertEqual(moves[0].value, 33)
        self.assertEqual(moves[1].value, ("WOOD", "WOOD", None, None, "ORE"))

    def test_cut_transfers_longest_road_at_seven(self):
        game, hero, rival = road_position(extra=0, points=7)
        s = game.state
        for c, path in ((rival, [(11, 12), (3, 12), (11, 32), (31, 32), (30, 31), (1, 2)]),
                        (hero, [(14, 15), (13, 34), (33, 34), (32, 33), (15, 17), (17, 39)])):
            for edge in path:
                s.board.build_road(c, edge)
        self.assertEqual(s.board.road_color, rival)
        s.player_state[sf.player_key(s, rival) + "_HAS_ROAD"] = True
        set_hand(game, hero, (1, 1, 1, 1, 0))
        self.assertEqual(self.play(game, hero, T.BUILD_SETTLEMENT)[0].value, 32)
        self.assertEqual(s.board.road_color, hero)


class ClosingReserve(TestCase):
    def test_price_direction_and_guard_for_acceptance_and_counter(self):
        g = opening()
        actor, h = g.state.colors[:2]
        hand, bid = (0, 0, 0, 2, 3), (0, 1, 1, 0, 0)
        set_public_points(g, h, 9)
        set_hand(g, h, hand)
        set_hand(g, actor, bid)
        terms = bid + (0, 0, 0, 0, 1)
        g.execute(Action(actor, T.OFFER_TRADE, terms))
        prior, later = chances(g.state, h, (hand, (0, 1, 1, 2, 2)), 1)
        self.assertAlmostEqual(prior, 1)
        self.assertLess(later, prior)
        for kind in (T.ACCEPT_TRADE, T.COUNTER_TRADE):
            with patch.object(Finisher, "decide", return_value=Action(h, kind, terms)):
                self.assertEqual(Candidate(h).decide(g, g.playable_actions).action_type, T.REJECT_TRADE)
                set_public_points(g, h, 7)
                self.assertEqual(Candidate(h).decide(g, g.playable_actions).action_type, kind)
                set_public_points(g, h, 9)

    def test_spare_ore_can_be_sold(self):
        g = opening()
        actor, h = g.state.colors[:2]
        set_public_points(g, h, 9)
        set_hand(g, h, (0, 0, 0, 2, 4))
        terms = (1, 0, 0, 0, 0, 0, 0, 0, 0, 1)
        self.assertFalse(preserve(g.state, h, Action(h, T.ACCEPT_TRADE, terms), 1))
