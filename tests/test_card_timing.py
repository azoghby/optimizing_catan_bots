import unittest

from catanatron.models.enums import ActionType as T
from catanatron.state_functions import player_key

from bots.card_timing import BotPlayer, before_roll
from .test_trades import opening, set_hand, set_public_points


class CardTiming(unittest.TestCase):
    def position(self, points, knights, held, before, hand):
        game = opening()
        color = game.state.current_color()
        key = player_key(game.state, color)
        set_public_points(game, color, points)
        state = game.state.player_state
        state[f"{key}_HAS_ROLLED"] = not before
        state[f"{key}_PLAYED_KNIGHT"] = knights
        for card in held:
            state[f"{key}_{card}_IN_HAND"] = 1
            state[f"{key}_{card}_OWNED_AT_START"] = True
        set_hand(game, color, hand)
        return game, BotPlayer(color)

    def test_seventh_card_changes_pre_roll_knight_timing(self):
        for sheep, expected in ((2, T.PLAY_KNIGHT_CARD), (3, T.ROLL)):
            g, p = self.position(5, 2, ("KNIGHT",), True, (1,1,sheep,1,1))
            self.assertEqual(p.decide(g, g.playable_actions).action_type, expected)

    def test_immediate_army_finish_has_priority_over_discard_exposure(self):
        g, p = self.position(8, 2, ("KNIGHT","YEAR_OF_PLENTY"), True, (1,1,3,1,1))
        action = p.decide(g, g.playable_actions)
        self.assertEqual(action.action_type, T.PLAY_KNIGHT_CARD)
        g.execute(action)
        self.assertEqual(g.winning_color(), p.color)

    def test_plenty_beats_a_nonwinning_knight_with_city_one_draw_away(self):
        g, p = self.position(9, 0, ("KNIGHT","YEAR_OF_PLENTY"), False, (0,0,0,2,1))
        action = p.decide(g, g.playable_actions)
        self.assertEqual((action.action_type, action.value), (T.PLAY_YEAR_OF_PLENTY, ("ORE","ORE")))
        g.execute(action)
        g.execute(p.decide(g, g.playable_actions))
        self.assertEqual(g.winning_color(), p.color)

    def test_road_building_waits_until_after_roll_outside_finishing_range(self):
        g, p = self.position(6, 0, ("ROAD_BUILDING",), True, (1,1,1,1,0))
        play = next(a for a in g.playable_actions if a.action_type == T.PLAY_ROAD_BUILDING)
        self.assertEqual(before_roll(g, play, g.playable_actions).action_type, T.ROLL)
        set_public_points(g, p.color, 8)
        self.assertEqual(before_roll(g, play, g.playable_actions), play)
