"""Small public-information positions for simultaneous threats and hidden draws."""
import unittest
from dataclasses import replace

import numpy as np

from catanatron import Color, Game
from catanatron.models.enums import Action, ActionType as T
from catanatron.models.player import SimplePlayer
from bots.intelligence import BuildForecast
from bots.race_search import finish_risk, hidden_deals, scoring_routes
from bots.trade_policy import PublicSeat, TradeTable


class RobberFinishes(unittest.TestCase):
    def setUp(self):
        game = Game([SimplePlayer(c) for c in Color], seed=2)
        self.board = game.state.board
        self.actor, self.rival, self.other, self.last = game.state.colors

    def seat(self, color, points, cards):
        forecast = BuildForecast((), (0.,) * 5, (4,) * 5, cards)
        return PublicSeat(color, points, sum(cards), holdings=cards, forecast=forecast,
                          hand_worlds=(cards,))

    def test_resource_for_last_development_draw_matters_only_with_points_left(self):
        # No new production. Taking any card from the dev bundle prevents the
        # rival purchasing the last point card. With only knights left there
        # is no new knight playable on this turn.
        cards = (0, 0, 1, 1, 1)
        seats = (PublicSeat(self.actor, 6, 0), self.seat(self.rival, 9, cards),
                 PublicSeat(self.other, 4, 0), PublicSeat(self.last, 5, 0))
        coord = next(iter(self.board.map.land_tiles))
        steal, leave = (Action(self.actor, T.MOVE_ROBBER, (coord, victim))
                        for victim in (self.rival, None))
        for pool, chance in [((0, 1, 0, 0, 0), 1.), ((1, 0, 0, 0, 0), 0.)]:
            table = TradeTable(seats, self.actor, unseen_development=pool)
            risk = finish_risk(self.board, self.actor, table, (steal, leave))
            self.assertEqual(risk[steal], 0.)
            self.assertEqual(risk[leave], chance)

    def test_two_rivals_cannot_both_hold_the_same_last_knight(self):
        seats = tuple(PublicSeat(c, 6, 0, dev_count=int(c in (self.rival, self.other)))
                      for c in (self.actor, self.rival, self.other, self.last))
        table = TradeTable(seats, self.actor, unseen_development=(1, 1, 0, 0, 0))
        held, valid, top = hidden_deals(np.random.default_rng(55), table, self.actor)
        self.assertTrue(valid.all())
        self.assertFalse(top.any())
        self.assertTrue((held[self.rival][1] ^ held[self.other][1]).all())
        self.assertTrue((held[self.rival][0] + held[self.other][0] == 1).all())

    def test_defending_one_of_two_army_candidates_is_insufficient(self):
        # Either rival has the only remaining knight. Both have eight visible
        # points and two played knights. Looking only at the higher individual
        # probability would put this unavoidable loss near one half.
        seats = (PublicSeat(self.actor, 4, 0),
                 replace(self.seat(self.rival, 8, (0,) * 5), knights=2, dev_count=1),
                 replace(self.seat(self.other, 8, (0,) * 5), knights=2, dev_count=1),
                 PublicSeat(self.last, 4, 0))
        move = Action(self.actor, T.MOVE_ROBBER, (next(iter(self.board.map.land_tiles)), None))
        table = TradeTable(seats, self.actor, unseen_development=(1, 1, 0, 0, 0))
        self.assertEqual(finish_risk(self.board, self.actor, table, (move,))[move], 1.)

    def test_skipping_a_knight_shifts_the_last_knight_to_the_other_hand(self):
        seats = (PublicSeat(self.actor, 4, 0),
                 replace(self.seat(self.rival, 8, (0,) * 5), knights=2, dev_count=1),
                 PublicSeat(self.other, 4, 0, dev_count=1), PublicSeat(self.last, 4, 0))
        move = Action(self.actor, T.MOVE_ROBBER, (next(iter(self.board.map.land_tiles)), None))

        def risk(first, second):
            rows = (seats[0], replace(seats[1], knight_odds=first),
                    replace(seats[2], knight_odds=second), seats[3])
            table = TradeTable(rows, self.actor, unseen_development=(1, 1, 0, 0, 0))
            return finish_risk(self.board, self.actor, table, (move,))[move]

        prior = risk(1., 1.)
        self.assertLess(risk(.35, 1.), prior)
        self.assertGreater(risk(1., .35), prior)
        self.assertAlmostEqual(risk(.35, .35), prior)

    def test_a_road_can_open_a_real_settlement_route(self):
        seat = self.seat(self.rival, 9, (2, 2, 1, 1, 0))
        self.assertNotIn(((2, 2, 1, 1, 0), 1), scoring_routes(self.board, seat))
        self.board.build_settlement(self.rival, 24, True)
        self.board.build_road(self.rival, sorted(self.board.buildable_edges(self.rival))[0])
        self.assertFalse(self.board.buildable_node_ids(self.rival))
        self.assertIn(((2, 2, 1, 1, 0), 1), scoring_routes(self.board, seat))
