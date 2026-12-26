"""Anonymous field tests on short synthetic positions only."""
from unittest import TestCase
from unittest.mock import patch

from catanatron.game import is_valid_action
from catanatron.models.actions import generate_playable_actions
from catanatron.models.enums import Action, ActionType as T
from catanatron.state_functions import player_key

from evaluations.v3_pressure import Busy, Dealer, Mobilizer, Pressure, dev_swap, field_for
from tests.test_trades import opening, set_hand, set_public_points


class TestPressure(TestCase):
    def test_six_orders(self):
        for seat in range(4):
            fields = {field_for(4*n+seat, seat) for n in range(6)}
            self.assertEqual(len(fields), 6)
            for group in fields:
                self.assertIsNone(group[seat])
                self.assertEqual(set(group), {None, Dealer, Mobilizer, Pressure})
            self.assertEqual(field_for(9, seat), field_for(33, seat))
        for seed, seat in [(False, 1), (2, -1), (1, 4), (1, True)]:
            with self.assertRaises(ValueError):
                field_for(seed, seat)

    def test_price_buys_city_and_never_buys_idle_inventory(self):
        g = opening()
        h = g.state.current_color()
        give = (2,0,0,0,0)
        take = (0,0,0,0,1)
        terms = give + take
        set_hand(g, h, (2,0,0,2,1))
        self.assertIsNone(Pressure(h).rank(g.state, h, [(1., terms)]))
        set_hand(g, h, (2,0,0,2,2))
        self.assertEqual(Pressure(h).rank(g.state, h, [(1., terms)]), terms)

    def test_incoming_two_for_one_price_is_oriented_correctly(self):
        g = opening()
        a,h = g.state.colors[:2]
        set_hand(g, a, (0,0,0,0,1))
        set_hand(g, h, (2,0,0,0,0))
        g.execute(Action(a, T.OFFER_TRADE, (0,0,0,0,1,2,0,0,0,0)))
        accept = next(m for m in g.playable_actions if m.action_type == T.ACCEPT_TRADE)
        with patch.object(Busy, 'decide', return_value=accept):
            move = Pressure(h).decide(g, g.playable_actions)
            self.assertEqual(move.action_type, T.REJECT_TRADE)
            self.assertIn(move, g.playable_actions)
            set_public_points(g, h, 8)
            self.assertEqual(Pressure(h).decide(g, g.playable_actions), accept)

    def test_midgame_buy_legal_growth_and_late_finish_protected(self):
        g = opening()
        h = g.state.current_color()
        set_hand(g, h, (0,0,1,1,1))
        end = next(m for m in g.playable_actions if m.action_type == T.END_TURN)
        with patch.object(Busy, 'decide', return_value=end):
            bot = Pressure(h)
            g.state.num_turns = 24
            self.assertEqual(bot.decide(g, g.playable_actions), end)
            g.state.num_turns = 25
            draw = bot.decide(g, g.playable_actions)
            self.assertEqual(draw.action_type, T.BUY_DEVELOPMENT_CARD)
            self.assertIn(draw, g.playable_actions)
            set_hand(g, h, (0,0,1,2,3))
            self.assertEqual(bot.decide(g, g.playable_actions), end)
            set_hand(g, h, (0,0,1,1,1))
            set_public_points(g, h, 7)
            self.assertEqual(bot.decide(g, g.playable_actions), end)

    def test_bank_retains_recipe_and_ignores_order(self):
        g = opening()
        h = g.state.current_color()
        set_hand(g, h, (4,0,1,1,0))
        move = dev_swap(g.playable_actions, (4,0,1,1,0), 4)
        self.assertIn(move, g.playable_actions)
        self.assertEqual(move.value[-1], 'ORE')
        self.assertEqual(dev_swap(reversed(g.playable_actions), (4,0,1,1,0), 4), move)
        self.assertIsNone(dev_swap([move], (4,0,1,1,0), 1))
        self.assertIsNone(dev_swap([move], (4,0,0,1,0), 4))

    def test_race_requires_old_legal_knight(self):
        g = opening()
        h = g.state.current_color()
        s = g.state
        s.num_turns = 25
        key = player_key(s, h) + '_'
        s.player_state[key+'HAS_ROLLED'] = False
        s.player_state[key+'KNIGHT_IN_HAND'] = 1
        s.player_state[key+'KNIGHT_OWNED_AT_START'] = False
        actions = generate_playable_actions(s)
        roll = next(a for a in actions if a.action_type == T.ROLL)
        with patch.object(Busy, 'decide', return_value=roll):
            self.assertEqual(Mobilizer(h).decide(g, actions), roll)
            s.player_state[key+'KNIGHT_OWNED_AT_START'] = True
            actions = generate_playable_actions(s)
            knight = Mobilizer(h).decide(g, actions)
            self.assertIn(knight, actions)
            self.assertEqual(knight.action_type, T.PLAY_KNIGHT_CARD)
            self.assertEqual(Pressure(h).decide(g, actions), roll)

    def test_no_private_identity_or_deck_order_dependency(self):
        g = opening()
        h,a,b = g.state.colors[:3]
        g.state.num_turns = 29
        set_hand(g, h, (4,0,1,1,0))
        choices = []
        for first, second in [('WOOD', 'BRICK'), ('BRICK', 'WOOD')]:
            for who, card in [(a,first),(b,second)]:
                set_hand(g, who, (int(card=='WOOD'),int(card=='BRICK'),0,0,0))
            g.state.development_listdeck.reverse()
            row = [bot(h).decide(g, g.playable_actions) for bot in (Pressure,Mobilizer,Dealer)]
            for move in row:
                self.assertTrue(is_valid_action(g.playable_actions,g.state,move))
            choices.append(row)
        self.assertEqual(*choices)
