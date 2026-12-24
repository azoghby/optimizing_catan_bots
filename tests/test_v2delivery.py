"""Cross-check the evaluation-only Sites adapter against the pinned engine."""
from collections import Counter
from copy import deepcopy
from unittest import TestCase, skipUnless
from unittest.mock import patch

from evaluations.goal_v2sites import Candidate as Sites
from evaluations.goal_v2unique import Candidate as Unique
from evaluations.hexbridge.agent import Seat
from evaluations.v2delivery import LocalV2Seat, needs_menu
from tests import test_v2departures as departures
from tests import test_v2menu as prices


def paired(seed, seat, transfer):
    """Compare outgoing actions on the same sequentially answered game."""
    from evaluations.hexbridge import local
    from evaluations.v2field import field_for

    counts = Counter()

    class Pair(LocalV2Seat):
        def __init__(self, board):
            super().__init__(board)
            self.cached = LocalV2Seat(board, cached=True)
            self.control = Seat(board, "expert")
            self.control.policy = Sites

        def decide(self, d, hero, events):
            move = super().decide(d, hero, events)
            for other in (self.cached, self.control):
                check = other.decide(d, hero, events)
                if (move != check or self.target != other.target
                        or self.search_stats != other.search_stats):
                    raise AssertionError((seed, len(events), type(other), move, check))
            counts["calls"] += 1
            counts["menu"] += needs_menu(d, hero, True)
            counts["responses"] += bool(d["trades"] and hero != d["currentPlayer"])
            counts["counters"] += move.get("counterTo") is not None
            return move

    def make(board, mode):
        return Pair(board) if mode == "expert" else Seat(board, mode)

    with patch.object(local, "Seat", make):
        row = local.run(seed, "expert", seat, matched=True, action_limit=6000,
                        rival_policy=field_for(seed, seat) if transfer else None)
    counts["actions"] = row["actions"]
    return counts


def sample():
    for transfer in (False, True):
        total = Counter()
        for seat in range(4):
            seed = 95317000 + 4 * transfer + seat
            row = paired(seed, seat, transfer)
            total.update(row)
            print(seed, row, flush=True)
        print("transfer" if transfer else "normal", total, flush=True)


class Routing(TestCase):
    def test_only_open_a_wider_menu_when_needed(self):
        original = prices.trade(1, "red", {"wood": 1}, {"ore": 1}, accepting=["blue"])
        other = prices.trade(2, "white", {"ore": 1}, {"brick": 1}, 1)
        rival = prices.trade(3, "blue", {"wheat": 1}, {"wood": 1}, 1)
        d = dict(currentPlayer="red", trades=[original, other])
        self.assertFalse(needs_menu(d, "red", True))
        self.assertTrue(needs_menu(d, "red", False))
        self.assertTrue(needs_menu(dict(d, leftPlayers=["blue"]), "red", True))
        for trades in ([other], [original, rival], [original, other, dict(other, tradeId=4)],
                       [original, dict(other, counterTo=7)], [original, dict(original, tradeId=4)]):
            state = dict(d, trades=trades)
            self.assertTrue(needs_menu(state, "red", True))
            self.assertFalse(needs_menu(state, "white", True))
            self.assertFalse(needs_menu(dict(state, pendingAction={"type": "rollDice"}), "red", True))

    def test_limit_is_per_actor_and_invalid_limits_fail(self):
        from catanatron import Color

        with patch.object(Seat, "__init__", return_value=None):
            for cached in (False, True):
                seat = LocalV2Seat(None, cached=cached, limit=3)
                actor = seat.policy(Color.BLUE)
                self.assertIsInstance(actor, Unique)
                self.assertEqual(actor.limit, 3)
                actor.limit = 0
                self.assertEqual(seat.policy(Color.BLUE).limit, 3)
            for invalid in (True, -1, 1.5):
                with self.assertRaises(ValueError):
                    LocalV2Seat(None, limit=invalid)


