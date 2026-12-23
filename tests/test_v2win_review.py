"""Independent execution checks for Auction's deterministic win certificates."""
from unittest import TestCase

from catanatron import state_functions as sf
from catanatron.models.actions import generate_playable_actions
from catanatron.models.enums import Action, ActionType as T

from evaluations.goal_v2win import Candidate, secure
from tests.test_trades import set_hand, set_public_points
from tests.test_v2win import SHEEP_WOOD, answer, road_position


def knight_state(game, hero, played=2, owned=True, used=False):
    state = game.state
    prefix = sf.player_key(state, hero) + "_"
    state.player_state[prefix + "PLAYED_KNIGHT"] = played
    state.player_state[prefix + "KNIGHT_IN_HAND"] = 1
    state.player_state[prefix + "KNIGHT_OWNED_AT_START"] = owned
    state.player_state[prefix + "HAS_PLAYED_DEVELOPMENT_CARD_IN_TURN"] = used
    game.playable_actions = generate_playable_actions(state)


def vacant_army(game, hero):
    # A departed holder leaves two active rivals tied at three. The projected
    # board still has all four colors and their public counts, with no holder.
    knight_state(game, hero)
    for color in game.state.colors[1:]:
        key = sf.player_key(game.state, color)
        game.state.player_state[key + "_PLAYED_KNIGHT"] = 3


