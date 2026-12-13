"""Counterfactuals from a rival's public perspective, with no private hands supplied."""
import unittest
from unittest.mock import patch

from catanatron.models.enums import Action, ActionRecord, ActionType as T
from bots.card_memory import HandMemory, project_world
from bots.intelligence import BuildForecast
from .test_trades import decide, opening, set_hand
from bots.trade_policy import PublicSeat, TradeTable


class PublicOpponentPlans(unittest.TestCase):
    def test_same_offer_can_finish_a_city_or_destroy_one(self):
        forecast = BuildForecast((((0, 0, 0, 2, 3), 1),), (.14,) * 5, (4,) * 5,
                                 (1, 0, 0, 2, 2))
        seat = PublicSeat("rival", 7, 5, forecast=forecast)
        table = TradeTable((seat,), "rival")
        wood, ore = (1, 0, 0, 0, 0), (0, 0, 0, 0, 1)
        self.assertGreater(table.trade_risk("rival", ore, wood), .5)
        self.assertEqual(table.trade_risk("rival", wood, ore), 0.)

    def test_trade_evaluates_terms_from_each_partners_perspective(self):
        game = opening()
        actor, responder, *_ = game.state.colors
        brick = (0, 1, 0, 0, 0)
        wheat = (0, 0, 0, 1, 0)
        set_hand(game, actor, (0, 3, 0, 0, 2))
        set_hand(game, responder, (0, 0, 0, 2, 0))
        game.execute(Action(actor, T.OFFER_TRADE, brick + wheat))
        with patch.object(TradeTable, "trade_risk", return_value=0.) as risk:
            decide(game)
            self.assertIn(unittest.mock.call(actor, wheat, brick), risk.call_args_list)
        for kind in (T.ACCEPT_TRADE, T.REJECT_TRADE, T.REJECT_TRADE):
            game.execute(next(a for a in game.playable_actions if a.action_type == kind))
        with patch.object(TradeTable, "trade_risk", return_value=0.) as risk:
            decide(game)
            self.assertIn(unittest.mock.call(responder, brick, wheat), risk.call_args_list)

    def test_matching_port_changes_rival_build_delay(self):
        city = (0, 0, 0, 2, 3)
        hand = (2, 0, 0, 1, 3)
        rates = (.1,) * 5
        slow = BuildForecast(((city, 1),), rates, (4,)*5, hand)
        fast = BuildForecast(((city, 1),), rates, (2,4,4,4,4), hand)
        self.assertGreater(slow.delay(hand, city), 0.)
        self.assertEqual(fast.delay(hand, city), 0.)

    def test_public_history_survives_idle_rounds_and_reload(self):
        game = opening()
        observer = game.state.colors[-1]
        original = HandMemory(game, observer)
        original.read(game)
        giver, thief, *_ = game.state.colors
        def append(actor, kind, value, result=None):
            game.state.action_records.append(ActionRecord(Action(actor, kind, value), result))
        append(giver, T.PLAY_YEAR_OF_PLENTY, ("WHEAT", "ORE"))
        append(thief, T.MOVE_ROBBER, (game.state.board.robber_coordinate, giver), "ORE")
        for turn in range(12):
            append(game.state.colors[turn % 4], T.END_TURN, None)
        original.read(game)
        copy = HandMemory(game, observer)
        # Change the secret outcome of the theft. This observer sees the
        # victim, robber destination and hand sizes in either world.
        record = game.state.action_records[-13]
        game.state.action_records[-13] = ActionRecord(record.action, "WHEAT")
        copy.read(game)
        self.assertEqual(original.worlds, copy.worlds)
        self.assertTrue(any(w[giver][4] > 0 for w in original.worlds))

    def test_worlds_obey_public_sizes_and_resource_supply(self):
        world = {"actor": [8, 0, 0, 0, 0], "left": [9, 0, 0, 0, 0],
                 "right": [7, 0, 0, 0, 0], "far": [0, 0, 0, 0, 0]}
        sizes = {"actor": 8, "left": 9, "right": 8, "far": 1}
        repaired, total = project_world(world, "actor", world["actor"], sizes, world)
        self.assertEqual(sum(total), 18)
        self.assertLessEqual(total[0], 11)
        for c, hand in repaired.items():
            self.assertEqual(sum(hand), sizes[c])
            self.assertGreaterEqual(min(hand), 0)

    def test_hidden_discards_are_treated_as_uncertain(self):
        game = opening()
        observer, rival, *_ = game.state.colors
        memory = HandMemory(game, observer)
        memory.worlds[0][rival] = [0, 0, 0, 2, 2]
        memory.update(Action(rival, T.DISCARD_RESOURCE, "WHEAT"))
        states = {tuple(w[rival]) for w in memory.worlds}
        self.assertEqual(states, {(0, 0, 0, 1, 2), (0, 0, 0, 2, 1)})

    def test_known_personal_steal_and_third_party_uncertainty(self):
        game = opening()
        thief, victim, spectator, _ = game.state.colors
        action = Action(thief, T.MOVE_ROBBER, (game.state.board.robber_coordinate, victim))
        for observer in (thief, spectator):
            memory = HandMemory(game, observer)
            memory.worlds[0][victim] = [0, 0, 0, 1, 1]
            memory.update(action, personal_steal="WHEAT" if observer == thief else None)
            wheat = {w[thief][3] for w in memory.worlds}
            self.assertEqual(wheat, {1} if observer == thief else {0, 1})

    def test_appended_history_matches_reload_and_checkpoint_resets_on_fork(self):
        game = opening()
        color = game.state.colors[0]
        memory = HandMemory(game, color)
        memory.read(game)
        self.assertTrue(memory.matches(game))
        fork = game.copy()
        self.assertFalse(memory.matches(fork))
        for _ in range(12):
            game.play_tick()
        memory.read(game)
        replayed = HandMemory(game, color)
        replayed.read(game)
        self.assertEqual(memory.worlds, replayed.worlds)
