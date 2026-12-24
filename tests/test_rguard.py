"""Award defense fixtures isolate public geometry and matched offer prices."""

from unittest import TestCase
from unittest.mock import patch

import numpy as np
from catanatron import state_functions as sf
from catanatron.models.enums import Action, ActionType as T
from catanatron.serialization import state_to_json

from evaluations.goal_rguard import (
    Candidate, Patrol, Sites, capture_in_two, defend, funding, price_limit,
    road_hunter, sale_exposure, threat_mix,
)
from tests.test_rfinish import give
from tests.test_trades import set_hand, set_public_points
from tests.test_v2win import answer, road_position

WOOD_SHEEP = (1, 0, 0, 0, 0, 0, 0, 1, 0, 0)


def race(cut=False):
    game, hero, rival = road_position(0, points=5)
    state = game.state
    hero_path = [(1, 2), (0, 20), (19, 20), (19, 21)]
    other = [(11, 12), (3, 12), (11, 32), (31, 32)]
    if cut:
        hero_path = [(14, 15), (13, 34), (33, 34), (32, 33), (15, 17), (17, 39)]
        other += [(30, 31), (1, 2)]
    for color, path in ((hero, hero_path), (rival, other)):
        for edge in path:
            state.board.build_road(color, edge)
        state.player_state[sf.player_key(state, color) + "_ROADS_AVAILABLE"] -= len(path)
    state.player_state[sf.player_key(state, hero) + "_HAS_ROAD"] = True
    state.player_state[sf.player_key(state, rival) + "_HAS_ARMY"] = True
    state.player_state[sf.player_key(state, rival) + "_PLAYED_KNIGHT"] = 3
    set_public_points(game, rival, 8)
    set_hand(game, hero, (1, 1, int(cut), int(cut), 0))
    set_hand(game, rival, (0, 1, 1, 0, 0))
    return game, hero, rival


class PatrolDecisions(TestCase):
    def test_extend_before_passing_and_do_not_mutate(self):
        g, h, r = race()
        self.assertEqual(capture_in_two(g.state.board, r), 1)
        before = state_to_json(g)
        with patch.object(Sites, "decide", return_value=Action(h, T.END_TURN, None)):
            move = Patrol(h).decide(g, g.playable_actions)
        self.assertEqual(before, state_to_json(g))
        self.assertEqual(move.action_type, T.BUILD_ROAD)
        g.execute(move)
        self.assertEqual(capture_in_two(g.state.board, r), 2)

    def test_no_reserve_for_early_opponent(self):
        g, h, r = race()
        set_public_points(g, r, 5)
        self.assertIsNone(road_hunter(g.state, h))
        self.assertIsNone(defend(g, h, g.playable_actions, Action(h, T.END_TURN, None)))

    def test_cut_instead_of_equivalent_settlement(self):
        g, h, r = race(cut=True)
        first = Action(h, T.BUILD_SETTLEMENT, 33)
        self.assertIn(first, g.playable_actions)
        move = defend(g, h, g.playable_actions, first)
        self.assertEqual(move, Action(h, T.BUILD_SETTLEMENT, 32))
        g.execute(move)
        self.assertEqual(capture_in_two(g.state.board, r), 3)

    def test_own_winning_settlement_precedes_cut(self):
        g, h, _ = race(cut=True)
        set_public_points(g, h, 9)
        self.assertIsNone(defend(g, h, g.playable_actions, Action(h, T.BUILD_SETTLEMENT, 33)))
        g.execute(Candidate(h).decide(g, g.playable_actions))
        self.assertEqual(g.winning_color(), h)

    def tied_army(self, owned):
        g, h, r = race()
        s = g.state
        s.player_state[sf.player_key(s, h) + "_HAS_ARMY"] = True
        s.player_state[sf.player_key(s, h) + "_PLAYED_KNIGHT"] = 3
        s.player_state[sf.player_key(s, h) + "_HAS_ROAD"] = False
        s.player_state[sf.player_key(s, r) + "_HAS_ARMY"] = False
        s.player_state[sf.player_key(s, r) + "_HAS_ROAD"] = True
        s.board.road_color = r
        give(g, r, "VICTORY_POINT")
        give(g, h, "KNIGHT", owned=owned)
        return g, h

    def test_knight_denies_one_play_army_takeover(self):
        g, h = self.tied_army(True)
        move = defend(g, h, g.playable_actions, Action(h, T.END_TURN, None))
        self.assertEqual(move.action_type, T.PLAY_KNIGHT_CARD)
        g.execute(move)
        self.assertEqual(sf.get_played_dev_cards(g.state, h, "KNIGHT"), 4)

    def test_fresh_knight_cannot_be_used(self):
        g, h = self.tied_army(False)
        self.assertIsNone(defend(g, h, g.playable_actions, Action(h, T.END_TURN, None)))


