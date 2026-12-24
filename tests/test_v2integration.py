"""Exercise the combined policies with a fresh OpenHex actor at each prompt."""
import unittest

from catanatron import state_functions as sf
from catanatron.game import is_valid_action
from catanatron.models.enums import Action, ActionPrompt, ActionType as T, RESOURCES

from evaluations.goal_v2core import Candidate as Core
from evaluations.goal_v2lean import Candidate as Lean
from evaluations.goal_v2margin import best_exchange
from evaluations.goal_v2mix import Candidate as Mix
from evaluations.goal_v2package import Candidate as Package
from evaluations.goal_v2threat import added_risk
from .test_trades import opening, set_hand, set_public_points
from .test_v2dev import BID, HAUL, R, answer as answer_sale, turn21
from .test_v2threat import B, O, W, turn60
from .test_v2win import SHEEP_WOOD, answer, road_position


def observed(game, policy, hero, limit=None, messages=()):
    # Give the observer a synthetic public payout rather than private receipts.
    s = game.state
    resources = [r.lower() for r in RESOURCES]
    payout = {c.name.lower(): dict(zip(resources, sf.get_player_freqdeck(s, c)))
              for c in s.colors}
    bot = policy(hero)
    bot.budget = 0
    bot.limit = limit
    bot.observe_openhex(game, [dict(type="resourcesProduced", production=payout), *messages])
    return bot


