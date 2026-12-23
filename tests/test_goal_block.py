from dataclasses import replace
from types import SimpleNamespace
from unittest import TestCase

from catanatron import Color, Game
from catanatron.models.enums import ActionType as T

from bots.intelligence import BuildForecast
from bots.practice import Normal
from bots.robber_plan import block_adjustments
from bots.trade_policy import PublicSeat, TradeTable
from evaluations.goal_block import Candidate, after_theft, conditional_block, interrupted
from tests.test_v20_public_safety import private_pair

CITY = (0, 0, 0, 2, 3)
ROUTES = ((CITY, 1),)


def positions():
    board = SimpleNamespace(
        map=SimpleNamespace(land_tiles={
            "ore": SimpleNamespace(resource="ORE", number=6, nodes={"a": 1}),
            "wheat": SimpleNamespace(resource="WHEAT", number=9, nodes={"a": 1}),
        }),
        buildings={1: (Color.BLUE, "SETTLEMENT")},
        roads={}, buildable_node_ids=lambda c: [], buildable_edges=lambda c: [],
    )
    forecast = BuildForecast(ROUTES, (0.,) * 5, (4,) * 5, CITY)
    blue = PublicSeat(Color.BLUE, 6, 5, forecast=forecast, hand_worlds=(CITY,))
    table = TradeTable((PublicSeat(Color.RED, 4, 2), blue,
                        PublicSeat(Color.ORANGE, 3, 0), PublicSeat(Color.WHITE, 3, 0)),
                       Color.RED, plan_blocks=True)
    return board, table


class ConditionalBlock(TestCase):
    def test_steal_changes_replacement_need(self):
        board, original = positions()
        view, urgency = conditional_block(board, Color.RED, original, Color.BLUE)
        self.assertEqual(original.seats[1].hand_worlds, (CITY,))
        self.assertAlmostEqual(urgency, 2.5)
        # All five cards are essential. Three of five possible thefts take ore.
        adjustment = block_adjustments(board, view, Color.RED)
        self.assertAlmostEqual(adjustment["ore", Color.BLUE][1], .48 * 3 / 5)
        self.assertAlmostEqual(adjustment["wheat", Color.BLUE][1], .48 * 2 / 5)
        self.assertEqual(conditional_block(board, Color.RED, original, None), (original, 0.))

    def test_port_funding_requires_two_spare_cards_and_bank_stock(self):
        hands = ((2, 0, 0, 1, 3),)
        after = after_theft(hands)
        def loss(wood_rate, wheat_stock):
            return interrupted(hands, after, ROUTES, (wood_rate, 4, 4, 4, 4),
                               (19, 19, 19, wheat_stock, 19))
        self.assertEqual(loss(2, 1), 1.)
        self.assertEqual(loss(3, 1), 0.)
        self.assertEqual(loss(2, 0), 0.)

    def test_next_player_has_less_time_to_recover(self):
        board, table = positions()
        later = replace(table, seats=table.seats[0:1] + table.seats[2:] + table.seats[1:2])
        self.assertGreater(conditional_block(board, Color.RED, table, Color.BLUE)[1],
                           conditional_block(board, Color.RED, later, Color.BLUE)[1])

    def test_actual_move_unchanged_when_hidden_deal_changes(self):
        game = Game([Normal(c) for c in Color], seed=14)
        for _ in range(300):
            if game.playable_actions[0].action_type == T.MOVE_ROBBER:
                break
            game.execute(game.state.current_player().decide(game, game.playable_actions))
        self.assertEqual(game.playable_actions[0].action_type, T.MOVE_ROBBER)
        original, changed = private_pair(game)
        hero = game.state.current_color()
        moves = [Candidate(hero).decide(g, g.playable_actions) for g in (original, changed)]
        self.assertIn(moves[0], game.playable_actions)
        self.assertEqual(*moves)
