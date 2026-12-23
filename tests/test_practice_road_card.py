import unittest

from catanatron.models.enums import Action, ActionType as T
from catanatron.state_functions import get_actual_victory_points, player_key

from bots.practice import Expert, Normal, road_card_award
from .test_trades import opening, set_hand, set_public_points


class PracticeRoadCard(unittest.TestCase):
    def position(self, hand):
        game = opening()
        state = game.state
        hero, rival = state.colors[:2]
        set_hand(game, hero, (1, 1, 0, 0, 0))
        game.execute(Action(hero, T.BUILD_ROAD, (0, 20)))
        self.assertEqual(state.board.road_lengths[hero], 2)
        set_public_points(game, hero, 5)
        data = state.player_state
        for card in ("ROAD_BUILDING", "KNIGHT"):
            for suffix in ("IN_HAND", "OWNED_AT_START"):
                data[f"{player_key(state, hero)}_{card}_{suffix}"] = 1
            state.development_listdeck.remove(card)
        data[f"{player_key(state, hero)}_PLAYED_KNIGHT"] = 2
        data[f"{player_key(state, rival)}_PLAYED_KNIGHT"] = 3
        data[f"{player_key(state, rival)}_HAS_ARMY"] = True
        for _ in range(5):
            state.development_listdeck.remove("KNIGHT")
        state.board.player_port_resources_cache[hero] = {None}
        set_hand(game, hero, hand)
        return game, hero

    def test_take_road_instead_of_tying_army(self):
        # OpenHex game 3218543055a24830, roll 48 after stealing one wood,
        # then roll 52 with the same opportunity via a 3:1 port.
        for hand, policy, trades in (
            ((1, 1, 0, 0, 2), Normal, 0),
            ((0, 1, 0, 1, 3), Expert, 1),
        ):
            with self.subTest(hand=hand):
                game, hero = self.position(hand)
                moves = []
                for _ in range(4 + trades):
                    action = policy(hero).decide(game, game.playable_actions)
                    moves.append(action.action_type)
                    game.execute(action)
                self.assertEqual(moves[0], T.PLAY_ROAD_BUILDING)
                self.assertEqual(moves.count(T.BUILD_ROAD), 3)
                self.assertEqual(moves.count(T.MARITIME_TRADE), trades)
                self.assertEqual(game.state.board.road_color, hero)
                self.assertEqual(get_actual_victory_points(game.state, hero), 7)

    def test_insufficient_funds_or_army_capture_does_not_override(self):
        game, hero = self.position((0, 1, 0, 0, 2))
        self.assertIsNone(road_card_award(game, game.playable_actions))
        set_hand(game, hero, (1, 1, 0, 0, 2))
        game.state.player_state[f"{player_key(game.state, hero)}_PLAYED_KNIGHT"] = 3
        self.assertIsNone(road_card_award(game, game.playable_actions))

    def test_leave_winning_lines_to_existing_finish_search(self):
        game, hero = self.position((1, 1, 0, 0, 2))
        set_public_points(game, hero, 8)
        self.assertIsNone(road_card_award(game, game.playable_actions))
