"""Incremental evidence must reproduce a fresh Core or Sites observation."""
from random import getstate
from unittest import TestCase

from catanatron import Color
from catanatron.models.enums import Action, ActionRecord, ActionType as T

from evaluations.goal_v2core import Candidate as Core
from evaluations.goal_v2sites import Candidate as Sites
from evaluations.v2memory import CachedCore, CachedSites, benchmark
from tests.test_goal_inference import game_with, payout, steal
from tests.test_opening_races import replay_setup
from tests.test_trades import opening, set_hand
from tests.test_v2integration import observed


def evidence(memory):
    attrs = vars(memory).copy()
    attrs["rng"] = memory.rng.getstate()
    attrs["knights"] = vars(memory.knights)
    attrs["preferences"] = {c: vars(p) for c, p in memory.preferences.items()}
    return attrs


class MemoryTests(TestCase):
    def setUp(self):
        self.factory = CachedCore()
        self.game = opening()
        self.hero, self.rival = self.game.state.colors[:2]

    def compare(self, game, observer):
        fresh = observed(game, self.factory.reference, observer)
        cached = observed(game, self.factory, observer)
        self.assertIs(cached._hand_memory, cached._observed)
        self.assertIsNotNone(cached._hand_memory)
        self.assertTrue(cached._hand_memory.matches(game))
        self.assertEqual(fresh._messages, cached._messages)
        self.assertEqual(evidence(fresh._hand_memory), evidence(cached._hand_memory))
        return cached

    def test_new_game_ids_and_incremental_unknown_cards(self):
        game = self.game
        self.compare(game, self.hero)
        n = len(game.state.action_records)
        tile = game.state.board.robber_coordinate
        for kind, value in [(T.MOVE_ROBBER, (tile, self.hero)), (T.DISCARD_RESOURCE, None),
                            (T.BUY_DEVELOPMENT_CARD, None), (T.END_TURN, None)]:
            game = game.copy()
            game.id = str(len(game.state.action_records))
            game.state.action_records.append(ActionRecord(Action(self.rival, kind, value), None))
            self.compare(game, self.hero)
        self.assertEqual(self.factory.cache.rebuilds, 1)
        self.assertEqual(self.factory.cache.replayed, n + 4)
        self.assertEqual(self.factory.cache.reused, 4 * n + 6)

    def test_same_length_robber_rewrite_truncation_and_observer_change(self):
        game = self.game
        records = game.state.action_records
        tile = game.state.board.robber_coordinate
        records.append(ActionRecord(Action(self.hero, T.MOVE_ROBBER, (tile, None)), None))
        self.compare(game, self.hero)
        records[-1] = ActionRecord(Action(self.hero, T.MOVE_ROBBER, (tile, self.rival)), "ORE")
        self.compare(game, self.hero)
        records.pop()
        self.compare(game, self.hero)
        self.assertEqual(self.factory.cache.rebuilds, 3)
        self.compare(game, self.rival)
        self.compare(opening(), self.rival)
        self.assertEqual(self.factory.cache.rebuilds, 2)

    def test_switching_seats_detaches_the_cache_before_observation(self):
        self.factory = CachedSites()
        first = self.compare(self.game, self.hero)
        other = self.factory(self.rival)
        self.assertIsNot(first._cache, other._cache)
        self.assertIsNone(other._cache._evidence)
        other.observe_openhex(self.game, [])
        self.assertIsNone(other._observed)
        self.compare(self.game, self.rival)
        again = self.compare(self.game, self.hero)
        self.assertIsNot(again._cache, first._cache)
        self.assertIsNot(again._cache, other._cache)
        self.assertEqual(again._cache.reused, 0)

    def test_rewritten_earlier_record_with_unchanged_tail_and_new_suffix(self):
        self.factory = CachedSites()
        records = self.game.state.action_records
        tile = self.game.state.board.robber_coordinate
        theft = Action(self.hero, T.MOVE_ROBBER, (tile, self.rival))
        records.append(ActionRecord(theft, "ORE"))
        records.append(ActionRecord(Action(self.hero, T.END_TURN, None), None))
        self.compare(self.game, self.hero)
        records[-2] = ActionRecord(theft, "WHEAT")
        records.append(ActionRecord(Action(self.rival, T.ROLL, (3, 1)), (3, 1)))
        self.compare(self.game, self.hero)
        self.assertEqual(self.factory.cache.rebuilds, 2)
        self.assertEqual(self.factory.cache.reused, 0)

    def test_hidden_theft_is_recomputed_on_an_identical_projected_prefix(self):
        game = game_with(blue=dict(wood=2), orange=dict(ore=1))
        events = [payout(blue=dict(wood=2, ore=1)), steal("orange", "blue")]
        factory = CachedSites()
        hero = Color.RED
        bot = factory(hero)
        bot.observe_openhex(game, events)
        original = bot._observed.worlds
        self.assertGreater(len(original), 1)
        # Swap rival placeholders, leaving visible bank and hand sizes intact.
        set_hand(game, Color.BLUE, (1, 0, 0, 0, 1))
        set_hand(game, Color.ORANGE, (1, 0, 0, 0, 0))
        other = factory(hero)
        other.observe_openhex(game, [events[0], dict(events[1], resource="ore")])
        self.assertEqual(original, other._observed.worlds)
        # A changed public offer can disambiguate the theft even if the bridge
        # didn't add a new action record. Never reuse the previous posterior.
        corrected = events + [dict(type="tradeProposed", player="orange", tradeId=1,
                                   offering={"ore": 1}, requesting={"wood": 1})]
        fresh, cached = Sites(hero), factory(hero)
        for player in (fresh, cached):
            player.observe_openhex(game, corrected)
        self.assertEqual(evidence(fresh._observed), evidence(cached._observed))
        self.assertEqual(len(cached._observed.worlds), 1)
        self.assertEqual(factory.cache.rebuilds, 1)

    def test_return_placement_preserves_distinct_policies(self):
        game = replay_setup(1, [15, (15, 17), 16, (16, 21), 22, (22, 23),
                                8, (7, 8), 13, (12, 13)])
        hero = game.state.current_color()
        for self.factory, expected in ((CachedCore(), 0), (CachedSites(), 3)):
            for _ in range(2):
                bot = self.compare(game, hero)
                self.assertEqual(bot.decide(game, game.playable_actions).value, expected)

    def test_views_cannot_poison_the_cache_or_consume_game_randomness(self):
        before = getstate()
        actor = self.compare(self.game, self.hero)
        view = actor._hand_memory
        view.rng.random()
        view.worlds[0][self.hero][0] += 10
        view.preferences[self.hero].demand[0] = 100
        view.knights.odds[self.rival] = .01
        view.trade_responses[self.hero][0] = 42
        again = self.compare(self.game, self.hero)
        self.assertIsNot(actor, again)
        self.assertEqual(self.factory.cache.rebuilds, 1)
        self.assertEqual(before, getstate())

    def test_missing_events_cannot_reuse_old_public_hands(self):
        self.compare(self.game, self.hero)
        bot = self.factory(self.hero)
        bot.observe_openhex(self.game, [])
        self.assertIsNone(bot._hand_memory)
        self.assertIsNone(bot._observed)
        self.assertIsNone(self.factory.cache._evidence)
        self.assertEqual(self.factory.cache._prefix, ())
        self.compare(self.game, self.hero)
        self.assertEqual(self.factory.cache.rebuilds, 2)

    def test_fallback_uses_the_uncached_policy_with_missing_history(self):
        hero = self.game.state.current_color()
        for policy in (CachedCore(), CachedSites()):
            observed(self.game, policy, hero)
            fresh, cached = policy.reference(hero), policy(hero)
            for actor in (fresh, cached):
                actor.budget = 0
                actor.observe_openhex(self.game, [])
            self.assertEqual(fresh.decide(self.game, self.game.playable_actions),
                             cached.decide(self.game, self.game.playable_actions))
            self.assertIsNone(policy.cache._evidence)

    def test_decision_and_search_stats_match(self):
        hero = self.game.state.current_color()
        for _ in range(2):
            fresh = observed(self.game, Core, hero)
            cached = self.compare(self.game, hero)
            self.assertEqual(fresh.decide(self.game, self.game.playable_actions),
                             cached.decide(self.game, self.game.playable_actions))
            self.assertEqual(fresh.last_search, cached.last_search)

    def test_benchmark_rejects_out_of_range_seeds(self):
        for seed, name in ((2710512, "core"), (2710000, "sites"), (2810512, "sites"),
                           (91004512, "core")):
            with self.assertRaises(ValueError):
                benchmark(seed, name)
