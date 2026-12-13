"""Public-board counterfactuals for opening tempo and off-turn trade exposure."""
import unittest
from collections import Counter

from catanatron import Color, Game
from catanatron.models.enums import Action, ActionType as T
from bots.bot import choose
from bots.opening_plan import OpeningDraft
from bots.land_strategy import LandPlan
from bots.player import BotPlayer
from bots.trade_policy import PublicSeat, TradeTable, contested_trade_cost


def replay_setup(seed, moves):
    game = Game([BotPlayer(c) for c in Color], seed=seed)
    for target in moves:
        game.execute(next(a for a in game.playable_actions if a.value == target))
    return game


class OpeningRaces(unittest.TestCase):
    def test_first_road_accounts_for_draft_survival(self):
        game = replay_setup(2, [18])
        board, color = game.state.board, game.state.current_color()
        seats = tuple(PublicSeat(c, 0, 0) for c in game.state.colors)
        plan = LandPlan(color, [0] * 5, board, TradeTable(seats, color, initial=True),
                        Counter(board.map.node_production[18]))
        actions = game.playable_actions
        # Every modeled draft closes both targets of 18–16 (5 and 21),
        # but leaves a fallback beyond 17. Keep the board and production fixed.
        self.assertTrue(all(not {5, 21}.intersection(s) for s in plan.draft.surviving_sites))
        self.assertEqual(max(actions, key=plan.score).value, (17, 18))
        plan.draft.surviving_sites = [plan.draft.available]
        self.assertEqual(max(actions, key=plan.score).value, (16, 18))

    def test_free_road_bridge_can_join_old_components_on_the_second_edge(self):
        game = replay_setup(2, [18, (16, 18), 19, (19, 20), 8, (8, 27), 43, (43, 47),
                                4, (3, 4), 22, (22, 23), 13, (12, 13), 0, (0, 1)])
        board, color = game.state.board, game.state.colors[0]
        board.build_road(color, (1, 6))
        table = TradeTable(tuple(PublicSeat(c, 2, 1) for c in game.state.colors), color)
        plan = LandPlan(color, (0, 0, 1, 0, 0), board, table, Counter())
        self.assertEqual(plan.road_distance((0, 5)), 1)
        board.build_road(color, (0, 5))
        board.build_road(color, (5, 16))
        self.assertEqual(board.road_color, color)

    def test_return_pick_prices_the_road_and_house_together(self):
        game = replay_setup(13, [18, (17, 18), 15, (4, 15), 8, (7, 8),
                                 22, (20, 22), 3, (3, 4), 39, (38, 39)])
        actor = game.state.current_player()
        seats = [PublicSeat(c, 2, 0) for c in game.state.colors]
        draft = OpeningDraft(game.state.board, actor.color, seats)
        self.assertEqual(draft.expansion_roads(21), draft.expansion_roads(10))
        ready = draft.economy.expansion_chance(draft.first[actor.color], 8, 1)
        self.assertGreater(ready[10], ready[21] + .35)
        self.assertEqual(actor.decide(game, game.playable_actions).value, 10)

    def test_return_pick_depends_on_own_first_road(self):
        for road, expected_site, roads_to_expand in (((15, 17), 0, 2), ((14, 15), 1, 1)):
            game = replay_setup(91, [15, road, 22, (20, 22), 16, (16, 18), 8, (7, 8),
                                     12, (11, 12), 39, (38, 39), 10, (9, 10)])
            player = game.state.current_player()
            seats = [PublicSeat(c, 2, 0) for c in game.state.colors]
            draft = OpeningDraft(game.state.board, player.color, seats)
            self.assertEqual(draft.expansion_roads(1), roads_to_expand)
            self.assertEqual(player.decide(game, game.playable_actions).value, expected_site)

    def test_same_brick_helps_active_rival_settle_priority_site(self):
        game = replay_setup(5, [18, (16, 18), 8, (8, 9), 21, (16, 21), 10, (9, 10),
                                23, (22, 23), 2, (1, 2), 5, (0, 5), 20, (20, 22)])
        active, observer, *_ = game.state.colors
        game.state.board.build_road(observer, (4, 5))
        # In this public belief position Orange has two wood, a brick, a sheep
        # and two wheat. A second brick would pay for a road and settlement.
        estimate = (2, 1, 1, 2, 0)
        seats = tuple(PublicSeat(c, 2, 6, holdings=estimate) if c == active
                      else PublicSeat(c, 2, 1) for c in game.state.colors)
        table = TradeTable(seats, active)
        terms = (0, 0, 0, 1, 0, 0, 1, 0, 0, 0)
        actions = [Action(observer, t, terms) for t in (T.REJECT_TRADE, T.ACCEPT_TRADE)]
        for road, expected in (((17, 18), T.COUNTER_TRADE), ((18, 40), T.ACCEPT_TRADE)):
            board = game.state.board.copy()
            board.build_road(active, road)
            move = choose(observer, [0, 1, 0, 0, 0], board, actions, False, table)
            self.assertEqual(move.action_type, expected)
            if move.action_type == T.COUNTER_TRADE:
                self.assertEqual(move.value[:5], (0, 0, 0, 2, 0))
                # Paying the second wheat would leave Orange without the wheat
                # needed to settle next, so the counter removes the race risk.
                cost = contested_trade_cost(board, observer, table)
                self.assertGreater(cost(terms[5:], terms[:5]), 0)
                self.assertEqual(cost(move.value[5:], move.value[:5]), 0)
