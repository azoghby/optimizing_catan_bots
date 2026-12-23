"""Score-to-ten proposal ordering with no access to a hidden deal or deck."""

from unittest import TestCase
from unittest.mock import patch

from catanatron.state_functions import player_key

from evaluations.goal_auction import Candidate as Auction
from evaluations.goal_v2plan import Candidate, corridors, finishes, plans, prospects, rank
from tests.test_trades import opening, set_hand, set_public_points


class RoutePlanTest(TestCase):
    def test_army_and_point_draws_are_disjoint(self):
        # In a pool of one Knight, one VP and one other, only drawing BOTH
        # Knight and VP can bridge a three-point deficit.
        pool = (1, 1, 0, 1, 0)
        self.assertEqual(finishes(pool, 1, 3, 1), (0., 0.))
        self.assertEqual(finishes(pool, 2, 3, 1), (0., 1 / 3))
        self.assertEqual(finishes(pool, 1, 1, 1), (1 / 3, 1 / 3))
        self.assertEqual(finishes(pool, 1, 1, None), (1 / 3, 0.))

    def test_army_requires_beating_the_holder_and_legal_play_time(self):
        game = opening()
        state = game.state
        hero, rival = state.colors[:2]
        key = player_key(state, hero)
        other = player_key(state, rival)
        state.player_state[key + "_PLAYED_KNIGHT"] = 2
        state.player_state[key + "_KNIGHT_IN_HAND"] = 1
        state.player_state[key + "_KNIGHT_OWNED_AT_START"] = False

        def army_wait():
            return [delay for cost, direct, army, delay in plans(state, hero, 2)
                    if not any(cost) and army == 1. and not direct]

        self.assertEqual(army_wait(), [1])
        state.player_state[key + "_KNIGHT_OWNED_AT_START"] = True
        self.assertEqual(army_wait(), [0])
        state.player_state[other + "_HAS_ARMY"] = True
        state.player_state[other + "_PLAYED_KNIGHT"] = 3
        self.assertEqual(army_wait(), [])

    def test_award_roads_cannot_double_as_speculative_expansion(self):
        game = opening()
        state = game.state
        hero = state.colors[0]
        for edge in ((1, 2), (0, 20), (19, 20)):
            state.board.build_road(hero, edge)
        menu = set(corridors(state.board, hero))
        # One direct settlement site. A second needs a road, which may
        # differ from the one needed for the award.
        self.assertIn((0, 1, 2), menu)
        self.assertIn((2, 1, 0), menu)
        self.assertNotIn((2, 1, 2), menu)
        # A certain award is worth more than a higher immediate bid score.
        set_public_points(game, hero, 8)
        set_hand(game, hero, (1, 0, 1, 1, 0))
        road = (0, 0, 1, 0, 0, 0, 1, 0, 0, 0)
        draw = (1, 0, 0, 0, 0, 0, 0, 0, 0, 1)
        self.assertEqual(rank(state, hero, [(.5, road), (.95, draw)]), road)
        state.board.build_road(hero, (19, 46))
        self.assertEqual(state.board.road_color, hero)
        self.assertEqual(rank(state, hero, [(.5, road), (.95, draw)]), draw)

    def test_bank_stock_and_reserving_inputs(self):
        state = opening().state
        hero = state.colors[0]
        bundle = [((0, 0, 0, 2, 3), 1., 0., 0)]
        hands = [(4, 0, 0, 2, 2), (4, 0, 0, 1, 2)]
        funded, short = prospects(state, hero, hands, bundle)
        self.assertGreater(funded, short)
        state.resource_freqdeck[4] = 0
        self.assertLess(prospects(state, hero, hands, bundle)[0], funded)

    def test_unseen_pool_ignores_deck_order_and_opponents_cards(self):
        state = opening().state
        hero, rival = state.colors[:2]
        before = list(plans(state, hero, 4))
        self.assertTrue(before)
        state.development_listdeck.reverse()
        state.player_state[player_key(state, rival) + "_KNIGHT_IN_HAND"] = 2
        self.assertEqual(list(plans(state, hero, 4)), before)

    def test_standard_game_only(self):
        game = opening()
        hero = Candidate(game.state.colors[0])
        with patch.object(Auction, "decide", return_value=game.playable_actions[0]):
            hero.decide(game, game.playable_actions)
            self.assertIs(hero.rank, rank)
            game.vps_to_win = 12
            hero.decide(game, game.playable_actions)
            self.assertIsNone(hero.rank)
