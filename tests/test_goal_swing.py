"""OpenHex b8c01bdde14444ae, White offer 306 and Red counter 307."""
import unittest
from unittest.mock import patch

from catanatron import Color, Game, state_functions as sf
from catanatron.models.enums import Action, ActionType as T, ActionPrompt
from catanatron.models.player import HumanPlayer

from bots.card_memory import HandMemory
from bots.player import unseen_development
from bots.practice import Expert
from evaluations.goal_finishline import Candidate as Finish
from evaluations.goal_swing import Candidate, added_risk, win_mass
from .test_trades import set_hand, set_public_points

R, W, B, O = Color.RED, Color.WHITE, Color.BLUE, Color.ORANGE
COUNTER = Action(R, T.COUNTER_TRADE, (1, 1, 1, 0, 0, 0, 0, 0, 0, 1))
ACCEPT = Action(R, T.ACCEPT_TRADE, (1, 1, 1, 0, 0, 0, 0, 0, 1, 1))
ALTERNATIVE = Action(R, T.COUNTER_TRADE, (2, 0, 0, 0, 0, 0, 0, 0, 0, 1))


class Combined(Candidate, Finish):
    pass


def turn68():
    """Recorded topology and the four weighted possibilities visible to Red."""
    game = Game([HumanPlayer(c) for c in Color], seed=1)
    s, b = game.state, game.state.board
    for c, nodes in ((O, [21, 23, 20, 49]), (R, [18, 39, 42]),
                     (B, [7, 12, 4, 32]), (W, [14, 9, 29, 34, 27])):
        for n in nodes:
            b.build_settlement(c, n, True)
            sf.build_settlement(s, c, n, True)
            if n in (21, 23, 18, 7):
                b.build_city(c, n)
                sf.build_city(s, c, n)
    for c, edges in (
        (O, [(21, 43), (22, 23), (20, 22), (43, 47), (22, 49)]),
        (R, [(16, 18), (39, 41), (41, 42), (40, 42), (18, 40), (5, 16), (17, 39), (15, 17)]),
        (B, [(7, 8), (3, 12), (3, 4), (11, 12), (11, 32), (8, 27), (4, 5), (0, 5), (0, 20), (31, 32)]),
        (W, [(13, 14), (9, 10), (10, 29), (13, 34), (28, 29), (27, 28), (26, 27), (25, 26),
             (24, 25), (24, 53)]),
    ):
        for edge in edges:
            b.build_road(c, edge)
            sf.build_road(s, c, edge, True)
        s.player_state[sf.player_key(s, c) + "_LONGEST_ROAD_LENGTH"] = b.road_lengths[c]
    b.player_port_resources_cache[W] = {None}
    s.is_initial_build_phase = False
    s.current_turn_index = s.colors.index(W)
    s.current_player_index = s.colors.index(R)
    s.current_prompt = ActionPrompt.DECIDE_TRADE
    s.current_trade = ACCEPT.value + (s.current_turn_index,)
    s.is_resolving_trade = True
    s.player_state[sf.player_key(s, R) + "_HAS_ROAD"] = True
    set_public_points(game, R, 6)
    del s.development_listdeck[7:]
    for c, held, knights in ((R, 2, 2), (O, 2, 2), (B, 1, 2), (W, 2, 1)):
        prefix = sf.player_key(s, c) + "_"
        s.player_state[prefix + "KNIGHT_IN_HAND"] = held  # Placeholders for opponents.
        s.player_state[prefix + "PLAYED_KNIGHT"] = knights
        for r in ("WHEAT", "ORE"):
            s.player_state[prefix + r + "_IN_HAND"] = 0
    for c, card in ((O, "MONOPOLY"), (B, "MONOPOLY"), (B, "YEAR_OF_PLENTY"), (W, "ROAD_BUILDING")):
        s.player_state[sf.player_key(s, c) + "_PLAYED_" + card] = 1
    s.resource_freqdeck = [19] * 5
    worlds = []
    for white, weight in (((1, 2, 2, 2, 0), 1), ((2, 1, 2, 2, 0), 2),
                          ((2, 2, 1, 2, 0), 1), ((2, 2, 2, 1, 0), 2)):
        blue = tuple(a - b for a, b in zip((3, 2, 5, 4, 0), white))
        worlds.extend([{R: (0, 0, 0, 5, 1), O: (0, 1, 3, 0, 2), W: white, B: blue}] * weight)
    for c, hand in worlds[0].items():
        set_hand(game, c, hand)
    memory = HandMemory(game, R)
    memory.worlds = worlds
    return game, memory