@skipUnless(prices.OpenHexEngine, "Requires the pinned OpenHex engine")
class LocalComposition(TestCase):
    def setUp(self):
        self.match = prices.EngineTrade()
        self.match.setUp()
        self.board = prices.convert_state_field_names(prices.to_json(self.match.s))["board"]

    def both(self, expected, *, allow=True, limit=None):
        state = self.match.view()
        before = deepcopy((state, self.match.logs))
        for cached in (False, True):
            seat = LocalV2Seat(self.board, cached=cached, limit=limit)
            for _ in range(2):
                move = seat.decide(state, "red", self.match.logs, allow_offers=allow)
                self.assertEqual(move, expected)
                self.assertEqual((state, self.match.logs), before)
            if cached:
                self.assertGreater(seat.actors.cache.reused, 0)

    def test_full_menu_keeps_the_profitable_earlier_price_even_when_limited(self):
        self.match.act("blue", type="acceptTrade", tradeId=1)
        for r in ("ore", "wheat"):
            self.match.act("blue", type="proposeTrade", counterTo=1,
                           offering={r: 1}, requesting={"wood": 1})
        expected = dict(type="confirmTrade", tradeId=2)
        self.both(expected)
        self.both(expected, allow=False, limit=3)
        self.both(expected, limit=0)
        self.match.act("red", **expected)
        self.assertFalse(self.match.s.trades)

    def test_short_clock_detached_counter_and_limit_zero(self):
        self.match.act("blue", type="proposeTrade", counterTo=1,
                       offering={"ore": 1}, requesting={"wood": 2})
        self.match.act("red", type="cancelTrade", tradeId=1)
        expected = dict(type="endTurn")
        self.both(expected, allow=False)
        self.both(expected, limit=0)
        self.match.act("red", **expected)
        self.assertFalse(self.match.s.trades)

    def test_departure_win_precedes_menu_and_actor(self):
        for roads in (False, True):
            _, state = departures.fixture(roads=roads, rolled=True)
            board = prices.convert_state_field_names(prices.to_json(state))["board"]
            d = departures.view(state)
            # The pinned engine permits moving with an open quote and clears
            # remaining trades before resolving the winning action.
            if roads:
                offer = dict(type="proposeTrade", offering={"wood": 1}, requesting={"ore": 1})
                action = prices._action_from_json(dict(offer, player=state.current_player.value))
                result = self.match.engine.execute_action(state, action)
                self.assertTrue(result.success, result.error)
                state = result.state
                d = departures.view(state)
                self.assertTrue(d["trades"])
            for cached in (False, True):
                seat = LocalV2Seat(board, cached=cached, limit=0)
                seat.policy = self.fail
                move = seat.decide(d, state.current_player.value, [])
                self.assertEqual(move["type"], "buildRoad" if roads else "playKnight")
                action = prices._action_from_json(dict(prices.normalize_action_fields(move),
                                                       player=state.current_player.value))
                actual = self.match.engine.execute_action(state, action)
                self.assertTrue(actual.success, actual.error)
                self.assertEqual(actual.state.winner, state.current_player)
                self.assertFalse(actual.state.trades)
                self.assertIsNone(seat.decide(d, state.left_players[0].value, []))

    def test_counter_rejection_preserves_original_id_across_cached_prompts(self):
        # Two overlapping originals suppress one reply in the projected history.
        # Unique consults the complete filtered event stream in both cache modes.
        import openhex as oh

        state = oh.GameState.new_game(oh.GameConfig(), oh.generate_standard_board(1), list(oh.PlayerColor))
        state.is_setup_phase, state.pending_action, state.dice = False, None, prices.DiceResult(3, 5)
        active, hero = state.turn_order[:2]
        state.current_player = active
        payout = {active.value: {"sheep": 2, "ore": 2}, hero.value: {"wheat": 2}}
        events = [dict(type="resourcesProduced", production=payout)]
        for owner in (active, hero):
            for resource, n in payout[owner.value].items():
                state.get_player(owner).hand[oh.Resource(resource)] = n
                state.bank[oh.Resource(resource)] -= n
        board = prices.convert_state_field_names(oh.to_json(state))["board"]
        seats = [LocalV2Seat(board, cached=cached) for cached in (False, True)]

        def send(player, move):
            nonlocal state
            action = prices._action_from_json(dict(prices.normalize_action_fields(move), player=player.value))
            result = self.match.engine.execute_action(state, action)
            self.assertTrue(result.success, result.error)
            state = result.state
            events.extend(prices.convert_event_field_names(prices.filter_event_for_player(
                oh.to_json(e), hero.value)) for e in result.events)

        def choose():
            raw = prices.filter_state_for_player(oh.to_json(state), hero.value)
            d = prices.convert_state_field_names(prices.strip_static_board(raw))
            moves = [seat.decide(d, hero.value, events) for seat in seats]
            self.assertEqual(moves[0], moves[1])
            return moves[0]

        for r in ("ore", "sheep"):
            send(active, dict(type="proposeTrade", offering={r: 1}, requesting={"wheat": 2}))
        first = choose()
        self.assertEqual(first["counterTo"], 1)
        send(hero, first)
        send(active, dict(type="rejectTrade", tradeId=3))
        repeat = choose()
        self.assertEqual(repeat, dict(type="rejectTrade", tradeId=1))
        send(hero, repeat)
        self.assertGreater(seats[1].actors.cache.reused, 0)
