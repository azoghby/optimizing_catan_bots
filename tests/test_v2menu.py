"""Live prices must stay linked to the precise OpenHex action that executes them."""
from copy import deepcopy
from random import Random
from unittest import TestCase, skipUnless
from unittest.mock import Mock

from catanatron.models.enums import ActionType as T

from evaluations.goal_auction import Candidate as Auction
from evaluations.goal_v2sites import Candidate as Sites
from evaluations.hexbridge.agent import Seat
from evaluations.v2clock import Clock, PROFILES
from evaluations.v2menu import Core, MenuSeat, menu
from .test_v2win import road_position

try:
    from openhex import GameConfig, GameState, OpenHexEngine, PlayerColor, generate_standard_board, to_json
    from openhex.json_codec import (
        _action_from_json, convert_event_field_names, convert_state_field_names,
        normalize_action_fields, strip_static_board,
    )
    from openhex.state import DiceResult
    from openhex.types import Resource
    from services.hidden_info import filter_event_for_player, filter_state_for_player
except ImportError:
    OpenHexEngine = None


def trade(tid, owner, give, take, parent=None, accepting=()):
    return dict(tradeId=tid, proposer=owner, counterTo=parent, offering=give,
                requesting=take, accepting=list(accepting), rejected=[])


class LivePrices(TestCase):
    def setUp(self):
        self.g, hero, rival = road_position()
        self.name = hero.name.lower()
        self.rival = rival.name.lower()
        self.original = trade(3, self.name, {"sheep": 1}, {"ore": 1}, accepting=[self.rival])
        self.winning = trade(4, self.rival, {"wood": 1}, {"sheep": 1}, 3)
        self.other = trade(5, self.rival, {"wheat": 1}, {"sheep": 1}, 3)

    def test_affordability_and_equivalent_terms(self):
        second = self.g.state.colors[2].name.lower()
        also = trade(6, self.name, {"sheep": 1}, {"wood": 1}, accepting=[self.rival, second])
        expensive = trade(7, self.rival, {"ore": 2}, {"brick": 2}, 3)
        prices = menu(self.g, [self.winning, self.original, self.other, also, expensive])
        self.assertEqual(len(prices), 5)  # Cancel and four distinct (terms, partner) pairs.
        self.assertEqual([m["partner"] for m in prices.values() if m["tradeId"] == 6],
                         [self.rival, second])
        self.assertEqual({m["tradeId"] for m in prices.values()}, {3, 5, 6})
        self.assertEqual(len(menu(self.g, [also], left=[self.rival])), 2)

    def test_winning_price_keeps_its_id_even_after_original_closes(self):
        seat = MenuSeat.__new__(MenuSeat)
        seat.geometry = Mock()
        seat.geometry.project.return_value = self.g
        seat.policy = Core
        for prices in ([self.original, self.winning, self.other],
                       [self.other, self.winning], [self.winning, self.other]):
            state = dict(currentPlayer=self.name, trades=prices)
            self.assertEqual(seat.decide(state, self.name, [], allow_offers=False),
                             dict(type="confirmTrade", tradeId=4))

    def test_only_unaffordable_counters_left(self):
        pricey = dict(self.winning, requesting={"wood": 1})
        prices = menu(self.g, [pricey])
        self.assertEqual(len(prices), 1)
        self.assertEqual(next(iter(prices)).action_type, T.CANCEL_TRADE)
        self.assertEqual(next(iter(prices.values())), dict(type="rejectTrade", tradeId=4))

    def test_supplier_placeholder_is_not_an_affordability_check(self):
        # The bridge fills hidden hands with arbitrary cards from the
        # public stock. A counter is stronger evidence than that placeholder.
        from .test_trades import set_hand

        _, rival, other, _ = self.g.state.colors
        set_hand(self.g, other, (0, 0, 0, 0, 1))
        before = menu(self.g, [self.winning])
        set_hand(self.g, rival, (0, 0, 0, 0, 1))
        set_hand(self.g, other, (1, 0, 0, 0, 0))
        self.assertEqual(menu(self.g, [self.winning]), before)
        self.assertEqual(len(before), 2)


