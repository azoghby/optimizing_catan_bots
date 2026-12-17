import unittest
from catanatron.models.enums import Action, ActionType as T
from bots.v19 import BotPlayer, placement, protect_trade
from .test_trades import opening, set_hand, set_public_points, decide


class ForecastTests(unittest.TestCase):
    def test_closing_site_and_hidden_hands(self):
        game = opening()
        color, other, rival, _ = game.state.colors
        set_public_points(game, color, 8)
        set_hand(game, color, (0, 0, 0, 4, 3))
        base = decide(game)
        before = game.state.board.buildings.copy()
        rng = game.random.getstate()
        selected = BotPlayer(color).decide(game, game.playable_actions)
        self.assertNotEqual(base, selected)
        self.assertEqual(selected.action_type, T.BUILD_CITY)
        self.assertEqual(game.random.getstate(), rng)
        self.assertEqual(game.state.board.buildings, before)
        a, b = (1, 0, 0, 0, 0), (0, 1, 0, 0, 0)
        for hand, rest in ((a, b), (b, a)):
            set_hand(game, other, hand)
            set_hand(game, rival, rest)
            self.assertEqual(placement(game, game.playable_actions, base, 8), selected)
        game.execute(selected)

    def test_finishing_sequence_is_preserved(self):
        game = opening()
        color = game.state.current_color()
        set_public_points(game, color, 8)
        set_hand(game, color, (0, 0, 0, 4, 6))
        for _ in range(2):
            move = BotPlayer(color).decide(game, game.playable_actions)
            self.assertEqual(move, decide(game))
            game.execute(move)
        self.assertEqual(game.winning_color(), color)

    def test_rejects_loss_of_city_but_keeps_funding_trade(self):
        for reverse in (False, True):
            game = opening()
            actor, responder = game.state.colors[:2]
            wood, ore = (1, 0, 0, 0, 0), (0, 0, 0, 0, 1)
            give, ask = (ore, wood) if reverse else (wood, ore)
            set_hand(game, actor, give)
            set_hand(game, responder, (int(reverse), 0, 1, 2, 3-int(reverse)))
            game.execute(Action(actor, T.OFFER_TRADE, give + ask))
            actions = game.playable_actions
            accept = next(a for a in actions if a.action_type == T.ACCEPT_TRADE)
            move = protect_trade(game, actions, accept, 2)
            self.assertEqual(move.action_type, T.ACCEPT_TRADE if reverse else T.REJECT_TRADE)
            game.execute(move)

    def test_offer_preserves_funded_city_and_ignores_hidden_hands(self):
        from unittest.mock import patch
        import numpy as np
        from bots.v19 import adjust_offer
        game = opening()
        actor, rival, other, _ = game.state.colors
        set_hand(game, actor, (1, 1, 1, 2, 2))
        base = Action(actor, T.OFFER_TRADE, (1, 0, 0, 0, 0, 0, 0, 0, 0, 1))
        with patch("bots.v18_offers.predictor") as model:
            # Wheat gets the highest acceptance but loses the city. Brick keeps it.
            model.return_value.predict_proba.side_effect = lambda rows, **kw: np.array([
                [0, 0, .99 if x[3] else .8 if x[1] else .01] for x in rows])
            for a, b in [((2, 0, 0, 0, 0), (0, 2, 0, 0, 0)),
                         ((0, 2, 0, 0, 0), (2, 0, 0, 0, 0))]:
                set_hand(game, rival, a)
                set_hand(game, other, b)
                move = adjust_offer(game, base, 2)
                self.assertEqual(move.value, (0, 1, 0, 0, 0, 0, 0, 0, 0, 1))
            self.assertEqual(adjust_offer(game, base, 8), base)
            set_public_points(game, rival, 8)
            self.assertEqual(adjust_offer(game, base, 2), base)
            game.execute(move)

    def test_forecast_uses_second_visit_and_breaks_on_discard(self):
        import numpy as np
        from unittest.mock import patch
        from bots.v19 import outlook
        game = opening()
        board, actor = game.state.board, game.state.current_color()
        payout = np.zeros((13, 5), dtype=int)
        payout[6, 4] = 1
        dice = np.full((1, 8), 2)
        dice[0, 6] = 6
        hand = np.array((0, 0, 0, 2, 2))
        with patch("bots.v19.production", return_value=payout), patch("bots.v19.ROLLS", dice):
            self.assertEqual(outlook(board, actor, hand, 7, closing=True), .35)
            dice[0, 2] = 7
            self.assertEqual(outlook(board, actor, hand, 3, closing=True), 0)
