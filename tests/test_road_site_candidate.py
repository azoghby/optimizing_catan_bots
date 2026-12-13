import unittest

from catanatron.models.enums import ActionType as T
from catanatron.serialization import state_to_json
from catanatron.state_functions import player_key
from practice.turn import featured_position, for_practice
from bots.road_site_candidate import BotPlayer, follow_up, reconsider, road_context


class RoadSiteTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.position = featured_position("road")
        cls.road = cls.position.state.current_player().decide(cls.position, cls.position.playable_actions)

    def test_practice_turn_and_follow_up(self):
        game = self.position
        self.assertEqual(len(game.state.action_records), 187)
        self.assertEqual(self.road.value, (45, 47))
        self.assertEqual(road_context(game, self.road), "award")
        before = state_to_json(game)
        site = BotPlayer(self.road.color).decide(game, game.playable_actions)
        self.assertEqual((site.action_type, site.value), (T.BUILD_SETTLEMENT, 47))
        self.assertAlmostEqual(follow_up(game, site, self.road), .791667, places=5)
        self.assertAlmostEqual(follow_up(game, self.road, site), .3862, places=4)
        self.assertEqual(before, state_to_json(game))
        practice = for_practice(game, 42)
        for move in (site, self.road):
            trial = practice.copy()
            trial.execute(move._replace(color=practice.state.current_color()))

    def test_one_more_brick_keeps_both_builds_affordable(self):
        game = self.position.copy()
        key = player_key(game.state, self.road.color)
        game.state.player_state[f"{key}_BRICK_IN_HAND"] += 1
        game.state.resource_freqdeck[1] -= 1
        self.assertEqual(reconsider(game, self.road), self.road)

    def test_unseen_deck_order_does_not_affect_the_choice(self):
        game = self.position.copy()
        game.state.development_listdeck.reverse()
        self.assertEqual(reconsider(game, self.road), reconsider(self.position, self.road))

    def test_finish_protected(self):
        game = self.position.copy()
        key = player_key(game.state, self.road.color)
        game.state.player_state[f"{key}_ACTUAL_VICTORY_POINTS"] = 8
        self.assertEqual(reconsider(game, self.road), self.road)


class NegotiationPracticeTest(unittest.TestCase):
    def test_deal_starts_at_confirmation_and_only_transfer_funds_city(self):
        game = featured_position("deal")
        self.assertEqual(len(game.state.action_records), 494)
        self.assertEqual(game.state.current_player().decide(game, game.playable_actions).action_type,
                         T.CANCEL_TRADE)
        practice = for_practice(game, 42)
        self.assertEqual({a.action_type for a in practice.playable_actions},
                         {T.CONFIRM_TRADE, T.CANCEL_TRADE})
        for action in practice.playable_actions:
            trial = practice.copy()
            trial.execute(action)
            self.assertEqual(any(a.action_type == T.BUILD_CITY for a in trial.playable_actions),
                             action.action_type == T.CONFIRM_TRADE)

    def test_learned_expansion_rule_is_specific_to_its_context(self):
        from bots.replay_learning import decision_pair, learned_seat
        game = featured_position("road")
        seat = game.state.current_player()
        legal = game.playable_actions
        road = seat.decide(game, legal)
        key, site = decision_pair(game, road, legal)
        self.assertEqual(key, "BUILD_ROAD/settle-first/award")
        for rules, expected in (([key], site), (["BUILD_ROAD/settle-first/extension"], road), ([], road)):
            player = learned_seat(type(seat), rules)(seat.color)
            self.assertEqual(player.decide(game, legal), expected)