class Integration(unittest.TestCase):
    def choose(self, game, bot):
        self.assertIsNotNone(bot._observed)
        self.assertIs(bot._observed, bot._hand_memory)
        move = bot.decide(game, game.playable_actions)
        self.assertTrue(is_valid_action(game.playable_actions, game.state, move))
        return move

    def test_offturn_profitable_trade_still_cannot_give_away_win(self):
        game, _ = turn60()
        s = game.state
        s.current_turn_index = s.colors.index(O)
        s.current_prompt = ActionPrompt.DECIDE_TRADE
        s.is_resolving_trade = True
        s.current_trade = (0, 0, 0, 2, 0, 1, 0, 0, 0, 0, s.current_turn_index)
        set_public_points(game, O, 9)
        s.player_state[sf.player_key(s, O) + "_KNIGHT_IN_HAND"] = 0
        set_hand(game, O, (0, 1, 1, 3, 0))
        set_hand(game, W, (1, 0, 0, 0, 3))
        bot = observed(game, Mix, W)
        priced = best_exchange(game, W, game.playable_actions, bot._hand_memory, False)
        self.assertEqual(priced.action_type, T.ACCEPT_TRADE)
        self.assertEqual(added_risk(game, priced, bot._hand_memory), 1.)
        for policy in (Mix, Package):
            self.assertEqual(self.choose(game, observed(game, policy, W)).action_type, T.REJECT_TRADE)

    def test_counter_direction_and_per_turn_allowance(self):
        game = opening()
        active, hero, other, last = game.state.colors
        set_hand(game, active, (1, 0, 1, 0, 1))
        set_hand(game, hero, (0, 2, 0, 0, 0))
        for c in (other, last):
            set_hand(game, c, (0,) * 5)
        game.execute(Action(active, T.OFFER_TRADE, (1, 0, 0, 0, 0, 0, 2, 0, 0, 0)))
        messages = []
        for tid in (1, 3):
            messages.extend([
                dict(type="tradeProposed", player=active.name.lower(), tradeId=tid,
                     offering={"wood": 1}, requesting={"brick": 2}),
                dict(type="tradeProposed", player=hero.name.lower(), tradeId=tid + 1,
                     counterTo=tid, offering={"brick": 1}, requesting={"ore": 1}),
            ])
        for policy in (Mix, Package):
            counter = self.choose(game, observed(game, policy, hero))
            self.assertEqual(counter, Action(hero, T.COUNTER_TRADE, (0, 0, 1, 0, 1, 0, 1, 0, 0, 0)))
            for capped in (observed(game, policy, hero, limit=0),
                           observed(game, policy, hero, messages=messages)):
                self.assertEqual(self.choose(game, capped).action_type, T.REJECT_TRADE)

    def test_no_bids_still_allows_recovery(self):
        for policy in (Mix, Package):
            game = turn21()
            self.assertNotEqual(self.choose(game, observed(game, policy, R, limit=0)).action_type,
                                T.OFFER_TRADE)
            self.assertEqual(self.choose(game, observed(game, policy, R)), BID)
            answer_sale(game, True)
            confirm = self.choose(game, observed(game, policy, R, limit=0))
            self.assertEqual(confirm.action_type, T.CONFIRM_TRADE)
            game.execute(confirm)
            self.assertEqual(self.choose(game, observed(game, policy, R, limit=0)), HAUL)

    def test_no_more_bids_still_allows_a_winning_counter(self):
        game, hero, partner = road_position()
        self.assertNotEqual(self.choose(game, observed(game, Mix, hero, limit=0)).action_type,
                            T.OFFER_TRADE)
        game.execute(Action(hero, T.OFFER_TRADE, (0, 0, 1, 0, 0, 0, 0, 0, 0, 1)))
        answer(game, partner, counter=SHEEP_WOOD)
        for kind in (T.CONFIRM_TRADE, T.BUILD_ROAD):
            move = self.choose(game, observed(game, Mix, hero, limit=0))
            self.assertEqual(move.action_type, kind)
            game.execute(move)
        self.assertEqual(game.winning_color(), hero)

    def test_monopoly_recovers_payment_before_supplier_can_buy_a_draw(self):
        for policy in (Core, Lean):
            with self.subTest(policy=policy.__module__):
                game = turn21()
                set_public_points(game, B, 9)
                set_hand(game, B, (0, 1, 1, 2, 0))
                self.assertEqual(self.choose(game, observed(game, policy, R)), BID)
                answer_sale(game, True)
                bot = observed(game, policy, R, limit=0)
                confirm = Action(R, T.CONFIRM_TRADE, BID.value + (B,))
                # The static risk exceeds the usual .16 threshold. Blue would
                # have enough for a draw only until Red's next action.
                self.assertAlmostEqual(added_risk(game, confirm, bot._hand_memory), 5 / 24)
                self.assertEqual(self.choose(game, bot), confirm)
                game.execute(confirm)
                self.assertEqual(game.state.current_color(), R)
                self.assertEqual(self.choose(game, observed(game, policy, R, limit=0)), HAUL)
                game.execute(HAUL)
                self.assertEqual(tuple(sf.get_player_freqdeck(game.state, B)), (0, 1, 1, 1, 0))
                self.assertEqual(tuple(sf.get_player_freqdeck(game.state, R)), (0, 0, 5, 3, 13))

    def test_vetoed_supplier_does_not_make_an_unprofitable_counter_attractive(self):
        for accepts in (False, True):
            game, _ = turn60()
            s = game.state
            s.current_prompt = ActionPrompt.PLAY_TURN
            s.player_state[sf.player_key(s, W) + "_HAS_ROLLED"] = True
            s.player_state[sf.player_key(s, O) + "_KNIGHT_IN_HAND"] = 0
            set_public_points(game, O, 9)
            set_public_points(game, B, 9)
            set_hand(game, W, (1, 0, 0, 0, 3))
            set_hand(game, O, (0, 1, 1, 3, 0))
            set_hand(game, B, (0, 1, 1, 0, 0))
            set_hand(game, R, (0,) * 5)
            offer = (1, 0, 0, 0, 0, 0, 0, 0, 2, 0)
            counter = (1, 0, 0, 0, 0, 0, 0, 1, 0, 0)
            game.execute(Action(W, T.OFFER_TRADE, offer))
            while s.current_color() != W:
                c = s.current_color()
                if c == B:
                    game.execute(Action(B, T.COUNTER_TRADE, counter))
                else:
                    kind = T.ACCEPT_TRADE if c == O and accepts else T.REJECT_TRADE
                    game.execute(next(a for a in game.playable_actions if a.action_type == kind))
            for policy in (Core, Lean):
                with self.subTest(policy=policy.__module__, accepts=accepts):
                    bot = observed(game, policy, W)
                    self.assertIn(Action(W, T.CONFIRM_TRADE, counter + (B,)), game.playable_actions)
                    priced = best_exchange(game, W, game.playable_actions, bot._hand_memory, True)
                    if accepts:
                        self.assertEqual(priced, Action(W, T.CONFIRM_TRADE, offer + (O,)))
                        self.assertEqual(added_risk(game, priced, bot._hand_memory), 1.)
                    else:
                        self.assertEqual(priced.action_type, T.CANCEL_TRADE)
                    self.assertEqual(self.choose(game, bot).action_type, T.CANCEL_TRADE)
