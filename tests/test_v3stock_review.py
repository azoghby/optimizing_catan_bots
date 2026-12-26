"""Reproject the same public road finish with two hidden assignments."""
from copy import deepcopy
from unittest import TestCase

from tests.test_rconvert_review import DevCard, Resource, filtered, position, push, ref, supply
from evaluations.goal_v3stock import Candidate, witness
from evaluations.r_convert_audit import status


class StockReview(TestCase):
    def test_staged_road_then_exchange_requires_replenishment(self):
        engine, root, board, prefix = position(gap=1, card=DevCard.KNIGHT)
        hero, blue, white, _ = root.turn_order
        for seat in root.turn_order:
            supply(root, seat, (0,) * 5)
        supply(root, hero, (1, 2, 5, 1, 0))
        bank_move = dict(type='tradeWithBank', offering={'sheep': 4}, requesting={'wood': 1})
        traces = []
        for swap in (0, 1):
            state, events = deepcopy(root), list(prefix)
            # Exchange one wood for one brick and swap private card faces.
            supply(state, blue, (10 - swap, swap, 0, 0, 0))
            supply(state, white, (8 + swap, 1 - swap, 0, 0, 0))
            faces = (DevCard.KNIGHT, DevCard.MONOPOLY)
            for seat, face in ((blue, faces[swap]), (white, faces[1 - swap])):
                state.get_player(seat).dev_cards[face] = 1
                state.dev_card_deck[face] -= 1
            self.assertEqual(state.compute_vp(hero), 9)
            self.assertEqual(state.bank[Resource.WOOD], 0)
            early = ref._action_from_json(dict(bank_move, player=hero.value))
            self.assertFalse(engine.execute_action(state, early).success)
            short = deepcopy(state)
            supply(short, hero, (1, 2, 4, 1, 0))
            self.assertIsNone(status(board, filtered(short, hero.value), events, finder=witness))
            self.assertEqual(status(board, filtered(state, hero.value), events, finder=witness), 'new')
            trace = []
            for kind, wood in (('buildRoad', 1), ('tradeWithBank', 0), ('buildSettlement', 1)):
                self.assertIsNone(state.winner)
                view = filtered(state, hero.value)
                actor = ref.Seat(board, 'expert')
                actor.policy = Candidate
                move = actor.decide(view, hero.value, events)
                self.assertEqual(move['type'], kind)
                trace.append((view, move))
                state = push(engine, state, events, move)
                self.assertEqual(state.bank[Resource.WOOD], wood)
            self.assertEqual(trace[1][1], bank_move)
            self.assertEqual(state.winner, hero)
            self.assertEqual(state.longest_road_player, hero)
            self.assertEqual(state.compute_vp(hero), 12)
            traces.append(trace)
        self.assertEqual(*traces)
