"""Late trade replies use the observer's public evidence of a payable finish."""
import unittest

from catanatron.models.enums import Action, ActionType as T
from bots.bot import choose
from bots.intelligence import BuildForecast
from .test_trades import decide, opening, set_hand, set_public_points
from bots.trade_policy import PublicSeat, TradeTable, trade_defense


class TradeDefense(unittest.TestCase):
    def test_rare_ore_for_sheep_depends_on_who_can_spend_first(self):
        game = opening()
        actor, responder, *_ = game.state.colors
        cards = (1,1,0,1,1)
        forecast = BuildForecast((((1,1,1,1,0),1),), (.1,)*5, (4,)*5, cards)
        terms = (0,0,0,0,1, 0,0,1,0,0, 0)
        actions = [Action(responder, t, terms) for t in (T.REJECT_TRADE, T.ACCEPT_TRADE)]

        def reply(points, hand):
            partner = PublicSeat(actor, points, 4, holdings=cards, forecast=forecast,
                                 hand_worlds=(cards,))
            own = PublicSeat(responder, 4, sum(hand))
            table = TradeTable((partner, own), actor, own_points=4, bank=(10,)*5,
                               defend_road_trades=True)
            return choose(responder, hand, game.state.board, actions, False, table).action_type

        self.assertEqual(reply(3, [0,0,1,2,1]), T.ACCEPT_TRADE)
        self.assertEqual(reply(7, [0,0,1,2,1]), T.COUNTER_TRADE)
        self.assertEqual(reply(7, [0,0,1,2,2]), T.ACCEPT_TRADE)

    def test_funded_points_condition_on_payment_and_available_bank(self):
        from bots.trade_policy import funded_points
        actor = opening().state.colors[0]
        city = (0,0,0,2,3)
        forecast = BuildForecast(((city,1),), (.1,)*5, (2,4,4,4,4), ())
        seat = PublicSeat(actor, 7, 6, forecast=forecast,
                          hand_worlds=((1,0,1,2,2), (1,1,0,2,2), (0,1,1,2,2)))
        wood, sheep = (1,0,0,0,0), (0,0,1,0,0)
        self.assertEqual(funded_points(seat, wood, sheep, (10,)*5), .5)
        self.assertEqual(funded_points(seat, wood, sheep, (10,10,10,10,0)), 0.)

    def test_expert_simulates_a_trade_instead_of_automatically_passing(self):
        from unittest.mock import patch
        from bots.practice import Normal, tactical_rollout
        game = opening()
        color = game.state.current_color()
        set_public_points(game, color, 6)
        set_hand(game, color, (0,0,1,2,2))
        with patch.object(Normal, "decide", return_value=game.playable_actions[0]) as decide_move:
            tactical_rollout(game, None, [], None)
            decide_move.assert_called_once_with(game, game.playable_actions)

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
