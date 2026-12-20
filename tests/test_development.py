"""Paired card-timing positions; inputs contain only information visible to this seat."""
from types import SimpleNamespace
import unittest

from catanatron import Color
from catanatron.models.enums import Action, ActionType as T, RESOURCES
from bots.development import CITY, DEVELOPMENT, SETTLEMENT, development_scores


class DevelopmentTiming(unittest.TestCase):
    def setUp(self):
        self.color, opponent = tuple(Color)[:2]
        own = SimpleNamespace(color=self.color, knights=0, has_army=False, hand_size=5)
        rival = SimpleNamespace(color=opponent, knights=0, has_army=False, hand_size=6, holdings=(0,)*5)
        self.table = SimpleNamespace(target_points=10, own_points=4, own_knights_in_hand=1,
                                     seats=[own, rival], bank=[19]*5, threat=lambda _: 4.)
        self.hand = [0, 0, 0, 2, 1]
        tile = SimpleNamespace(number=8, nodes={0: 0})
        self.board = SimpleNamespace(buildable_edges=lambda c: [(1, 2)],
                                     get_player_port_resources=lambda c: set(),
                                     robber_coordinate=0, buildings={},
                                     map=SimpleNamespace(land_tiles={0: tile}))
        self.goals = [(CITY, 2.4), (DEVELOPMENT, 1.), (SETTLEMENT, 2.)]
        self.rates = dict.fromkeys(RESOURCES, .1)

    def score(self, kind, value=None, *, before_roll=False, road=0., distance=None):
        action = Action(self.color, kind, value)
        actions = [action, Action(self.color, T.ROLL if before_roll else T.END_TURN, None)]
        return development_scores(self.color, self.hand, self.board, actions,
                                  self.table, self.rates, self.goals,
                                  lambda _: road, lambda _: distance)[action]

    def test_monopoly_before_and_after_opponents_spend(self):
        self.table.seats[1].holdings = (1, 0, 1, 0, 4)  # Ore from public rolls.
        self.assertGreater(self.score(T.PLAY_MONOPOLY, "ORE"), 7)
        self.table.seats[1].holdings = (1, 0, 1, 0, 1)  # Rival spent three ore on a city.
        self.assertLess(self.score(T.PLAY_MONOPOLY, "ORE"), 0)

    def test_monopoly_surplus_depends_on_usable_exchange_rate(self):
        self.hand = [3, 0, 0, 0, 0]
        self.table.monopoly_worlds = ((8, 0, 0, 0, 0),)
        self.assertLess(self.score(T.PLAY_MONOPOLY, "WOOD"), 0)
        self.board.get_player_port_resources = lambda _: {"WOOD"}
        self.assertGreater(self.score(T.PLAY_MONOPOLY, "WOOD"), 0)

    def test_monopoly_can_fund_winning_port_trade(self):
        self.hand = [0, 0, 0, 2, 2]
        self.table.own_points = 9
        self.table.seats[1].holdings = (2, 1, 0, 1, 0)
        self.assertLess(self.score(T.PLAY_MONOPOLY, "WOOD"), 0)
        self.board.get_player_port_resources = lambda _: {"WOOD"}
        self.assertGreater(self.score(T.PLAY_MONOPOLY, "WOOD"), 90)

    def test_monopoly_uses_two_export_piles_only_when_the_draw_unlocks_a_city(self):
        self.table.card_port_builds = True
        self.table.own_points = 9
        self.table.monopoly_worlds = ((0, 1, 0, 0, 0),)
        self.board.get_player_port_resources = lambda _: {"BRICK"}
        self.goals = [(CITY, 2.4)]
        self.hand = [4, 1, 0, 2, 1]
        self.assertGreater(self.score(T.PLAY_MONOPOLY, "BRICK"), 90)
        self.table.bank[4] = 1
        self.assertLess(self.score(T.PLAY_MONOPOLY, "BRICK"), 0)
        self.table.bank[4] = 19
        self.hand[1] = 2
        self.assertLess(self.score(T.PLAY_MONOPOLY, "BRICK"), 0)

    def test_plenty_accounts_for_remaining_import_stock(self):
        self.table.card_port_builds = True
        self.goals = [(CITY, 2.4)]
        self.board.get_player_port_resources = lambda _: {"BRICK"}
        self.hand = [4, 1, 0, 2, 0]
        self.table.bank[4] = 3
        self.assertGreater(self.score(T.PLAY_YEAR_OF_PLENTY, ("ORE", "BRICK")), 8)
        self.table.bank[4] = 2
        self.assertLess(self.score(T.PLAY_YEAR_OF_PLENTY, ("ORE", "BRICK")), 0)

    def test_plenty_fills_city_and_waits_for_dice(self):
        self.assertGreater(self.score(T.PLAY_YEAR_OF_PLENTY, ("ORE", "ORE")), 7)
        self.assertLess(self.score(T.PLAY_YEAR_OF_PLENTY, ("ORE", "WOOD")), 0)
        self.assertLess(self.score(T.PLAY_YEAR_OF_PLENTY, ("ORE", "ORE"), before_roll=True), 7)

    def test_roll_before_knight_unless_blocked(self):
        self.assertLess(self.score(T.PLAY_KNIGHT_CARD, before_roll=True), 7)
        self.board.buildings[0] = (self.color, "CITY")
        self.assertGreater(self.score(T.PLAY_KNIGHT_CARD, before_roll=True), 7)

    def test_army_uses_own_hidden_points_for_win(self):
        self.table.seats[0].knights = 2
        self.table.own_points = 8
        self.assertGreaterEqual(self.score(T.PLAY_KNIGHT_CARD, before_roll=True), 100)
        self.table.seats[1].has_army = True
        self.table.seats[1].knights = 3
        self.assertLess(self.score(T.PLAY_KNIGHT_CARD, before_roll=True), 7)

    def test_defend_largest_army_when_tied_rival_could_pass(self):
        own, rival = self.table.seats
        own.has_army, own.knights = True, 3
        rival.knights, rival.dev_count = 3, 1
        self.assertGreater(self.score(T.PLAY_KNIGHT_CARD), 7)
        rival.knight_odds = .35
        self.assertLess(self.score(T.PLAY_KNIGHT_CARD), 0)
        rival.dev_count = 0
        self.assertLess(self.score(T.PLAY_KNIGHT_CARD), 0)

    def test_monopoly_uses_uncertainty_about_a_winning_city(self):
        self.table.own_points = 9
        self.table.monopoly_worlds = ((0,0,0,0,0), (0,0,0,0,2))
        self.assertGreater(self.score(T.PLAY_MONOPOLY, "ORE"), 20)
        self.table.monopoly_worlds = ((0,0,0,0,1), (0,0,0,0,1))
        self.assertLess(self.score(T.PLAY_MONOPOLY, "ORE"), 0)

    def test_keep_a_knight_when_moving_releases_a_rivals_city(self):
        rival = self.table.seats[1]
        self.table.threat = lambda _: 8
        self.board.buildings[0] = (rival.color, "CITY")
        self.board.map.land_tiles[1] = SimpleNamespace(number=None, nodes={})
        self.assertLess(self.score(T.PLAY_KNIGHT_CARD), 0)
        self.board.robber_coordinate = 1
        self.assertGreater(self.score(T.PLAY_KNIGHT_CARD), 0)

    def test_monopoly_can_take_the_last_brick_of_a_winning_settlement(self):
        rival = self.table.seats[1]
        rival.points = 9
        rival.holdings = (1,1,1,1,0)
        rival.hand_worlds = (rival.holdings,)
        rival.forecast = SimpleNamespace(routes=[(SETTLEMENT,1)], ratios=(4,)*5)
        self.table.threat = lambda _: 9
        self.hand = [0]*5
        self.assertGreater(self.score(T.PLAY_MONOPOLY, "BRICK"), 0)
        # Four extra wood allow the rival to buy back the brick.
        rival.hand_worlds = ((5,1,1,1,0),)
        self.assertLess(self.score(T.PLAY_MONOPOLY, "BRICK"), 0)

    def test_road_building_waits_for_expansion_or_award(self):
        self.assertLess(self.score(T.PLAY_ROAD_BUILDING), 0)
        self.assertGreater(self.score(T.PLAY_ROAD_BUILDING, road=.3), 7)
        self.table.own_points = 8
        self.assertGreaterEqual(self.score(T.PLAY_ROAD_BUILDING, distance=1), 100)

    def test_hold_free_roads_until_the_settlement_or_edge_is_at_stake(self):
        self.board.buildable_edges = lambda color: [(1, 2)] if color == self.color else []
        self.hand = [0, 0, 1, 1, 0]
        self.assertLess(self.score(T.PLAY_ROAD_BUILDING, road=.3), 0)
        self.hand[0] = 1
        self.assertGreater(self.score(T.PLAY_ROAD_BUILDING, road=.3), 7)
        self.hand[0] = 0
        self.board.buildable_edges = lambda color: [(1, 2)]
        self.assertGreater(self.score(T.PLAY_ROAD_BUILDING, road=.3), 7)

    def test_city_site_and_race_pace_change_development_purchase(self):
        self.hand = [0, 0, 1, 2, 2]
        self.table.seats.extend(SimpleNamespace(color=c, knights=0, has_army=False)
                                for c in tuple(Color)[2:])
        self.board.buildings[0] = (self.color, "SETTLEMENT")
        site = [SimpleNamespace(number=4, resource="ORE")]
        self.board.map.adjacent_tiles = {0: site}
        self.assertGreater(self.score(T.BUY_DEVELOPMENT_CARD), 0)
        site.extend((SimpleNamespace(number=8, resource="WOOD"),
                     SimpleNamespace(number=9, resource="BRICK")))
        self.assertLess(self.score(T.BUY_DEVELOPMENT_CARD), 0)
        self.table.threat = lambda _: 9
        self.assertGreater(self.score(T.BUY_DEVELOPMENT_CARD), 0)

    def test_dev_purchase_preserves_close_city(self):
        self.hand = [0, 0, 1, 2, 2]
        self.board.buildings[0] = (self.color, "SETTLEMENT")
        self.board.map.adjacent_tiles = {0: [SimpleNamespace(number=n, resource="ORE")
                                            for n in (6, 8)]}
        self.assertLess(self.score(T.BUY_DEVELOPMENT_CARD), 0)
        self.board.map.adjacent_tiles[0] = []
        self.rates["ORE"] = 0.  # Saving for ore without a source can stall development.
        self.assertGreater(self.score(T.BUY_DEVELOPMENT_CARD), 0)


