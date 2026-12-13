import unittest
from types import SimpleNamespace

from catanatron.models.enums import Action, ActionType as T, RESOURCES
from catanatron.state_functions import player_key
from bots.discard import choose_discard
from bots.turn_search import payments
from bots.land_strategy import CITY, DEVELOPMENT
from .test_trades import opening, set_hand, set_public_points, decide


class Tactics(unittest.TestCase):
    def test_whole_discard_keeps_city_with_port(self):
        hand = [2,3,2,2,2]
        for owed in (5,4,3,2,1):
            plan = SimpleNamespace(hand=hand, ports={"WOOD"}, production=dict.fromkeys(RESOURCES,.1),
                                   goals=[(CITY,2.4),(DEVELOPMENT,1)])
            actions = [Action(None,T.DISCARD_RESOURCE,r) for r,h in zip(RESOURCES,hand) if h]
            a = choose_discard(plan,actions,owed)
            hand[RESOURCES.index(a.value)] -= 1
        self.assertEqual(hand, [2,0,0,2,2])

    def test_endgame_keeps_an_alternative_port_payment(self):
        plan = list(payments(CITY, (2,5,0,1,3), (10,)*5, (2,4,4,4,4), (.1,)*5, True))
        self.assertEqual(plan[0][2][0], "WOOD")
        # Preserving wood through the more expensive brick exchange keeps
        # both road resources after the city. A 2:1 exchange loses the wood.
        self.assertIn((2,1,0,0,0), [after for after, _, _ in plan])

    def test_free_road_sequence_enables_last_house(self):
        game = opening()
        color = game.state.current_color()
        key = player_key(game.state,color)
        set_public_points(game,color,9)
        for suffix in ("IN_HAND","OWNED_AT_START"):
            game.state.player_state[f"{key}_ROAD_BUILDING_{suffix}"] = 1
        set_hand(game,color,(1,1,1,1,0))
        actions = []
        for _ in range(5):
            action = decide(game)
            actions.append(action.action_type)
            game.execute(action)
            if game.winning_color():
                break
        self.assertEqual(game.winning_color(),color)
        self.assertIn(T.PLAY_ROAD_BUILDING,actions)