@skipUnless(OpenHexEngine, "Requires the pinned OpenHex reference engine")
class EngineTrade(TestCase):
    def setUp(self):
        self.engine = OpenHexEngine(Random(1))
        self.s = GameState.new_game(GameConfig(), generate_standard_board(7), list(PlayerColor))
        self.s.is_setup_phase = False
        self.s.current_player = PlayerColor.RED
        self.s.dice = DiceResult(3, 4)
        self.s.pending_action = None
        self.s.turn_number = 1
        payout = dict(red=dict(wood=1, sheep=1, wheat=1), blue=dict(ore=1, brick=1, wheat=1))
        for player in self.s.players:
            player.hand = {Resource(k): v for k, v in payout.get(player.color.value, {}).items()}
            for r, n in player.hand.items():
                self.s.bank[r] -= n
        self.logs = [dict(type="resourcesProduced", production=payout)]
        board = convert_state_field_names(to_json(self.s))["board"]
        self.seat = MenuSeat(board)
        self.old = Seat(board)
        self.old.policy = Core
        self.act("red", type="proposeTrade", offering={"wood": 1}, requesting={"brick": 1})

    def act(self, player, **move):
        action = _action_from_json(normalize_action_fields(dict(move, player=player)))
        result = self.engine.execute_action(self.s, action)
        self.assertTrue(result.success, result.error)
        self.s = result.state
        self.logs.extend(convert_event_field_names(filter_event_for_player(to_json(e), "red"))
                         for e in result.events)

    def view(self):
        public = filter_state_for_player(to_json(self.s), "red")
        return convert_state_field_names(strip_static_board(public))

    def test_counter_beats_live_acceptance_and_later_counter(self):
        self.act("blue", type="acceptTrade", tradeId=1)
        for offered in ("ore", "wheat"):
            self.act("blue", type="proposeTrade", counterTo=1, offering={offered: 1}, requesting={"wood": 1})
        view = self.view()
        before = deepcopy((view, self.logs))
        self.assertEqual(self.old.decide(view, "red", self.logs), dict(type="cancelTrade", tradeId=1))
        move = self.seat.decide(view, "red", self.logs)
        self.assertEqual(move, dict(type="confirmTrade", tradeId=2))
        self.assertEqual((view, self.logs), before)
        self.act("red", **move)
        self.assertEqual(self.s.trades, [])
        self.assertEqual(self.s.get_player(PlayerColor.RED).hand,
                         {Resource.ORE: 1, Resource.WHEAT: 1, Resource.SHEEP: 1})

    def test_revised_answer_and_second_original(self):
        self.act("blue", type="acceptTrade", tradeId=1)
        self.act("blue", type="withdrawTradeAnswer", tradeId=1)
        self.act("red", type="proposeTrade", offering={"wood": 1}, requesting={"ore": 1})
        self.act("blue", type="acceptTrade", tradeId=2)
        move = self.seat.decide(self.view(), "red", self.logs)
        self.assertEqual(move, dict(type="confirmTrade", tradeId=2, partner="blue"))
        self.act("red", **move)
        self.assertEqual(self.s.trades, [])

    def test_short_clock_decline_clears_all_prices_in_one_action(self):
        self.act("blue", type="proposeTrade", counterTo=1, offering={"ore": 1}, requesting={"wood": 2})
        self.assertEqual(self.seat.decide(self.view(), "red", self.logs), dict(type="cancelTrade", tradeId=1))
        move = self.seat.decide(self.view(), "red", self.logs, allow_offers=False)
        self.assertEqual(move, dict(type="endTurn"))
        self.act("red", **move)
        self.assertEqual(self.s.trades, [])

    def test_latency_handoff_keeps_profitable_counter_for_both_policies(self):
        self.act("blue", type="acceptTrade", tradeId=1)
        self.act("blue", type="proposeTrade", counterTo=1, offering={"ore": 1}, requesting={"wood": 1})
        for policy in (Sites, Auction):
            with self.subTest(policy=policy.__module__):
                self.seat.policy = policy
                clock = Clock(PROFILES["tail"], handoff=True)
                clock.left = 22500
                move = clock.decide(self.seat.decide, self.view(), "red", self.logs)
                self.assertEqual(move, dict(type="confirmTrade", tradeId=2))
                self.assertEqual(clock.totals["late_deals"], 1)
        self.act("red", **move)
        self.assertEqual(self.s.trades, [])

    def test_latency_handoff_clears_detached_unaffordable_prices(self):
        for resource in ("ore", "brick", "wheat"):
            self.act("blue", type="proposeTrade", counterTo=1, offering={resource: 1}, requesting={"wood": 2})
        self.act("red", type="cancelTrade", tradeId=1)
        self.assertEqual(len(self.s.trades), 3)
        for policy in (Sites, Auction):
            with self.subTest(policy=policy.__module__):
                self.seat.policy = policy
                clock = Clock(PROFILES["tail"], handoff=True)
                clock.left = 22500
                move = clock.decide(self.seat.decide, self.view(), "red", self.logs)
                self.assertEqual(move, dict(type="endTurn"))
                self.assertEqual(clock.totals["clears"], 1)
        self.act("red", **move)
        self.assertEqual(self.s.trades, [])
