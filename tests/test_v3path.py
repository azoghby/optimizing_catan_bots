from unittest import TestCase
from unittest.mock import patch

from catanatron import state_functions as sf
from catanatron.models.enums import ActionType as T
from catanatron.serialization import state_to_json

from bots.land_strategy import CITY, ROAD_SETTLEMENT
from evaluations.goal_v3path import (Candidate, Frozen, Future, Outcome, Planner, ROUNDS,
                                     candidates, choose, collect, compare, contrast)
from tests.test_trades import opening, set_hand, set_public_points

INF = float('inf')


class PathTests(TestCase):
    def setUp(self):
        self.game = opening()
        self.s = self.game.state
        self.hero = self.s.current_color()
        set_hand(self.game, self.hero, (1, 1, 1, 2, 3))
        self.actions = self.game.playable_actions
        self.draw = next(a for a in self.actions if a.action_type == T.BUY_DEVELOPMENT_CARD)
        self.menu = candidates(self.s, self.hero, self.actions, self.draw)

    def test_matched_and_no_mutation(self):
        before = state_to_json(self.game)
        rng = self.game.random.getstate()
        run = compare(self.s, self.hero, self.menu, INF, worlds=4)
        self.assertEqual(len(run), len(self.menu))
        self.assertTrue(all(len(row) == 4 for row in run))
        self.assertEqual(run, compare(self.s, self.hero, self.menu, INF, worlds=4))
        self.assertEqual(before, state_to_json(self.game))
        self.assertEqual(rng, self.game.random.getstate())

    def test_hidden_assignments_and_deck_permutation(self):
        left, right = [c for c in self.s.colors if c != self.hero][:2]
        for seat, dev, resource in ((left, 'KNIGHT', 'WOOD'), (right, 'VICTORY_POINT', 'ORE')):
            key = sf.player_key(self.s, seat)
            self.s.player_state[key + '_' + dev + '_IN_HAND'] += 1
            self.s.player_state[key + '_' + resource + '_IN_HAND'] += 1
            self.s.development_listdeck.remove(dev)
        self.s.resource_freqdeck[0] -= 1
        self.s.resource_freqdeck[-1] -= 1
        original = compare(self.s, self.hero, self.menu, INF, worlds=4)
        for c, sign in ((left, 1), (right, -1)):
            key = sf.player_key(self.s, c)
            for item in ('KNIGHT', 'WOOD'):
                self.s.player_state[key + '_' + item + '_IN_HAND'] -= sign
            for item in ('VICTORY_POINT', 'ORE'):
                self.s.player_state[key + '_' + item + '_IN_HAND'] += sign
            self.s.player_state[key + '_ACTUAL_VICTORY_POINTS'] += sign
        self.s.development_listdeck.reverse()
        self.assertEqual(compare(self.s, self.hero, self.menu, INF, worlds=4), original)

    def test_sequential_city_and_connected_settlement(self):
        root = Planner(self.s, self.hero).layout
        city = root.build(CITY, root.houses[0])
        self.assertEqual(city.cities, root.cities + 1)
        self.assertEqual(len(city.houses), len(root.houses) - 1)
        self.assertGreater(sum(city.income), sum(root.income))
        route = next(o for o in root.options if o[0] == ROAD_SETTLEMENT)
        branch = root.build(*route)
        self.assertEqual(len(branch.houses), len(root.houses) + 1)
        self.assertEqual(len(branch.board.roads), len(root.board.roads) + 2)
        self.assertNotIn(route[1], branch.board.board_buildable_ids)

    def test_stock_limit_and_discard_conserve_cards(self):
        layout = Planner(self.s, self.hero).layout
        cards, bank = [0] * 5, [0] * 5
        number = next(i for i, v in enumerate(layout.payout) if v)
        collect(layout, cards, bank, number)
        self.assertEqual(sum(cards), 0)
        cards = [1, 2, 3, 2, 1]
        collect(layout, cards, bank, 7)
        self.assertEqual(sum(cards), 5)
        self.assertEqual(sum(bank), 4)

    def test_new_knight_waits_and_army_is_awarded_once(self):
        set_hand(self.game, self.hero, (0, 0, 1, 1, 1))
        key = sf.player_key(self.s, self.hero)
        self.s.player_state[key + '_PLAYED_KNIGHT'] = 2
        plan = Planner(self.s, self.hero)
        world = Future((7,) * (4 * ROUNDS), (0,))
        outcome = plan.run(self.draw, world, INF)
        self.assertEqual(outcome.points, plan.points + 2)
        self.assertEqual(outcome.bought, 1)
        self.s.player_state[key + '_HAS_ARMY'] = True
        steady = Planner(self.s, self.hero)
        self.assertEqual(steady.run(self.draw, world, INF).points, steady.points)

    def test_deadline_and_proof_window(self):
        with patch('evaluations.goal_v3path.monotonic', side_effect=[0., 0., 2.]):
            self.assertIsNone(compare(self.s, self.hero, self.menu, 1))
        with patch.object(Frozen, 'decide', return_value=self.draw), \
             patch('evaluations.goal_v3path.compare', return_value=None) as search:
            self.assertEqual(Candidate(self.hero).decide(self.game, self.actions), self.draw)
            search.assert_called_once()
            set_public_points(self.game, self.hero, 6)
            self.assertFalse(candidates(self.s, self.hero, self.actions, self.draw))
            self.assertEqual(Candidate(self.hero).decide(self.game, self.actions), self.draw)
            search.assert_called_once()

    def test_threshold_requires_repeated_improvement(self):
        miss = Outcome(9, ROUNDS, 0, 0, 0)
        win = Outcome(10, 4, 0, 0, 0)
        base = [miss] * 16
        self.assertFalse(contrast(self.draw, base, [win] + base[1:]).convincing())
        self.assertTrue(contrast(self.draw, base, [win]*10 + base[10:]).convincing())
        self.assertEqual(choose(self.menu[:2], [base, base]), self.draw)

    def test_confirmation_fails_closed_on_reversal_or_timeout(self):
        from evaluations.goal_v3path import confirm
        miss = Outcome(8, ROUNDS, 0, 0, 0)
        win = Outcome(10, 3, 0, 0, 0)
        other = self.menu[1]
        for batch in (None, [[win]*32, [miss]*32], [[miss]*32, [miss]*32]):
            with patch('evaluations.goal_v3path.compare', return_value=batch):
                self.assertEqual(confirm(self.s, self.hero, self.draw, other, INF), self.draw)
        with patch('evaluations.goal_v3path.compare', return_value=[[miss]*32, [win]*32]):
            self.assertEqual(confirm(self.s, self.hero, self.draw, other, INF), other)

    def test_road_replenishes_wood_before_port_import_and_settlement(self):
        from catanatron import Color, Game
        from catanatron.models.enums import Action
        from bots.player import BotPlayer
        from evaluations.hexbridge.agent import connected

        game = Game([BotPlayer(c) for c in Color], seed=1)
        s = game.state
        # Place the first settlement on an actual sheep port.
        game.execute(next(a for a in game.playable_actions if a.value == 28))
        while s.is_initial_build_phase:
            game.execute(game.playable_actions[0])
        hero, rival, *_ = s.colors
        game.execute(Action(hero, T.ROLL, None))
        for c in s.colors:
            set_hand(game, c, (0,)*5)
        set_hand(game, rival, (18,0,0,0,0))
        # A direct draw leaves the counterexample hand. Under all sevens,
        # the rollout can add the site only by recycling the road's wood.
        set_hand(game, hero, (1,2,4,2,1))
        draw = next(a for a in game.playable_actions if a.action_type == T.BUY_DEVELOPMENT_CARD)
        quiet = Future((7,) * (4 * ROUNDS), (2,))
        self.assertEqual(Planner(s, hero).run(draw, quiet, INF).sites, 1)
        hand = (1,2,3,1,0)
        set_hand(game, hero, hand)
        root = Planner(s, hero).layout
        self.assertEqual(root.prices, (4,4,2,4,4))
        self.assertEqual(s.resource_freqdeck[0], 0)
        cost, site, edge = next(o for o in root.options if o[0] == ROAD_SETTLEMENT)
        self.assertTrue(connected(root.board, hero, edge))
        self.assertNotIn(site, s.board.buildable_node_ids(hero))
        self.assertIn(site, s.board.board_buildable_ids)
        self.assertTrue(all(n not in s.board.buildings for n in s.board.buildable_subgraph[site]))
        result = root.payment(cost, hand, tuple(s.resource_freqdeck))
        self.assertEqual(result, ((0,)*5, (1,19,19,19,19)))
        projected = root.build(cost, site, edge)
        for step in (Action(hero, T.BUILD_ROAD, edge),
                     Action(hero, T.MARITIME_TRADE, ('SHEEP', 'SHEEP', None, None, 'WOOD')),
                     Action(hero, T.BUILD_SETTLEMENT, site)):
            self.assertIn(step, game.playable_actions)
            game.execute(step)
        self.assertEqual(result[0], tuple(sf.get_player_freqdeck(s, hero)))
        self.assertEqual(result[1], tuple(s.resource_freqdeck))
        self.assertEqual(projected.board.buildings, s.board.buildings)
        self.assertEqual(projected.board.roads, s.board.roads)
        self.assertEqual(projected.board.board_buildable_ids, s.board.board_buildable_ids)

    def test_road_cannot_borrow_future_stock_or_spend_reserved_sheep(self):
        root = Planner(self.s, self.hero).layout
        root.prices = (4,4,2,4,4)
        self.assertIsNone(root.payment(ROAD_SETTLEMENT, (0,2,5,1,0), (0,17,14,18,19)))
        self.assertIsNone(root.payment(ROAD_SETTLEMENT, (1,2,2,1,0), (0,17,17,18,19)))
        self.assertEqual(root.payment(ROAD_SETTLEMENT, (0,2,5,1,0), (1,17,14,18,19)),
                         ((0,)*5, (1,19,19,19,19)))
        self.assertEqual(root.payment(ROAD_SETTLEMENT, (2,1,3,1,0), (17,0,16,18,19)),
                         ((0,)*5, (19,1,19,19,19)))