class FinishReview(TestCase):
    def play_line(self, game, hero, *kinds):
        for expected in kinds:
            move = secure(Candidate(hero), game, game.playable_actions)
            self.assertIsNotNone(move)
            self.assertEqual(move.action_type, expected)
            self.assertIn(move, game.playable_actions)
            game.execute(move)
            self.assertGreaterEqual(min(sf.get_player_freqdeck(game.state, hero)), 0)
        self.assertEqual(game.winning_color(), hero)

    def test_other_development_play_excludes_knight_even_after_trade(self):
        game, hero, rival = road_position(points=6)
        knight_state(game, hero, used=True)
        game.execute(Action(hero, T.OFFER_TRADE, SHEEP_WOOD))
        answer(game, rival)
        self.assertIsNone(secure(Candidate(hero), game, game.playable_actions))

    def test_tied_incumbent_keeps_army(self):
        game, hero, rival = road_position(points=8)
        key = sf.player_key(game.state, rival)
        game.state.player_state[key + "_HAS_ARMY"] = True
        game.state.player_state[key + "_PLAYED_KNIGHT"] = 3
        knight_state(game, hero, played=2)
        self.assertIsNone(secure(Candidate(hero), game, game.playable_actions))
        knight_state(game, hero, played=3)
        self.play_line(game, hero, T.PLAY_KNIGHT_CARD)

    def test_no_holder_does_not_mean_three_knights_always_win(self):
        for rolled in (False, True):
            with self.subTest(rolled=rolled):
                game, hero, _ = road_position(points=8)
                key = sf.player_key(game.state, hero)
                game.state.player_state[key + "_HAS_ROLLED"] = rolled
                vacant_army(game, hero)
                self.assertIn(T.PLAY_KNIGHT_CARD, {m.action_type for m in game.playable_actions})
                self.assertIsNone(secure(Candidate(hero), game, game.playable_actions))

    def test_trade_must_not_count_army_when_it_would_only_tie(self):
        game, hero, rival = road_position(points=6)
        vacant_army(game, hero)
        game.execute(Action(hero, T.OFFER_TRADE, SHEEP_WOOD))
        answer(game, rival)
        self.assertIsNone(secure(Candidate(hero), game, game.playable_actions))

    def test_reference_departure_leaves_vacant_army_on_tie(self):
        try:
            import openhex as oh
        except ModuleNotFoundError as exc:
            if exc.name == "openhex":
                self.skipTest("Optional local OpenHex reference engine is missing")
            raise
        engine = oh.OpenHexEngine()
        state = oh.GameState.new_game(oh.GameConfig(), oh.generate_standard_board(1),
                                      list(oh.PlayerColor))
        state.is_setup_phase = False
        state.pending_action = oh.PendingAction(type="rollDice")
        hero, _, _, holder = state.turn_order
        state.current_player = hero
        state.largest_army_player = holder
        for color, n in zip(state.turn_order, (2, 3, 3, 3)):
            player = state.get_player(color)
            player.knights_played = n
            player.played_dev_cards[oh.DevCard.KNIGHT] = n
            state.dev_card_deck[oh.DevCard.KNIGHT] -= n
        state.get_player(hero).dev_cards[oh.DevCard.KNIGHT] = 1
        state.dev_card_deck[oh.DevCard.KNIGHT] -= 1
        left = engine.execute_action(state, oh.Action(type="leaveGame", player=holder))
        self.assertTrue(left.success, left.error)
        self.assertIsNone(left.state.largest_army_player)
        location = next(t.location for t in state.board.tiles if t.location != state.board.robber)
        result = engine.execute_action(left.state, oh.Action(type="playKnight", player=hero,
                                                             location=location))
        self.assertTrue(result.success, result.error)
        self.assertEqual(result.state.get_player(hero).knights_played, 3)
        self.assertIsNone(result.state.largest_army_player)

    def test_two_bank_lots_cannot_reuse_city_wheat(self):
        game, hero, _ = road_position(points=7)
        game.state.board.player_port_resources_cache[hero] = {"WHEAT"}
        set_hand(game, hero, (0, 0, 0, 5, 3))
        self.assertIsNone(secure(Candidate(hero), game, game.playable_actions))
        set_hand(game, hero, (0, 0, 0, 6, 3))
        self.play_line(game, hero, T.MARITIME_TRADE, T.MARITIME_TRADE, T.BUILD_ROAD, T.BUILD_CITY)
        self.assertEqual(sum(sf.get_player_freqdeck(game.state, hero)), 0)

    def test_settle_then_upgrade_the_new_site_if_all_homes_are_cities(self):
        game, hero, _ = road_position(points=5)
        set_hand(game, hero, (0, 0, 0, 4, 6))
        for _ in range(2):
            game.execute(next(a for a in game.playable_actions if a.action_type == T.BUILD_CITY))
        set_public_points(game, hero, 8)
        set_hand(game, hero, (1, 1, 1, 3, 3))
        self.play_line(game, hero, T.BUILD_SETTLEMENT, T.BUILD_CITY)
        self.assertEqual(sum(sf.get_player_freqdeck(game.state, hero)), 0)

    def test_adjacent_sites_cannot_supply_two_points(self):
        game, hero, rival = road_position(extra=0, points=8)
        # Exclude the alternative of buying the road award with those cards.
        game.state.board.road_color = rival
        game.state.board.road_length = game.state.board.road_lengths[rival] = 7
        set_hand(game, hero, (4, 4, 2, 2, 0))
        for edge in ((13, 34), (33, 34)):
            game.execute(Action(hero, T.BUILD_ROAD, edge))
        self.assertEqual(set(game.state.board.buildable_node_ids(hero)), {33, 34})
        self.assertIsNone(secure(Candidate(hero), game, game.playable_actions))

    def test_road_tie_is_not_a_capture(self):
        game, hero, rival = road_position(points=8)
        board = game.state.board
        board.road_length = board.road_lengths[rival] = 5
        board.road_color = rival
        game.state.player_state[sf.player_key(game.state, rival) + "_HAS_ROAD"] = True
        set_hand(game, hero, (1, 1, 0, 0, 0))
        self.assertIsNone(secure(Candidate(hero), game, game.playable_actions))
        set_hand(game, hero, (2, 2, 0, 0, 0))
        self.play_line(game, hero, T.BUILD_ROAD, T.BUILD_ROAD)