class SaleTests(TestCase):
    def test_confirmation_uses_supplier_direction(self):
        g, h, r = race()
        g.execute(Action(h, T.OFFER_TRADE, WOOD_SHEEP))
        answer(g, r)
        confirm = next(a for a in g.playable_actions if a.action_type == T.CONFIRM_TRADE)
        self.assertEqual(sale_exposure(g, h, confirm, None), 0)
        with patch("evaluations.goal_rguard.posterior", return_value={r: [(0, 1, 1, 0, 0)]}):
            self.assertGreater(sale_exposure(g, h, confirm, None), .8)
            with patch.object(Patrol, "decide", return_value=confirm):
                move = Candidate(h).decide(g, g.playable_actions)
                self.assertEqual(move.action_type, T.CANCEL_TRADE)

    def test_infeasible_and_already_funded_worlds(self):
        g, h, r = race()
        move = Action(h, T.CONFIRM_TRADE, WOOD_SHEEP + (r,))
        for world in ((0, 1, 0, 0, 0), (1, 1, 1, 0, 0)):
            with patch("evaluations.goal_rguard.posterior", return_value={r: [world]}):
                self.assertAlmostEqual(sale_exposure(g, h, move, None), 0)

    def test_offturn_prices_are_reversed(self):
        g, h, r = race()
        g.state.current_turn_index = g.state.colors.index(r)
        terms = WOOD_SHEEP[5:] + WOOD_SHEEP[:5]
        with patch("evaluations.goal_rguard.posterior", return_value={r: [(0, 1, 1, 0, 0)]}):
            for kind in (T.COUNTER_TRADE, T.ACCEPT_TRADE):
                self.assertGreater(sale_exposure(g, h, Action(h, kind, terms), None), .2)
                self.assertEqual(sale_exposure(g, h, Action(h, kind, WOOD_SHEEP), None), 0)

    def test_award_capture_cannot_veto_our_own_win(self):
        g, h, r = race()
        set_public_points(g, h, 9)
        set_hand(g, h, (2, 1, 0, 1, 0))
        g.execute(Action(h, T.OFFER_TRADE, WOOD_SHEEP))
        answer(g, r)
        with patch("evaluations.goal_rguard.sale_exposure", return_value=1.0):
            choice = Candidate(h).decide(g, g.playable_actions)
        self.assertEqual(choice.action_type, T.CONFIRM_TRADE)
        self.assertGreater(price_limit(g.state, h, choice), .4)
        g.execute(choice)
        g.execute(Candidate(h).decide(g, g.playable_actions))
        self.assertEqual(g.winning_color(), h)

    def test_rival_development_identity_is_irrelevant(self):
        g, h, r = race()
        give(g, r, "ROAD_BUILDING")
        first = threat_mix(g.state, h, r)
        key = sf.player_key(g.state, r)
        g.state.player_state[key + "_ROAD_BUILDING_IN_HAND"] = 0
        give(g, r, "KNIGHT")
        self.assertEqual(first, threat_mix(g.state, h, r))
        self.assertAlmostEqual(sum(first), 1.)
        self.assertGreater(first[1], 0.)

    def test_empty_bank_denies_import_and_plenty(self):
        class Forecast:
            income = np.zeros((1, 5))
            rates = np.array([4] * 5)
            probabilities = np.array([1.])

        cards = [(0, 1, 4, 0, 0)]
        bank = (0, 12, 10, 10, 10)
        self.assertEqual(funding(Forecast(), cards, bank, 1, (.5, 0., .5))[0], 0.)
        self.assertEqual(funding(Forecast(), cards, bank, 1, (0., 1., 0.))[0], 1.)
