"""Late hand and award situations from OpenHex c1b2d9ccbd9c4f0a."""

import unittest

from catanatron.models.enums import Action, ActionRecord, ActionType as T
from catanatron.state_functions import get_actual_victory_points, player_key

from evaluations.goal_close import Candidate, continue_city
from .test_trades import opening, set_hand, set_public_points


class CloseGame(unittest.TestCase):
    def setUp(self):
        self.game = opening()
        s = self.game.state
        self.hero, holder = s.colors[:2]
        set_public_points(self.game, self.hero, 7)
        s.board.player_port_resources_cache[self.hero] = {None}
        self.key = player_key(s, self.hero)
        other = player_key(s, holder)
        s.player_state[self.key + "_PLAYED_KNIGHT"] = 2
        s.player_state[other + "_HAS_ARMY"] = True
        s.player_state[other + "_PLAYED_KNIGHT"] = 5
        for _ in range(7):
            s.development_listdeck.remove("KNIGHT")

    def move(self):
        game = self.game
        action = Candidate(self.hero).decide(game, game.playable_actions)
        self.assertIn(action, game.playable_actions)
        return action

    def test_turn_64_finish_port_payment_with_reloaded_seat(self):
        set_hand(self.game, self.hero, (6, 0, 5, 0, 2))
        self.game.execute(Action(self.hero, T.MARITIME_TRADE, ("SHEEP",) * 3 + (None, "WHEAT")))
        for want in ("WHEAT", "ORE"):
            move = self.move()
            self.assertEqual(move, Action(self.hero, T.MARITIME_TRADE, ("WOOD",) * 3 + (None, want)))
            self.game.execute(move)
        upgrade = self.move()
        self.assertEqual(upgrade.action_type, T.BUILD_CITY)
        self.game.execute(upgrade)
        self.assertEqual(get_actual_victory_points(self.game.state, self.hero), 8)

    def test_preserve_draw_when_both_purchases_fit_or_army_in_reach(self):
        set_hand(self.game, self.hero, (6, 0, 5, 1, 4))
        self.game.execute(Action(self.hero, T.MARITIME_TRADE, ("SHEEP",) * 3 + (None, "WHEAT")))
        set_hand(self.game, self.hero, (6, 0, 2, 3, 4))
        self.assertIsNone(continue_city(self.game, self.game.playable_actions, self.hero))
        self.game.state.player_state[self.key + "_PLAYED_KNIGHT"] = 4
        set_hand(self.game, self.hero, (6, 0, 2, 1, 2))
        self.assertIsNone(continue_city(self.game, self.game.playable_actions, self.hero))

    def cards(self):
        s = self.game.state
        s.player_state[self.key + "_HAS_ROLLED"] = False
        s.action_records.pop()
        for card in ("KNIGHT", "MONOPOLY"):
            for suffix in ("IN_HAND", "OWNED_AT_START"):
                s.player_state[f"{self.key}_{card}_{suffix}"] = 1
            s.development_listdeck.remove(card)
        s.board.robber_coordinate = next(
            pt for pt, tile in s.board.map.land_tiles.items()
            if tile.number == 9 and 0 in tile.nodes.values()
        )
        for color, hand in zip(s.colors, ((2, 0, 2, 2, 0), (1, 0, 0, 1, 4),
                                          (0, 0, 1, 1, 1), (0, 0, 4, 0, 0)), strict=True):
            set_hand(self.game, color, hand)

    def test_turn_68_roll_then_monopolize_ore_and_upgrade(self):
        self.cards()
        roll = self.move()
        self.assertEqual(roll.action_type, T.ROLL)
        self.game.execute(roll, action_record=ActionRecord(roll, (5, 3)))
        draw = self.move()
        self.assertEqual(draw, Action(self.hero, T.PLAY_MONOPOLY, "ORE"))
        self.game.execute(draw)
        self.assertEqual(self.move().action_type, T.BUILD_CITY)

    def test_knight_for_winning_army_still_plays(self):
        self.cards()
        set_public_points(self.game, self.hero, 8)
        self.game.state.player_state[self.key + "_PLAYED_KNIGHT"] = 5
        self.assertEqual(self.move().action_type, T.PLAY_KNIGHT_CARD)