class DevelopmentEndgame(unittest.TestCase):
    def test_offer_before_plenty_then_build_after_trade_response(self):
        from catanatron.state_functions import player_key
        from .test_trades import opening, set_hand, decide

        for accept in (False, True):
            with self.subTest(accept=accept):
                game = opening()
                actor, *partners = game.state.colors
                key = player_key(game.state, actor)
                game.state.player_state[f"{key}_YEAR_OF_PLENTY_IN_HAND"] = 1
                game.state.player_state[f"{key}_YEAR_OF_PLENTY_OWNED_AT_START"] = True
                set_hand(game, actor, (0, 0, 0, 4, 2))
                for other in partners:
                    set_hand(game, other, (0, 2, 1, 0, 2))
                offer = decide(game)
                self.assertEqual(offer.action_type, T.OFFER_TRADE)
                game.execute(offer)
                for seat in partners:
                    response = T.ACCEPT_TRADE if accept and seat == partners[0] else T.REJECT_TRADE
                    game.execute(next(a for a in game.playable_actions if a.action_type == response))
                if accept:
                    confirm = decide(game)
                    self.assertEqual(confirm.action_type, T.CONFIRM_TRADE)
                    game.execute(confirm)
                if not accept or not offer.value[9]:
                    plenty = decide(game)
                    self.assertEqual(plenty.action_type, T.PLAY_YEAR_OF_PLENTY)
                    game.execute(plenty)
                self.assertEqual(decide(game).action_type, T.BUILD_CITY)

    def test_plenty_funds_two_point_finish(self):
        from catanatron.state_functions import player_key
        from .test_trades import opening, set_hand, set_public_points, decide

        game = opening()
        color = game.state.current_color()
        key = player_key(game.state, color)
        for edge in ((13,34), (33,34)):
            game.state.board.build_road(color, edge)
        set_public_points(game, color, 8)
        game.state.player_state[f"{key}_YEAR_OF_PLENTY_IN_HAND"] = 1
        game.state.player_state[f"{key}_YEAR_OF_PLENTY_OWNED_AT_START"] = True
        set_hand(game, color, (3,1,1,1,2))
        moves = []
        for _ in range(6):
            action = decide(game)
            moves.append(action.action_type)
            game.execute(action)
            if game.winning_color() is not None:
                break
        self.assertEqual(game.winning_color(), color)
        self.assertIn(T.PLAY_YEAR_OF_PLENTY, moves)
        road_win = moves.count(T.BUILD_ROAD) >= 2 and game.state.board.road_color == color
        build_win = T.BUILD_CITY in moves and T.BUILD_SETTLEMENT in moves
        self.assertTrue(road_win or build_win, moves)

    def test_plenty_supplies_final_city_in_engine(self):
        from catanatron.state_functions import player_key
        from .test_trades import opening, set_hand, decide

        game = opening()
        color = game.state.current_color()
        key = player_key(game.state, color)
        for field, value in (("VICTORY_POINTS", 8), ("ACTUAL_VICTORY_POINTS", 9),
                             ("VICTORY_POINT_IN_HAND", 1), ("YEAR_OF_PLENTY_IN_HAND", 1),
                             ("YEAR_OF_PLENTY_OWNED_AT_START", True)):
            game.state.player_state[f"{key}_{field}"] = value
        set_hand(game, color, (0, 0, 0, 2, 1))
        plenty = decide(game)
        self.assertEqual((plenty.action_type, plenty.value), (T.PLAY_YEAR_OF_PLENTY, ("ORE", "ORE")))
        game.execute(plenty)
        city = decide(game)
        self.assertEqual(city.action_type, T.BUILD_CITY)
        game.execute(city)
        self.assertEqual(game.winning_color(), color)


if __name__ == "__main__":
    unittest.main()
