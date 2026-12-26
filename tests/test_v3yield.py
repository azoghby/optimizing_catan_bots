from collections import Counter
from unittest import TestCase

from unittest.mock import patch

from catanatron.models.enums import ActionType as T

from evaluations.goal_v3yield import basket, complete, conversion, gross, transaction, wait
from evaluations.goal_v3yield_site import Site, best, site, substitute
from tests.test_trades import opening, set_hand, set_public_points


class YieldAuditTests(TestCase):
    def test_port_can_change_an_upgrade_without_dice_input(self):
        city = Site(2, 10, 0, ())
        port = Site(7, 9, 6, ())
        poor = Site(9, 7, 7, ())
        self.assertEqual(best([port, city], False), city)
        self.assertEqual(best([city, port], True), port)
        self.assertEqual(best([poor, city], True), city)

    def test_robber_correlation_and_truncation(self):
        tiles = (((0, 0, 0), 8, 1), ((1, -1, 0), 8, 3))
        roll = dict(type='diceRolled', die1=4, die2=4)
        block = dict(type='knightPlayed', hex=dict(x=1, y=0, z=-1))
        events = [roll, block, roll, roll]
        self.assertEqual(gross(tiles, None, events, 2), 3)
        self.assertEqual(gross(tiles, (0, 0, 0), events, 2), 2)
        self.assertEqual(gross(tiles, None, [], 0), 0)
        self.assertIsNone(gross(tiles, None, events, 4))

    def test_offturn_exchange_stops_at_own_turn_end(self):
        red = dict(type='turnEnded', player='red')
        blue = dict(type='turnEnded', player='blue')
        sale = dict(type='tradeExecuted', player='blue', partner='red', requesting={'wheat': 1},
                    offering={'brick': 1})
        event = dict(type='cityBuilt', player='red')
        self.assertTrue(complete(Counter(wheat=2, ore=3)))
        self.assertFalse(complete(Counter(wheat=2, ore=2)))
        self.assertEqual(conversion([blue, event, red], 'red'), 'city')
        self.assertEqual(conversion([blue, sale, red, event], 'red'), 'miss')
        self.assertEqual(conversion([blue, sale], 'red'), 'censored')
        self.assertEqual(transaction([blue, sale, red], 'red'), 'sold inputs')

    def test_basket_uses_only_four_rounds_and_the_postpayment_hand(self):
        game = opening()
        board = game.state.board
        actor = game.state.current_color()
        node = next(n for n, (c, _) in board.buildings.items() if c == actor)
        city = site(board, actor, node)
        quiet = [dict(type='diceRolled', die1=3, die2=4)] * 16
        self.assertIsNone(basket(board, actor, city, (0, 0, 0, 2, 3), quiet[:-1]))
        self.assertEqual(basket(board, actor, city, (0, 0, 0, 2, 3), quiet), (0, 0, 0))
        self.assertEqual(basket(board, actor, city, (0, 0, 0, 4, 6), quiet)[0], 1)
        self.assertEqual(basket(board, actor, city, (0, 0, 0, 2, 3), quiet + [
            dict(type='diceRolled', die1=4, die2=4)] * 100), (0, 0, 0))

    def test_same_turn_and_censor(self):
        def frame(turn, move):
            return dict(state=dict(turnNumber=turn), results=dict(sites=dict(move=dict(type=move))))
        frames = [frame(6, 'buyDevCard'), frame(6, 'buildSettlement'), frame(18, 'buildCity')]
        self.assertEqual(wait(frames, 0, ('buildSettlement',)), 0)
        self.assertEqual(wait(frames, 0, ('buildCity',)), 3)
        self.assertIsNone(wait(frames, 0, ('playKnight',)))

    def test_switch_requires_two_pips_and_preserves_port_and_tactics(self):
        g = opening()
        s, h = g.state, g.state.current_color()
        set_hand(g, h, (0, 0, 1, 2, 3))
        actions = g.playable_actions
        a, b = [m for m in actions if m.action_type == T.BUILD_CITY]
        draw = next(m for m in actions if m.action_type == T.BUY_DEVELOPMENT_CARD)
        self.assertEqual(substitute(s, h, actions, draw), draw)
        for pips, export, result in [(10, 3, a), (11, 2, a), (11, 3, b)]:
            sites = {a.value: Site(a.value, 9, 3, ()), b.value: Site(b.value, pips, export, ())}
            with patch('evaluations.goal_v3yield_site.site', side_effect=lambda _, h, n: sites[n]):
                self.assertEqual(substitute(s, h, actions, a), result)
                self.assertEqual(substitute(s, h, [m for m in actions if m != b], a), a)
        set_public_points(g, h, 6)
        with patch('evaluations.goal_v3yield_site.site', side_effect=AssertionError):
            self.assertEqual(substitute(s, h, actions, a), a)

    def test_first_city_only(self):
        g = opening()
        h = g.state.current_color()
        set_hand(g, h, (0, 0, 0, 4, 6))
        g.execute(next(a for a in g.playable_actions if a.action_type == T.BUILD_CITY))
        second = next(a for a in g.playable_actions if a.action_type == T.BUILD_CITY)
        with patch('evaluations.goal_v3yield_site.site', side_effect=AssertionError):
            self.assertEqual(substitute(g.state, h, g.playable_actions, second), second)
