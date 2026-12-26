"""Legal staged payments, including re-projection after every OpenHex action."""
import unittest
from time import monotonic

from catanatron.models.enums import Action, ActionType as T
from catanatron.serialization import state_to_json

from evaluations.goal_rproof import finish
from evaluations.goal_v2win import secure
from evaluations.goal_v3stock import Candidate, Frozen, payments, witness
from evaluations.goal_v3stock_audit import check
from tests.test_trades import opening, set_hand, set_public_points


class StockTests(unittest.TestCase):
    def test_independent_two_city_oracle(self):
        self.assertEqual(check(), 31500)

    def test_no_first_payment_or_double_spend(self):
        hero = opening().state.current_color()
        cities = [Action(hero, T.BUILD_CITY, n) for n in (10, 11)]
        empty = (19, 19, 10, 0, 0)
        self.assertIsNone(payments(hero, (0,0,8,4,2), empty, (2,)*5, cities))
        self.assertIsNone(payments(hero, (0,0,3,3,5), empty, (2,)*5, cities))
        plan = payments(hero, (0,0,4,3,5), empty, (2,)*5, cities)
        self.assertEqual([a.action_type for a in plan],
                         [T.BUILD_CITY, T.MARITIME_TRADE, T.MARITIME_TRADE, T.BUILD_CITY])

    def test_road_opens_site_and_releases_missing_wood(self):
        game = opening()
        s = game.state
        hero, rival, *others = s.colors
        for c in s.colors:
            set_hand(game, c, (0,)*5)
        set_hand(game, rival, (18,0,0,0,0))
        set_hand(game, hero, (1,2,5,1,0))
        set_public_points(game, hero, 9)
        original = state_to_json(game)
        self.assertIsNone(finish(s, hero, game.playable_actions, 1))
        self.assertIsNone(secure(Frozen(hero), game, game.playable_actions))
        self.assertIsNone(witness(s, hero, game.playable_actions, 1, deadline=monotonic() - 1))
        self.assertEqual(witness(s, hero, game.playable_actions, 1).action_type, T.BUILD_ROAD)
        self.assertEqual(state_to_json(game), original)
        for kind in (T.BUILD_ROAD, T.MARITIME_TRADE, T.BUILD_SETTLEMENT):
            move = Candidate(hero).decide(game, game.playable_actions)
            self.assertEqual(move.action_type, kind)
            self.assertIn(move, game.playable_actions)
            game.execute(move)
        self.assertEqual(game.winning_color(), hero)

    def test_no_inventory_shortage_preserves_incumbent(self):
        game = opening()
        hero = game.state.current_color()
        set_hand(game, hero, (0,0,4,4,5))
        set_public_points(game, hero, 8)
        self.assertIsNone(witness(game.state, hero, game.playable_actions, 2))
        self.assertEqual(Candidate(hero).decide(game, game.playable_actions),
                         Frozen(hero).decide(game, game.playable_actions))

    def test_accepted_offer_secures_two_cities_in_reference_engine(self):
        from tests.test_rconvert_review import DevCard, position, push, ref, route, supply
        engine, state, board, events = position(gap=2, card=DevCard.KNIGHT)
        hero, partner, *_ = state.turn_order
        for c in state.turn_order:
            supply(state, c, (0,)*5)
        supply(state, hero, (1,0,3,4,5))
        supply(state, partner, (0,0,1,0,14))
        state = push(engine, state, events, dict(type='proposeTrade', offering={'wood':1},
                                                requesting={'sheep':1}))
        action = ref._action_from_json(dict(type='acceptTrade', player=partner.value,
                                             tradeId=state.trades[0].trade_id))
        response = engine.execute_action(state, action)
        self.assertTrue(response.success, response.error)
        state = response.state
        events.extend(ref.convert_event_field_names(ref.filter_event_for_player(ref.to_json(e), hero.value))
                      for e in response.events)
        frozen, baseline = route(board, state, events, Frozen, short=True, finder=finish)
        self.assertEqual(frozen, 'uncertain')
        self.assertEqual([m['type'] for _, m in baseline], ['cancelTrade', 'buildCity', 'endTurn'])
        for short in (True, False):
            result, path = route(board, state, events, Candidate, short=short, finder=witness)
            self.assertEqual(result, 'won')
            self.assertEqual([m['type'] for _, m in path],
                             ['confirmTrade', 'buildCity', 'tradeWithBank', 'buildCity'])
            self.assertEqual(path[2][1]['requesting'], {'ore': 1})
            self.assertTrue(all(proof for proof, _ in path))
