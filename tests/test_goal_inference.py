"""OpenHex-only inference, independent of replay files and credentials."""
import unittest

from catanatron import Color, Game

from bots.practice import Expert
from evaluations.goal_inference import Candidate, WORLD_COUNT, public_worlds
from evaluations.hexbridge.position import bundle
from tests.test_trades import set_hand

try:
    from services.hidden_info import filter_event_for_player
except ImportError:
    filter_event_for_player = None


def game_with(**hands):
    game = Game([Expert(c) for c in Color], seed=42)
    for name, cards in hands.items():
        set_hand(game, Color[name.upper()], bundle(cards))
    return game


def payout(**production):
    return dict(type="resourcesProduced", production=production)


def steal(actor, target, **fields):
    return dict(type="resourceStolen", player=actor, target=target, **fields)


class Observer(unittest.TestCase):
    def test_visible_theft_as_victim_and_thief(self):
        events = [payout(red=dict(wood=1, ore=1)), steal("blue", "red", resource="ore"),
                  steal("orange", "red", resource="wood")]
        game = game_with(orange=dict(wood=1), blue=dict(ore=1))
        for seat in (Color.RED, Color.BLUE):
            bot = Candidate(seat)
            bot.observe_openhex(game, events)
            self.assertTrue(bot._hand_memory.matches(game))
            self.assertEqual(len(bot._hand_memory.worlds), 1)
            self.assertEqual(bot._hand_memory.worlds[0][Color.BLUE], [0, 0, 0, 0, 1])
        self.assertIs(Candidate.decide, Expert.decide)
        self.assertFalse(hasattr(Expert, "observe_openhex"))

    def test_hidden_theft_weights_and_placeholder_independence(self):
        # Both projections show the same public hand sizes and bank.
        events = [payout(blue=dict(wood=2, ore=1)), steal("orange", "blue")]
        a = game_with(blue=dict(wood=2), orange=dict(ore=1))
        b = game_with(blue=dict(wood=1, ore=1), orange=dict(wood=1))
        worlds = public_worlds(a.state, Color.RED, events)
        self.assertEqual(len(worlds), WORLD_COUNT)
        self.assertEqual(sum(w[Color.ORANGE][0] for w in worlds), WORLD_COUNT * 2 // 3)
        for card in ("wood", "ore"):
            # Even an erroneously unmasked third-party event must have no effect.
            changed = [events[0], dict(events[1], resource=card)]
            self.assertEqual(worlds, public_worlds(b.state, Color.RED, changed))

    def test_monopoly_reports_zero_and_nonzero_haul(self):
        events = [payout(blue=dict(wood=1, ore=1)), steal("orange", "blue")]
        game = game_with(blue=dict(wood=1, ore=1))
        mono = dict(type="monopolyPlayed", player="blue", resource="ore")
        # Empty hauls are emitted without a collected field.
        other = game_with(blue=dict(ore=1), orange=dict(wood=1))
        for state, e in [(other.state, mono), (game.state, dict(mono, collected={"orange": 1}))]:
            worlds = public_worlds(state, Color.RED, events + [e])
            self.assertEqual(len(worlds), 1)
            self.assertEqual(worlds[0][Color.BLUE][-1], 1)

    def test_acceptance_proves_inventory_but_only_confirmation_transfers(self):
        events = [payout(blue=dict(wood=1, ore=1), white=dict(wheat=1)),
                  steal("orange", "blue")]
        offer = dict(type="tradeProposed", player="white", tradeId=4,
                     offering=dict(wheat=1), requesting=dict(ore=1))
        events.extend([offer, dict(type="tradeAccepted", player="orange", tradeId=4)])
        before = game_with(blue=dict(wood=1), orange=dict(ore=1), white=dict(wheat=1))
        worlds = public_worlds(before.state, Color.RED, events)
        self.assertEqual(len(worlds), 1)
        self.assertEqual(worlds[0][Color.ORANGE], [0, 0, 0, 0, 1])
        events.append(dict(offer, type="tradeExecuted", partner="orange"))
        after = game_with(blue=dict(wood=1), orange=dict(wheat=1), white=dict(ore=1))
        self.assertEqual(public_worlds(after.state, Color.RED, events)[0][Color.WHITE][-1], 1)

    def test_incomplete_history_falls_back_even_when_sizes_match(self):
        bot = Candidate(Color.RED)
        game = game_with(blue=dict(wheat=1))
        bot.observe_openhex(game, [payout(blue=dict(ore=1))])
        self.assertIsNone(bot._hand_memory)
        events = [dict(type="resourcesDiscarded", player="blue", resources=dict(ore=1)),
                  payout(blue=dict(ore=1, wheat=1))]
        self.assertFalse(public_worlds(game.state, Color.RED, events))

    def test_discard_reveals_which_resource_remained(self):
        events = [payout(blue=dict(wood=4, ore=5)), steal("orange", "blue"),
                  dict(type="resourcesDiscarded", player="blue", resources=dict(wood=4))]
        game = game_with(blue=dict(ore=4), orange=dict(ore=1))
        worlds = public_worlds(game.state, Color.RED, events)
        self.assertEqual(len(worlds), 1)
        self.assertEqual(worlds[0][Color.ORANGE], [0, 0, 0, 0, 1])

    @unittest.skipUnless(filter_event_for_player, "requires OpenHex reference server")
    def test_official_filter_visibility(self):
        events = [
            payout(blue=dict(wheat=1, ore=2, sheep=1, wood=6, brick=1)),
            dict(type="devCardBought", player="blue", card="knight"),
            dict(type="resourcesDiscarded", player="blue", resources=dict(wood=4)),
            steal("orange", "blue", resource="ore"),
            dict(type="monopolyPlayed", player="white", resource="ore", collected={"orange": 1}),
        ]
        visible = [filter_event_for_player(e, "red") for e in events]
        self.assertNotIn("card", visible[1])
        self.assertNotIn("resource", visible[3])
        for color in ("blue", "orange"):
            self.assertEqual(filter_event_for_player(events[3], color)["resource"], "ore")
        self.assertEqual([visible[i] for i in (0, 2, 4)], [events[i] for i in (0, 2, 4)])
        game = game_with(blue=dict(wood=2, brick=1), white=dict(ore=1))
        worlds = public_worlds(game.state, Color.RED, visible)
        self.assertEqual(len(worlds), 1)
        self.assertEqual(worlds[0][Color.BLUE], [2, 1, 0, 0, 0])
