from collections import Counter
from tempfile import TemporaryDirectory
from pathlib import Path
import unittest

from catanatron import Color
from catanatron.models.enums import ActionType as T
from catanatron.serialization import action_to_json, state_to_json
from catanatron.state_functions import get_actual_victory_points, get_player_freqdeck
from catanatron.web.models import upsert_game_state

from practice.turn import featured_position, for_practice
from server import create_practice_app


class PlayableTurnTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.position = featured_position()

    def test_fresh_id_same_observable_decision_and_matched_futures(self):
        original = self.position
        self.assertEqual(original.state.current_color(), Color.BLUE)
        snapshot = state_to_json(original)
        a = for_practice(original, 42)
        b = for_practice(original, 42)
        self.assertEqual(a.state.current_color(), Color.RED)
        self.assertNotEqual(a.id, b.id)
        self.assertNotEqual(original.id, a.id)
        self.assertEqual(a.state.development_listdeck, b.state.development_listdeck)
        self.assertEqual(a.random.getstate(), b.random.getstate())
        self.assertEqual(Counter(a.state.development_listdeck), Counter(original.state.development_listdeck))
        self.assertEqual(get_player_freqdeck(a.state, Color.RED), get_player_freqdeck(original.state, Color.BLUE))
        self.assertEqual([(x.action_type, x.value) for x in a.playable_actions],
                         [(x.action_type, x.value) for x in original.playable_actions])
        self.assertEqual(snapshot, state_to_json(original))

    def test_discovered_army_example_recreates_the_recorded_trade(self):
        game = featured_position("army")
        self.assertEqual(len(game.state.action_records), 352)
        self.assertEqual(game.state.current_color(), Color.RED)
        self.assertEqual(list(get_player_freqdeck(game.state, Color.RED)), [0, 4, 2, 1, 1])
        self.assertTrue(any(a.action_type == T.BUY_DEVELOPMENT_CARD for a in game.playable_actions))
        action = game.state.current_player().decide(game, game.playable_actions)
        self.assertEqual(action.action_type, T.OFFER_TRADE)
        self.assertEqual(list(action.value[:10]), [0, 0, 0, 0, 1, 0, 1, 0, 0, 0])

    def test_web_can_choose_either_move_in_its_own_copy(self):
        with TemporaryDirectory() as d:
            app = create_practice_app({'SQLALCHEMY_DATABASE_URI': 'sqlite:///' + str(Path(d)/'demo.sqlite')})
            client = app.test_client()
            for kind in (T.BUILD_CITY, T.BUY_DEVELOPMENT_CARD):
                with app.app_context():
                    game = for_practice(self.position, 42)
                    upsert_game_state(game)
                    move = next(a for a in game.playable_actions if a.action_type == kind)
                url = '/api/games/' + game.id
                before = client.get(url + '/states/latest?as=RED').get_json()
                self.assertEqual(before['current_color'], 'RED')
                result = client.post(url + '/actions?as=RED', json=action_to_json(move))
                self.assertEqual(result.status_code, 200, result.data)
                self.assertEqual(result.get_json()['action_records'][-1][0][1], kind.name)
                prior = client.get(url + '/states/395?as=RED').get_json()
                self.assertEqual(prior['player_state'], before['player_state'])
