"""Late trade replies use the observer's public evidence of a payable finish."""
import unittest

from catanatron.models.enums import Action, ActionType as T
from bots.bot import choose
from bots.intelligence import BuildForecast
from .test_trades import decide, opening, set_hand, set_public_points
from bots.trade_policy import PublicSeat, TradeTable, trade_defense


class TradeDefense(unittest.TestCase):
    def test_premium_from_visible_leader_depends_on_remaining_cards(self):
        for extra, expected in [((0,0,0,0,0), T.ACCEPT_TRADE), ((1,1,0,1,0), T.REJECT_TRADE)]:
            with self.subTest(extra=extra):
                game = opening()
                actor, responder, *_ = game.state.colors
                offer = (0,0,0,0,2)
                request = (0,0,1,0,0)
                set_public_points(game, actor, 9)
                set_hand(game, actor, tuple(a + b for a, b in zip(offer, extra)))
                set_hand(game, responder, (1,0,2,2,1))
                game.execute(Action(actor, T.OFFER_TRADE, offer + request))
                self.assertEqual(decide(game).action_type, expected)

    def test_two_ore_for_a_city_can_still_be_the_losing_exchange(self):
        game = opening()
        actor, responder, *_ = game.state.colors
        board = game.state.board
        for edge in ((13, 34), (33, 34)):
            board.build_road(actor, edge)
        estimate = (1, 0, 4, 1, 2)
        city_hand = [0, 0, 1, 2, 1]
        terms = (0,0,0,0,2, 0,0,1,0,0, 0)
        actions = [Action(responder, kind, terms) for kind in (T.REJECT_TRADE, T.ACCEPT_TRADE)]
        forecast = BuildForecast((((1,1,1,1,0), 1),), (.12,)*5, (4,)*5, estimate)
        for public_points, expected in ((7, T.ACCEPT_TRADE), (8, T.REJECT_TRADE)):
            proposer = PublicSeat(actor, public_points, 8, dev_count=1, forecast=forecast,
                                  holdings=estimate, hand_worlds=(estimate,))
            own = PublicSeat(responder, 5, sum(city_hand), holdings=tuple(city_hand))
            table = TradeTable((proposer, own), actor, own_points=5, bank=(10,)*5,
                               unseen_development=(3, 2, 0, 0, 0))
            self.assertEqual(choose(responder, city_hand, board, actions, False, table).action_type, expected)

    def test_one_extra_sheep_can_be_the_brick_for_a_hidden_finish(self):
        game = opening()
        actor = game.state.colors[0]
        hand = (1,0,4,1,2)
        house = (1,1,1,1,0)
        def risk(points, cards, sheep_ratio=4):
            ratios = (4, 4, sheep_ratio, 4, 4)
            forecast = BuildForecast(((house, 1),), (.1,) * 5, ratios, hand)
            seat = PublicSeat(actor, points, 8, dev_count=cards, holdings=hand,
                              forecast=forecast, hand_worlds=(hand,))
            table = TradeTable((seat,), actor, unseen_development=(3, 2, 0, 0, 0))
            evaluate = trade_defense(game.state.board, table)
            return evaluate((0,0,0,0,2), (0,0,1,0,0))[1] if evaluate else 0.
        # The offer strips two ore from a hand that can already bank four
        # sheep. The fifth sheep pays for the settlement after that exchange.
        self.assertAlmostEqual(risk(8, 1), .4)
        self.assertEqual(risk(8, 1, sheep_ratio=2), 0.)  # Already payable without the deal.
        self.assertEqual(risk(8, 0), 0.)
        self.assertEqual(risk(5, 1), 0.)


if __name__ == "__main__":
    unittest.main()
