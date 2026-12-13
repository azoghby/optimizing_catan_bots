import unittest

from catanatron.models.enums import ActionType as T

from bots.city_followup import BotPlayer, city_options
from .test_trades import opening, set_hand, set_public_points


class CityFollowupTest(unittest.TestCase):
    def test_one_more_ore_changes_which_city_advances_the_next_purchase(self):
        game = opening()
        color = game.state.current_color()
        player = BotPlayer(color)
        for ore, wanted in ((4, 14), (5, 0)):
            set_hand(game, color, (0, 2, 0, 4, ore))
            cities = [a for a in game.playable_actions if a.action_type == T.BUILD_CITY]
            buildings = dict(game.state.board.buildings)
            self.assertEqual(player.decide(game, cities).value, wanted)
            self.assertEqual(game.state.board.buildings, buildings)
        set_public_points(game, color, 9)
        self.assertEqual(city_options(game, cities[0], cities), [])