class Swing(unittest.TestCase):
    def setUp(self):
        self.game, self.memory = turn68()

    def test_recorded_counter_and_original(self):
        s = self.game.state
        self.assertEqual((s.board.road_color, s.board.road_length), (R, 8))
        self.assertEqual(unseen_development(s, R), (5, 5, 1, 0, 1))
        # One third of samples could retain wood + brick and draw. All
        # three cards must be VPs for the immediate win. No draw is known.
        self.assertAlmostEqual(added_risk(self.game, COUNTER, self.memory), (10 / 220) / 3)
        self.assertAlmostEqual(added_risk(self.game, ACCEPT, self.memory), (10 / 220) / 3)
        self.assertEqual(added_risk(self.game, ALTERNATIVE, self.memory), 0.)

    def test_only_replace_exposed_response(self):
        reject = next(a for a in self.game.playable_actions if a.action_type == T.REJECT_TRADE)
        for policy in (Candidate, Combined):
            bot = policy(R)
            bot._hand_memory = self.memory
            for move, expected in ((COUNTER, reject), (ACCEPT, reject), (ALTERNATIVE, ALTERNATIVE)):
                with patch.object(Expert, "decide", return_value=move):
                    self.assertEqual(bot.decide(self.game, self.game.playable_actions), expected)

    def test_unchanged_with_other_hidden_cards(self):
        before = added_risk(self.game, COUNTER, self.memory)
        s = self.game.state
        key = sf.player_key(s, W)
        s.player_state[key + "_KNIGHT_IN_HAND"] = 0
        s.player_state[key + "_VICTORY_POINT_IN_HAND"] = 2
        s.player_state[key + "_ACTUAL_VICTORY_POINTS"] += 2
        set_hand(self.game, W, self.memory.worlds[-1][W])
        set_hand(self.game, B, self.memory.worlds[-1][B])
        self.assertEqual(added_risk(self.game, COUNTER, self.memory), before)

    def test_losing_right_to_capture_or_no_deck(self):
        s = self.game.state
        s.board.road_length = 12
        self.assertEqual(added_risk(self.game, COUNTER, self.memory), 0.)
        s.board.road_length = 8
        s.development_listdeck.clear()
        self.assertEqual(added_risk(self.game, COUNTER, self.memory), 0.)

    def test_near_own_finish_allow_a_small_risk(self):
        set_public_points(self.game, R, 8)
        bot = Candidate(R)
        bot._hand_memory = self.memory
        with patch.object(Expert, "decide", return_value=COUNTER):
            self.assertEqual(bot.decide(self.game, self.game.playable_actions), COUNTER)

    def test_can_already_pay_for_capture_and_draw(self):
        for w in self.memory.worlds:
            w[W] = (2, 2, 2, 1, 1)
        set_hand(self.game, W, self.memory.worlds[0][W])
        # Request another sheep for our ore, leaving both a road and a draw affordable.
        move = Action(R, T.COUNTER_TRADE, (0, 0, 1, 0, 0, 0, 0, 0, 0, 1))
        self.assertEqual(added_risk(self.game, move, self.memory), 0.)

    def test_win_mass(self):
        self.assertEqual(win_mass((2, 1), 2, 1, 1), 0.)
        self.assertAlmostEqual(win_mass((2, 1), 1, 1, 1), 2 / 3)
