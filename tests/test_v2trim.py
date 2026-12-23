"""Check Auction's price filter at the public observation and final bidding layers."""

import unittest

from catanatron import state_functions as sf
from catanatron.models.enums import Action, ActionType as T, RESOURCES

from evaluations.goal_v2margin import Candidate as Margin
from evaluations.goal_v2trim import Candidate, exhausted, refusals, stale
from evaluations.goal_v2win import Candidate as Win
from tests.test_trades import opening, set_hand, set_public_points
from tests.test_v2win import answer, road_position, SHEEP_WOOD


SHEEP = (0, 0, 1, 0, 0)
WOOD_BRICK = (1, 1, 0, 0, 0)
PRICE = SHEEP + WOOD_BRICK
FIRST = SHEEP + (1, 0, 0, 1, 0)
SECOND = SHEEP + (0, 1, 0, 1, 0)
CONCESSION = SHEEP + (0, 1, 0, 0, 0)
MENU = [(1., PRICE), (.2, CONCESSION)]


def fixture():
    g = opening()
    h, r, a, b = g.state.colors
    set_hand(g, h, SHEEP)
    set_hand(g, r, (1, 1, 0, 1, 0))
    set_hand(g, a, (0,) * 5)
    set_hand(g, b, (0,) * 5)
    return g, h, r


def decline(g, h, *prices):
    for price in prices:
        g.execute(Action(h, T.OFFER_TRADE, price))
        answer(g, None)


def observe(g, h, policy=Candidate):
    resources = [r.lower() for r in RESOURCES]
    production = {c.name.lower(): dict(zip(resources, sf.get_player_freqdeck(g.state, c)))
                  for c in g.state.colors}
    bot = policy(h)
    bot.observe_openhex(g, [dict(type='resourcesProduced', production=production)])
    return bot


class Combined(Win, Margin, Candidate):
    pass


class TrimTests(unittest.TestCase):
    def test_keep_first_probe_and_later_concession(self):
        g, h, _ = fixture()
        decline(g, h, FIRST)
        self.assertEqual(observe(g, h).rank(g.state, h, MENU), PRICE)
        decline(g, h, SECOND)
        self.assertEqual(observe(g, h).rank(g.state, h, MENU), CONCESSION)

    def test_dominated_price_and_virtual_cap(self):
        g, h, _ = fixture()
        decline(g, h, SHEEP_WOOD)
        bot = observe(g, h)
        self.assertEqual(bot.rank(g.state, h, MENU), CONCESSION)
        bot.limit = 2
        self.assertIsNone(bot.rank(g.state, h, MENU))

    def test_no_double_count_of_duplicate_rejections(self):
        hand = (1, 1, 0, 1, 0)
        self.assertFalse(exhausted({FIRST, FIRST}, SHEEP, WOOD_BRICK, hand))
        self.assertFalse(exhausted({FIRST, (0, 0, 0, 0, 1) + SECOND[5:]}, SHEEP, WOOD_BRICK, hand))

    def test_inability_is_not_disinterest(self):
        # The supplier can afford the new pair but was missing wheat for both old prices.
        rejected = {"blue": {FIRST, SECOND}}
        hands = {"blue": [WOOD_BRICK, (1, 1, 0, 1, 0)]}
        self.assertFalse(stale(PRICE, rejected, hands, {"blue": sum}))

    def test_counter_reopens_instead_of_counting_as_rejection(self):
        g, h, r = fixture()
        decline(g, h, SHEEP_WOOD)
        g.execute(Action(h, T.OFFER_TRADE, FIRST))
        answer(g, r, counter=CONCESSION)
        g.execute(next(a for a in g.playable_actions if a.action_type == T.CANCEL_TRADE))
        self.assertNotIn(r, refusals(g.state, h))
        self.assertEqual(observe(g, h).rank(g.state, h, MENU), PRICE)

    def test_completed_trade_clears_negative_evidence(self):
        g, h, r = fixture()
        set_hand(g, h, (0, 0, 2, 0, 0))
        decline(g, h, FIRST, SECOND)
        g.execute(Action(h, T.OFFER_TRADE, SHEEP_WOOD))
        answer(g, r)
        g.execute(next(a for a in g.playable_actions if a.action_type == T.CONFIRM_TRADE))
        self.assertFalse(refusals(g.state, h))

    def test_untried_supplier_vetoes_skip(self):
        g, h, r = fixture()
        c = g.state.colors[2]
        samples = {r: [(1, 1, 0, 1, 0)], c: [WOOD_BRICK]}
        self.assertFalse(stale(PRICE, {r: {FIRST, SECOND}}, samples, {r: sum, c: sum}))
        samples[c] = [(1, 0, 0, 0, 0)]
        self.assertTrue(stale(PRICE, {r: {FIRST, SECOND}}, samples, {r: sum, c: sum}))

    def test_one_profitable_world_preserves_the_price(self):
        g, h, r = fixture()
        decline(g, h, FIRST, SECOND)
        set_hand(g, r, (1, 1, 0, 1, 1))
        self.assertEqual(observe(g, h).rank(g.state, h, MENU), PRICE)

    def test_guard_without_current_posterior(self):
        g, h, _ = fixture()
        bot = observe(g, h)
        decline(g, h, FIRST, SECOND)
        self.assertEqual(bot.rank(g.state, h, MENU), PRICE)
        self.assertEqual(Candidate(h).rank(g.state, h, MENU), PRICE)
        set_public_points(g, h, 8)
        self.assertEqual(observe(g, h).rank(g.state, h, MENU), PRICE)

    def test_combination_keeps_finishes_and_filters_bids(self):
        g, h, _ = fixture()
        decline(g, h, FIRST, SECOND)
        self.assertEqual(observe(g, h, Combined).rank(g.state, h, MENU), CONCESSION)
        g, h, r = road_position()
        g.execute(Action(h, T.OFFER_TRADE, SHEEP_WOOD))
        answer(g, r)
        for kind in (T.CONFIRM_TRADE, T.BUILD_ROAD):
            move = Combined(h).decide(g, g.playable_actions)
            self.assertEqual(move.action_type, kind)
            g.execute(move)
        self.assertEqual(g.winning_color(), h)
