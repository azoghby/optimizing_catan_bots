from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from catanatron.game import is_valid_action
from catanatron.models.enums import Action, ActionPrompt as P, ActionRecord, ActionType as T

from evaluations import goal_v3city as city
from evaluations.goal_v3hold import Candidate as Hold
from evaluations.v3_memory import support
from tests.test_trades import opening, set_hand, set_public_points


class CityTests(TestCase):
    def setUp(self):
        self.g = opening()
        self.s = self.g.state
        self.h = self.s.current_color()
        self.name = self.h.name.lower()
        self.events = [self.event('setupSettlementPlaced') for _ in range(2)] + [
            self.event('setupResourcesGranted', resources={'sheep': 1, 'ore': 2}),
            self.event('diceRolled'),
            dict(type='resourcesProduced', production={self.name: {'wheat': 2}})]
        set_hand(self.g, self.h, (0, 0, 1, 2, 2))
        self.draw = Action(self.h, city.DRAW, None)
        self.end = Action(self.h, T.END_TURN, None)

    def event(self, kind, **kw):
        return dict(type=kind, player=self.name, **kw)

    def seat(self, cls=city.Candidate):
        bot = cls(self.h)
        bot._messages = self.events
        bot._observed = SimpleNamespace(matches=lambda g: g is self.g, index=len(self.s.action_records),
                                        worlds=[True])
        return bot

    def option(self, bot=None, move=None, deadline=float('inf')):
        return city.alternative(bot or self.seat(), self.g, self.g.playable_actions,
                                move or self.draw, deadline)

    def next_turn(self, **gain):
        self.events.extend([self.event('turnEnded'), self.event('diceRolled'),
                            dict(type='resourcesProduced', production={self.name: gain})])
        self.s.action_records.extend([ActionRecord(self.end, None),
                                      ActionRecord(Action(self.h, T.ROLL, None), (2, 4))])
        set_hand(self.g, self.h, tuple(a+b for a, b in zip((0, 0, 1, 2, 2), city.bundle(gain))))

    def test_identical_entry_no_second_pass(self):
        for cls in city.Candidate, Hold:
            self.assertTrue(support(cls))
            self.assertEqual(self.option(self.seat(cls)), self.end)
        self.next_turn()
        self.assertIsNone(self.option(self.seat(Hold)))
        bot = self.seat()
        bot.limit = 0
        self.assertIsNone(self.option(bot))
        self.next_turn(ore=1)
        self.assertIsNone(self.option())

    def test_funded_follow_up_and_comparator(self):
        self.next_turn(ore=1)
        build = self.option()
        self.assertIn(build, self.g.playable_actions)
        self.assertEqual(build.action_type, T.BUILD_CITY)
        self.assertIsNone(self.option(self.seat(Hold)))
        self.g.execute(build)
        self.assertEqual(self.s.board.buildings[build.value], (self.h, 'CITY'))

    def test_bank_close_requires_actual_stock(self):
        self.next_turn(sheep=3)
        pay = self.option()
        self.assertIn(pay, self.g.playable_actions)
        self.assertEqual(pay.action_type, T.MARITIME_TRADE)
        self.assertEqual(pay.value[-1], 'ORE')
        self.s.resource_freqdeck[4] = 0
        bot = self.seat()
        bot.limit = 0
        self.assertIsNone(self.option(bot))

    def test_single_closing_bid_and_disabled_offers(self):
        self.next_turn()
        bot = self.seat()
        bot._observed.posterior = lambda *args: (None, None, {self.s.colors[1]: [(0, 0, 0, 0, 1)]})
        set_hand(self.g, self.s.colors[1], (0, 0, 0, 0, 1))
        bid = self.option(bot)
        self.assertEqual(bid.action_type, T.OFFER_TRADE)
        self.assertEqual(bid.value, (0, 0, 1, 0, 0, 0, 0, 0, 0, 1))
        self.assertTrue(is_valid_action(self.g.playable_actions, self.s, bid))
        bot.limit = 0
        self.assertIsNone(self.option(bot))
        self.s.action_records.append(ActionRecord(bid, None))
        self.assertIsNone(self.option())

    def test_off_turn_sale_preserves_wheat_only_during_carry(self):
        self.s.current_turn_index = 1
        self.s.current_prompt = P.DECIDE_TRADE
        accept = Action(self.h, T.ACCEPT_TRADE, (1, 0, 0, 0, 0, 0, 0, 0, 1, 0))
        reject = Action(self.h, T.REJECT_TRADE, accept.value)
        self.g.playable_actions = [accept, reject]
        self.events.append(self.event('turnEnded'))
        self.assertEqual(self.option(move=accept), reject)
        self.assertIsNone(self.option(self.seat(Hold), accept))
        self.events.extend([self.event('diceRolled'), self.event('turnEnded')])
        self.assertIsNone(self.option(move=accept))

    def test_missing_ledger_expiry_and_rival_threat(self):
        self.assertIsNone(self.option(deadline=0))
        unknown = self.seat()
        unknown._observed = None
        self.assertIsNone(self.option(unknown))
        self.events.append(dict(type='resourceStolen', player='red', target=self.name))
        self.assertIsNone(self.option())
        self.events.pop()
        set_public_points(self.g, self.s.colors[1], 7)
        self.assertIsNone(self.option())
        set_public_points(self.g, self.s.colors[1], 2)
        set_public_points(self.g, self.h, 9)
        self.assertIsNone(self.option())

    def test_trade_and_theft_ledger_conservation(self):
        self.events.extend([dict(type='tradeExecuted', player='red', partner=self.name,
                                 offering={'wheat': 1}, requesting={'sheep': 1}),
                            dict(type='monopolyPlayed', player='red', collected={self.name: 3},
                                 resource='wheat'),
                            self.event('resourceStolen', target='red', resource='sheep')])
        self.assertEqual(city.window(self.events, self.name, (0, 0, 1, 0, 2), 7, True), 0)
        self.assertIsNone(city.window(self.events, self.name, (0, 0, 1, 1, 2), 7, True))

    def test_expired_option_and_privacy(self):
        self.s.development_listdeck.reverse()
        self.s.player_state['P1_ACTUAL_VICTORY_POINTS'] = 9
        self.assertEqual(self.option(), self.end)
        with patch.object(city.Champion, 'decide', return_value=self.draw), patch.object(
                city, 'alternative', return_value=self.end), patch.object(
                    city, 'monotonic', side_effect=[1, 3]):
            self.assertEqual(self.seat().decide(self.g, self.g.playable_actions), self.draw)

    def test_late_entry_and_over_limit_hand_do_not_pass(self):
        self.assertFalse(city.reserve((2, 0, 1, 2, 2), 7))
        self.assertFalse(city.reserve((0, 0, 1, 2, 2), 5))
        for _ in range(6):
            self.events[3:3] = [self.event('diceRolled'), self.event('turnEnded')]
        self.assertIsNone(self.option())

    def test_funded_or_contested_expansion_has_priority(self):
        from bots.land_strategy import SETTLEMENT
        from evaluations.goal_v3expand import Target
        sites = [Target(city.CITY, 14, None, 12, 1.), Target(SETTLEMENT, 9, None, 8, .35)]
        with patch.object(city, 'targets', return_value=sites):
            self.events.append(dict(type='resourcesProduced', production={self.name: {'wood': 1}}))
            set_hand(self.g, self.h, (1, 0, 1, 2, 2))
            self.assertIsNone(self.option())
        with patch.object(city, 'projects', return_value=[SETTLEMENT]), patch.object(
                city, 'funded', return_value=True):
            self.assertIsNone(self.option())

    def test_prior_purchase_and_bad_setup_close_window(self):
        self.events.insert(3, self.event('devCardBought'))
        self.assertIsNone(self.option())
        self.events.pop(3)
        self.events.pop(0)
        self.assertIsNone(self.option())
