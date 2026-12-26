"""Public option valuation, direction, legality and proof preservation."""
import unittest
from unittest.mock import patch

from catanatron import state_functions as sf
from catanatron.models.enums import Action, ActionType as T
from catanatron.serialization import state_to_json

from bots.land_strategy import ROAD
from bots.player import unseen_development
from evaluations import goal_v3trade as trial
from tests.test_trades import opening, set_hand, set_public_points
from tests.test_v2win import SHEEP_WOOD, answer, road_position


class TradeRisk(unittest.TestCase):
    def test_imports_use_actual_payable_rate_and_bank_stock(self):
        option = trial.Project('road', ROAD, 1.)
        old, new = (0, 1, 4, 0, 0), (1, 1, 2, 0, 0)
        prices = (4, 2, 4, 4, 4)
        self.assertEqual(trial.progress([option], old, new, prices, (1,) * 5), (.5, 'road'))
        self.assertEqual(trial.progress([option], old, new, prices, (0,) * 5), (1., 'road'))
        self.assertEqual(trial.progress([option], old, new, (2,) * 5, (1,) * 5), (1/6, 'road'))

    def test_no_credit_for_road_without_destination(self):
        game, hero, _ = road_position(0)
        board = game.state.board
        pool = unseen_development(game.state, hero)
        self.assertIn('open site', {p.kind for p in trial.projects(game.state, hero, pool)})
        with patch.object(board, 'board_buildable_ids', set()):
            self.assertEqual({'city', 'draw'}, {p.kind for p in trial.projects(game.state, hero, pool)})

    def test_road_capture_and_open_settlement(self):
        game, hero, _ = road_position()
        before = state_to_json(game)
        options = trial.projects(game.state, hero, unseen_development(game.state, hero))
        self.assertTrue({'road award', 'settle'} <= {p.kind for p in options})
        self.assertEqual(before, state_to_json(game))

    def test_knight_draw_sensitive_to_army_and_empty_deck(self):
        game, hero, _ = road_position()
        s = game.state
        pool = unseen_development(s, hero)
        def draws():
            return {p.kind: p.weight for p in trial.projects(s, hero, pool)}
        base = draws()['draw']
        with patch.object(sf, 'get_played_dev_cards', side_effect=lambda s, c, k: 2 if c == hero else 0):
            self.assertGreater(draws()['army draw'], base)
            s.player_state[sf.player_key(s, hero) + '_HAS_ARMY'] = True
            self.assertEqual(draws()['draw'], base)
        s.development_listdeck.clear()
        self.assertNotIn('draw', draws())

    def test_no_forced_abort_of_winning_confirmation(self):
        game, hero, seller = road_position()
        game.execute(Action(hero, T.OFFER_TRADE, SHEEP_WOOD))
        answer(game, seller)
        with patch.object(trial, 'margin', return_value=1.):
            move = trial.Candidate(hero).decide(game, game.playable_actions)
        self.assertEqual(move.action_type, T.CONFIRM_TRADE)
        game.execute(move)
        game.execute(trial.Candidate(hero).decide(game, game.playable_actions))
        self.assertEqual(game.winning_color(), hero)

    def test_confirm_accept_and_counter_direction_and_private_assignments(self):
        # We give one ore for two wood. Only the rival can now pay for a city.
        give, take = (0, 0, 0, 0, 1), (2, 0, 0, 0, 0)
        game = opening()
        s = game.state
        rival, hero, extra, _ = s.colors
        set_public_points(game, rival, 8)
        set_hand(game, hero, give)
        cards = (2, 0, 0, 2, 2)
        set_hand(game, rival, cards)
        set_hand(game, extra, (0, 0, 1, 0, 0))
        accept = Action(hero, T.ACCEPT_TRADE, take + give)
        counter = Action(hero, T.COUNTER_TRADE, take + give)
        confirm = Action(hero, T.CONFIRM_TRADE, give + take + (rival,))
        self.assertIsNone(trial.margin(game, accept, None))
        with patch.object(trial, 'posterior', return_value={rival: [(1, 0, 0, 2, 3)]}):
            self.assertIsNone(trial.margin(game, accept, None))
        with patch.object(trial, 'posterior', return_value={rival: [cards]}):
            risk = trial.margin(game, accept, None)
            self.assertGreater(risk, 0)
            self.assertEqual(risk, trial.margin(game, counter, None))
            self.assertGreater(trial.margin(game, confirm, None), 0)
            set_hand(game, rival, (2, 0, 1, 2, 1))
            set_hand(game, extra, give)
            self.assertEqual(risk, trial.margin(game, accept, None))
            reject = Action(hero, T.REJECT_TRADE, None)
            for move in (accept, counter):
                with patch.object(trial.Funded, 'decide', return_value=move):
                    bot = trial.Candidate(hero)
                    self.assertEqual(bot.decide(game, [move, reject]), reject)
                    self.assertEqual(bot.decide(game, [move]), move)


if __name__ == '__main__':
    unittest.main()
