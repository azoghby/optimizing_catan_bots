"""Opt-in seat wrapper checks against the frozen full-history observation hook."""
from unittest import TestCase
from unittest.mock import patch

from catanatron import Color
from catanatron.models.enums import Action, ActionRecord, ActionType as T

from evaluations.goal_auctionv22 import Candidate as Frozen
from evaluations.goal_v3adapt import Candidate as Adaptive
from evaluations.goal_v3retry import Candidate as Retry
from evaluations.hexbridge.agent import Seat
from evaluations.v3_memory import CachedSeat, support
from tests.test_goal_inference import game_with, payout, steal
from tests.test_trades import set_hand
from tests.test_v2memory import evidence


def observe(seat, game, observer, events):
    """Expose the fresh policy instance normally created by Seat.decide."""
    actor = seat.policy(observer)
    actor.observe_openhex(game, events)
    return actor


class CacheIntegrationTests(TestCase):
    def setUp(self):
        with patch("evaluations.hexbridge.agent.Geometry"):
            self.seat = CachedSeat({}, "expert")
        self.seat.policy = Frozen
        self.game = game_with(blue=dict(wood=2, ore=1))
        self.events = [payout(blue=dict(wood=2, ore=1))]

    def compare(self, observer=Color.RED):
        policy = self.seat.policy
        plain = policy(observer)
        plain.observe_openhex(self.game, self.events)
        with patch.object(Seat, "decide", observe):
            actual = self.seat.decide(self.game, observer, self.events)
        self.assertIs(self.seat.policy, policy)
        self.assertIsInstance(actual, type(plain))
        self.assertIs(actual._hand_memory, actual._observed)
        self.assertEqual(actual._messages, plain._messages)
        if plain._observed is None:
            self.assertIsNone(actual._observed)
        else:
            self.assertTrue(actual._observed.matches(self.game))
            self.assertEqual(evidence(actual._observed), evidence(plain._observed))
        return actual

    def test_reprojected_robber_then_theft_and_edited_earlier_record(self):
        tile = self.game.state.board.robber_coordinate
        records = self.game.state.action_records
        records.append(ActionRecord(Action(Color.ORANGE, T.MOVE_ROBBER, (tile, None)), None))
        self.compare()
        records[-1] = ActionRecord(Action(Color.ORANGE, T.MOVE_ROBBER, (tile, Color.BLUE)), None)
        set_hand(self.game, Color.BLUE, (2, 0, 0, 0, 0))
        set_hand(self.game, Color.ORANGE, (0, 0, 0, 0, 1))
        self.events.append(steal("orange", "blue"))
        initial = self.compare()
        self.assertGreater(len(initial._observed.worlds), 1)
        records.append(ActionRecord(Action(Color.ORANGE, T.END_TURN, None), None))
        self.compare()
        self.assertGreater(self.seat.prefix.reused, 0)
        # A suffix check alone would miss an edit that preserves the last record.
        before = self.seat.prefix.rebuilds
        other = next(pos for pos in self.game.state.board.map.land_tiles if pos != tile)
        records[-2] = ActionRecord(Action(Color.ORANGE, T.MOVE_ROBBER, (other, Color.BLUE)), None)
        self.compare()
        self.assertEqual(self.seat.prefix.rebuilds, before + 1)

    def test_event_only_evidence_is_not_cached_and_views_are_detached(self):
        self.seat.policy = Adaptive
        set_hand(self.game, Color.BLUE, (2, 0, 0, 0, 0))
        set_hand(self.game, Color.ORANGE, (0, 0, 0, 0, 1))
        self.events.append(steal("orange", "blue"))
        view = self.compare()._observed
        self.assertGreater(len(view.worlds), 1)
        view.worlds[0][Color.BLUE][0] += 5
        view.knights.odds[Color.ORANGE] = .04
        view.preferences[Color.BLUE].demand[2] = 100
        view.rng.random()
        self.compare()
        self.events.append(dict(type="tradeProposed", player="orange", tradeId=3,
                                offering={"ore": 1}, requesting={"wood": 1}))
        updated = self.compare()._observed
        self.assertEqual(len(updated.worlds), 1)
        self.assertEqual(updated.worlds[0][Color.ORANGE][-1], 1)

    def test_policy_observer_board_switch_and_missing_history(self):
        first = self.compare()
        old = self.seat.prefix
        self.compare(Color.BLUE)
        self.assertIsNot(self.seat.prefix, old)
        old = self.seat.prefix
        self.seat.policy = Retry
        second = self.compare(Color.BLUE)
        self.assertIsNot(self.seat.prefix, old)
        self.assertNotIsInstance(first, Retry)
        self.assertIsInstance(second, Retry)
        self.assertIsNot(first._observed, second._observed)
        self.game = game_with(blue=dict(wood=2, ore=1))
        again = self.compare(Color.BLUE)
        self.assertIs(again._observed.tiles, self.game.state.board.map.land_tiles)
        self.assertIsNot(again._observed.tiles, second._observed.tiles)
        events, self.events = self.events, []
        self.compare()
        self.assertIsNone(self.seat.prefix._evidence)
        self.assertFalse(self.seat.prefix._prefix)
        self.events = events
        self.compare()

    def test_independent_seats_share_no_mutable_evidence(self):
        first = self.compare()
        prefix = self.seat.prefix
        with patch("evaluations.hexbridge.agent.Geometry"):
            self.seat = CachedSeat({}, "expert")
        self.seat.policy = Frozen
        other = self.compare()
        self.assertIsNot(self.seat.prefix, prefix)
        self.assertIsNot(self.seat.prefix._evidence, prefix._evidence)
        self.assertIsNot(first._observed.worlds, other._observed.worlds)

    def test_unknown_observation_hook_and_factory_are_not_wrapped(self):
        class Custom(Frozen):
            def observe_openhex(self, game, events):
                super().observe_openhex(game, events)
                self.marker = "custom"

        self.assertTrue(support(Frozen))
        self.assertTrue(support(Retry))
        self.assertTrue(support(Adaptive))
        for policy in (Custom, lambda c: Custom(c)):
            self.assertFalse(support(policy))
            self.seat.policy = policy
            self.assertEqual(self.compare().marker, "custom")
            self.assertIsNone(self.seat.prefix._evidence)

    def test_error_restores_original_policy(self):
        with patch.object(Seat, "decide", side_effect=RuntimeError("bad state")):
            with self.assertRaisesRegex(RuntimeError, "bad state"):
                self.seat.decide(self.game, Color.RED, self.events)
        self.assertIs(self.seat.policy, Frozen)
        self.compare()

    def test_real_seat_forwards_limited_bid_and_observation(self):
        hero = self.game.state.current_color()
        state = dict(currentPlayer=hero.name.lower(), trades=[],
                     pendingAction=dict(type="placeInitialSettlement"))
        self.seat.geometry.project.return_value = self.game
        self.seat.geometry.vertices = {n: {"node": n} for n in self.game.state.board.map.land_nodes}
        actors = []

        def pick(actor, game, actions):
            actors.append(actor)
            return actions[0]

        with patch.object(Frozen, "decide", pick):
            for allow in (False, True):
                result = self.seat.decide(state, state["currentPlayer"], self.events,
                                          allow_offers=allow)
                self.assertEqual(result["type"], "placeInitialSettlement")
        self.assertIsNot(actors[0], actors[1])
        self.assertEqual(actors[0].limit, 0)
        self.assertEqual(actors[1].limit, Frozen.limit)
        self.assertEqual(self.seat.prefix.rebuilds, 1)
        for actor in actors:
            self.assertIs(actor._hand_memory, actor._observed)
            self.assertTrue(actor._observed.matches(self.game))
            self.assertEqual(actor._messages, self.events)
        self.assertIs(self.seat.policy, Frozen)
