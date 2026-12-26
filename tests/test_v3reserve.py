from unittest import TestCase
from unittest.mock import patch

from catanatron.models.enums import Action, ActionType as T
from catanatron.state_functions import player_key

from evaluations.goal_v3reserve import Candidate, Chance, Frozen, TWO_CITIES, compare, protect, value
from tests.test_trades import opening

BANK = (19,) * 5
PRICES = (4, 4, 2, 4, 4)
INF = float('inf')


class ReserveTests(TestCase):
    def test_same_cards_cannot_pay_twice(self):
        # Four sheep buy two wheat and two more sheep buy one ore.
        distribution = {((0, 0, 6, 2, 5), BANK): 18, ((0, 0, 4, 2, 5), BANK): 18}
        self.assertEqual(value(distribution, PRICES, [], 1, INF), Chance(.5, .5))
        no_ore = (19, 19, 19, 19, 0)
        self.assertEqual(value({((0, 0, 6, 2, 5), no_ore): 36}, PRICES, [], 1, INF), Chance(1, 1))
        # With only two ore we cannot pay even for the first city.
        self.assertEqual(value({((0, 0, 8, 4, 2), no_ore): 36}, PRICES, [], 1, INF), Chance(0, 0))
        self.assertEqual(value({((0, 0, 2, 4, 5), no_ore): 36}, PRICES, [], 1, INF), Chance(1, 1))

    def test_union_counts_winning_outcomes_once(self):
        distribution = {(TWO_CITIES, BANK): 12, ((2, 2, 2, 2, 0), BANK): 24}
        menu = [TWO_CITIES, (2, 2, 2, 2, 0), (2, 2, 0, 0, 0)]
        self.assertEqual(value(distribution, PRICES, menu, 1, INF), Chance(1/3, 1))
        self.assertFalse(protect(Chance(8/36, .5), Chance(4/36, .5)))
        self.assertFalse(protect(Chance(4/36, .5), Chance(4/36, .2)))
        self.assertTrue(protect(Chance(8/36, 8/36), Chance(4/36, 4/36)))

    def test_comparison_uses_own_actual_points_and_public_inventory(self):
        game = opening()
        s = game.state
        hero = s.colors[(s.current_turn_index + 1) % 4]
        key = player_key(s, hero)
        s.player_state[key + '_ACTUAL_VICTORY_POINTS'] = 8
        for resource, n in zip(('WOOD','BRICK','SHEEP','WHEAT','ORE'), (0,2,10,0,3)):
            s.player_state[key + '_' + resource + '_IN_HAND'] = n
        s.resource_freqdeck = [11,16,3,11,15]
        move = Action(hero, T.ACCEPT_TRADE, (2,0,0,0,0, 0,0,0,0,1))
        reject = Action(hero, T.REJECT_TRADE, None)
        # Four pips pay two wheat and another four pay three ore.
        law = (((), 28), (((3, 2, 2, True),), 4), (((4, 3, 3, True),), 4))
        with patch('evaluations.goal_v3reserve.production', return_value=law), \
             patch('evaluations.goal_v3reserve.rates', return_value=PRICES), \
             patch('evaluations.goal_v3reserve.lines', return_value=()), \
             patch.object(Frozen, 'decide', return_value=move):
            expected = (Chance(8/36, 8/36), Chance(4/36, 4/36))
            self.assertEqual(compare(s, hero, move, INF), expected)
            self.assertEqual(Candidate(hero).decide(game, [move, reject]), reject)
            self.assertIsNone(compare(s, hero, move, 0))
            s.development_listdeck.reverse()
            for c in s.colors:
                if c != hero:
                    s.player_state[player_key(s, c) + '_ACTUAL_VICTORY_POINTS'] = 9
            self.assertEqual(compare(s, hero, move, INF), expected)
            s.player_state[key + '_ACTUAL_VICTORY_POINTS'] = 7
            self.assertEqual(Candidate(hero).decide(game, [move, reject]), move)

    def test_confirmation_and_timeout_abstain(self):
        game = opening()
        h = game.state.colors[0]
        self.assertIsNone(compare(game.state, h, Action(h, T.CONFIRM_TRADE, None), INF))
        self.assertIsNone(value({(TWO_CITIES, BANK): 36}, PRICES, (), 1, 0))
