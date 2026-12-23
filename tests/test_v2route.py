"""A sampled decision should survive the final Auction router."""
from unittest import TestCase
from unittest.mock import patch

from catanatron.game import is_valid_action
from catanatron.models.enums import Action, ActionRecord, ActionType as T
from catanatron.serialization import state_to_json

from bots.practice import Normal
from evaluations.goal_auction import Candidate as Auction
from evaluations.goal_v2route import Candidate, branches, market_bid, window
from tests.test_trades import opening, set_hand, set_public_points


class RouteTest(TestCase):
    def setUp(self):
        self.game = opening()
        state = self.game.state
        self.hero, self.left, self.right, self.last = state.colors
        set_public_points(self.game, self.hero, 5)
        self.bot = Candidate(self.hero)
        self.bot.budget = float("inf")
        self.deal((2, 3, 1, 0, 1))

    def deal(self, hand):
        state = self.game.state
        production = {}
        for color, cards in zip(state.colors, [hand, (0, 0, 0, 3, 0), (0, 0, 3, 0, 0), (0, 0, 0, 0, 3)]):
            set_hand(self.game, color, cards)
            names = ("wood", "brick", "sheep", "wheat", "ore")
            production[color.name.lower()] = {r: n for r, n in zip(names, cards) if n}
        self.events = [dict(type="resourcesProduced", production=production)]
        self.bot.observe_openhex(self.game, self.events)
        self.actions = self.game.playable_actions
        self.end = next(a for a in self.actions if a.action_type == T.END_TURN)

    def test_surrogate_never_evaluated_and_actual_offer_sent(self):
        bid = market_bid(self.bot, self.game, self.actions)
        self.assertIsNotNone(bid)
        placeholder = Action(self.hero, T.OFFER_TRADE, (0, 1, 0, 0, 0, 0, 0, 0, 1, 0))
        self.assertNotEqual(placeholder, bid)
        with patch.object(Normal, "decide", return_value=placeholder), patch.object(
                self.bot, "compare", side_effect=lambda g, choices, t: [[0.] * 4 for _ in choices]) as compare:
            actual = self.bot.decide(self.game, self.actions)
        menu = [m for m, _ in compare.call_args.args[1]]
        self.assertEqual([m for m in menu if m.action_type == T.OFFER_TRADE], [bid])
        self.assertEqual(actual, bid)
        self.assertEqual(self.bot.last_search, (4, 0))

    def test_market_cannot_overwrite_selected_bank_price_or_pass(self):
        self.deal((4, 1, 0, 0, 1))
        bank = next(a for a in self.actions if a.action_type == T.MARITIME_TRADE)
        self.assertIsNotNone(market_bid(self.bot, self.game, self.actions))
        for want in (bank, self.end):
            if want.action_type == T.END_TURN:
                self.deal((2, 3, 1, 0, 1))  # Road or pass, no bank alternative.
            def select_branch(game, choices, started):
                return [[float(m == want)] * 4 for m, _ in choices]

            with patch.object(Normal, "decide", return_value=want), patch.object(
                    self.bot, "compare", side_effect=select_branch) as compare:
                actual = self.bot.decide(self.game, self.actions)
            menu = [m for m, _ in compare.call_args.args[1]]
            self.assertEqual(len(set(menu)), len(menu))
            self.assertLessEqual(len(menu), 3)
            self.assertEqual(menu[0].action_type, T.OFFER_TRADE)
            self.assertEqual(actual, want)
            self.assertEqual(actual, menu[self.bot.last_search[1]])
            self.assertNotEqual(self.bot.last_search[1], 0)

    def test_offer_can_be_compared_against_a_purchase(self):
        self.deal((1, 0, 1, 2, 2))
        draw = next(a for a in self.actions if a.action_type == T.BUY_DEVELOPMENT_CARD)
        price = market_bid(self.bot, self.game, self.actions)
        self.assertIsNotNone(price)
        with patch.object(Normal, "decide", return_value=draw), patch.object(
                self.bot, "compare", side_effect=lambda g, choices, t:
                [[float(m == price)] * 4 for m, _ in choices]):
            self.assertEqual(self.bot.decide(self.game, self.actions), price)
        self.assertEqual(self.bot.last_search, (4, 1))

    def test_no_budget_and_disabled_bidding(self):
        self.bot.budget = 0
        base = Auction(self.hero)
        base.budget = 0
        base.observe_openhex(self.game, self.events)
        self.assertEqual(self.bot.decide(self.game, self.actions), base.decide(self.game, self.actions))
        self.assertIsNone(self.bot.last_search)
        self.bot.limit = 0
        self.assertIsNone(market_bid(self.bot, self.game, self.actions))
        menu = branches(self.game, self.actions, self.end, self.end, None)
        self.assertFalse(any(m.action_type == T.OFFER_TRADE for m, _ in menu))

    def test_second_fork_needs_material_change_and_no_intervening_spend(self):
        state = self.game.state
        for sequence, expected in [
            ([], 1), ([T.OFFER_TRADE, T.CANCEL_TRADE], 0),
            ([T.OFFER_TRADE, T.CANCEL_TRADE, T.OFFER_TRADE, T.CONFIRM_TRADE], 2),
            ([T.BUILD_CITY], 2), ([T.BUILD_SETTLEMENT], 2),
            ([T.MARITIME_TRADE], 0), ([T.BUILD_ROAD], 0),
            ([T.CONFIRM_TRADE, T.BUILD_CITY], 0), ([T.CONFIRM_TRADE, T.OFFER_TRADE], 0),
            ([T.END_TURN], 0),
        ]:
            with self.subTest(sequence=sequence):
                records = [ActionRecord(Action(self.hero, kind, None), None) for kind in sequence]
                with patch.object(state, "action_records", state.action_records + records):
                    self.assertEqual(window(state, self.hero), expected)

    def test_one_followup_after_actual_confirmed_offer_and_timeout_fallback(self):
        game, state = self.game, self.game.state
        # Trade a surplus brick for a wheat. The two remaining wood and
        # brick still support a road. One supplier can accept this price.
        terms = (0, 1, 0, 0, 0, 0, 0, 0, 1, 0)
        game.execute(Action(self.hero, T.OFFER_TRADE, terms))
        while state.current_color() != self.hero:
            kind = T.ACCEPT_TRADE if state.current_color() == self.left else T.REJECT_TRADE
            game.execute(next(a for a in game.playable_actions if a.action_type == kind))
        game.execute(next(a for a in game.playable_actions if a.action_type == T.CONFIRM_TRADE))
        self.assertEqual(window(state, self.hero), 2)
        road = next(a for a in game.playable_actions if a.action_type == T.BUILD_ROAD)
        for enabled in (True, False):
            fresh = Candidate(self.hero)
            fresh.followup = enabled
            with patch.object(Normal, "decide", return_value=road), patch.object(
                    fresh, "compare", side_effect=lambda g, choices, t:
                    [[0.]] + [[1.] for _ in choices[1:]]) as compare:
                self.assertEqual(fresh.decide(game, game.playable_actions), road)
                self.assertEqual(compare.call_count, int(enabled))
                self.assertEqual(fresh.last_search, (1, 0) if enabled else None)

    def test_paired_search_uses_public_view_and_leaves_live_game_unchanged(self):
        game, bot = self.game, self.bot
        rng = game.random.getstate()
        before = state_to_json(game)
        with patch.object(bot, "compare", wraps=bot.compare) as compare:
            actual = bot.decide(game, self.actions)
        menu = [m for m, _ in compare.call_args.args[1]]
        self.assertEqual(bot.last_search[0], 4)
        self.assertEqual(actual, menu[bot.last_search[1]])
        self.assertTrue(all(is_valid_action(self.actions, game.state, m) for m in menu))
        self.assertEqual(state_to_json(game), before)
        self.assertEqual(game.random.getstate(), rng)
        game.state.development_listdeck.reverse()
        set_hand(game, self.left, (0, 0, 3, 0, 0))
        set_hand(game, self.right, (0, 0, 0, 3, 0))
        fresh = Candidate(self.hero)
        fresh.budget = float("inf")
        fresh.observe_openhex(game, self.events)
        self.assertEqual(fresh.decide(game, game.playable_actions), actual)
        self.assertEqual(fresh.last_search, bot.last_search)
