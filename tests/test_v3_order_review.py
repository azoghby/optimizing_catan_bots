"""Synthetic scheduling and visibility checks. No board, game or network needed."""
from itertools import permutations, product
from unittest import TestCase

from unittest import SkipTest

try:
    from evaluations import v3_order as order
    from evaluations.goal_inference import INDEX, _replay
    from evaluations.v3_restore import _actor
    from tests import test_v3_stale as stale
except ModuleNotFoundError as error:
    if error.name != 'openhex':
        raise
    raise SkipTest('Optional OpenHex reference engine required') from error

SEATS = ('red', 'blue', 'white', 'orange')


class ResponseVisibility(TestCase):
    def test_same_offer_with_new_acceptance_restarts_live_preflight(self):
        old = stale.view(8)
        fresh = stale.view(8)
        fresh['state']['trades'][0]['accepting'].append('white')
        proposed = dict(type='tradeProposed', player='blue', tradeId=8)
        accepted = dict(type='tradeAccepted', player='white', tradeId=8)
        action = dict(type='rejectTrade', tradeId=8)
        # A rival accepts while this client is fetching events. The trade ID
        # and our own eligibility do not change.
        _, decide, paths, sent = stale.StaleTradeTests().run_script(
            [old, stale.events(0, proposed), fresh, fresh, stale.events(1, accepted),
             fresh, {'success': True}, stale.completed(fresh)], [action])
        self.assertEqual(sent, [action])
        self.assertEqual(paths.count('events?after=0'), 1)
        decide.assert_called_once_with(fresh['state'], 'red', [proposed, accepted], allow_offers=True)

    def test_prior_reply_can_resolve_hidden_theft_without_transferring(self):
        offsets = {name: i * 5 for i, name in enumerate(SEATS)}
        prefix = [
            dict(type='resourcesProduced', production={'blue': {'ore': 1, 'wood': 1},
                                                       'white': {'wheat': 1}}),
            dict(type='resourceStolen', player='orange', target='blue', resource='ore'),
            dict(type='tradeProposed', tradeId=2, player='white', offering={'wheat': 1},
                 requesting={'ore': 1})]

        def possible(*responses):
            events = [order.local.filter_event_for_player(e, 'red') for e in prefix + list(responses)]
            self.assertNotIn('resource', events[1])
            return set(_replay(events, offsets, 'red'))

        before = possible()
        self.assertEqual(len(before), 2)
        self.assertEqual(possible(dict(type='tradeRejected', tradeId=2, player='orange')), before)
        accepted = possible(dict(type='tradeAccepted', tradeId=2, player='orange'))
        countered = possible(dict(type='tradeProposed', tradeId=3, counterTo=2, player='orange',
                                  offering={'wood': 1}, requesting={'wheat': 1}))
        self.assertEqual((len(accepted), len(countered)), (1, 1))
        self.assertEqual(accepted | countered, before)
        self.assertEqual(next(iter(accepted))[offsets['orange'] + INDEX['ore']], 1)


class SchedulingParity(TestCase):
    def test_all_permutations_proposers_and_subsets(self):
        for seats, active, mask in product(permutations(SEATS), SEATS, range(8)):
            others = tuple(s for s in seats if s != active)
            done = [s for i, s in enumerate(others) if mask & (1 << i)]
            d = dict(turnOrder=seats, currentPlayer=active, turnNumber=4,
                     trades=[dict(proposer=active, tradeId=3, counterTo=None,
                                  accepting=done[:1], rejected=done[1:])])
            for mode in order.MODES:
                select = order.scheduler(201, 7, mode)
                ranked = order.priority(seats, active, 4, 201, 7, mode)
                expected = next((s for s in ranked if s not in done), active)
                actual = next(s for s in (*others, active) if select(d, s))
                self.assertEqual(actual, expected)
                if mode == 'native':
                    self.assertEqual(actual, _actor(d))

    def test_reply_rank_depends_on_absolute_seat_even_with_equal_turns(self):
        counts = [[0] * 3 for _ in SEATS]
        for active in SEATS:
            for i, name in enumerate(order.priority(SEATS, active, 4, 201, 7, 'native')):
                counts[SEATS.index(name)][i] += 1
        self.assertEqual(counts, [[3, 0, 0], [1, 2, 0], [0, 2, 1], [0, 0, 3]])

    def test_orphan_counter_does_not_recruit_off_turn_responders(self):
        d = dict(turnOrder=SEATS, currentPlayer='white', turnNumber=4,
                 trades=[dict(proposer='blue', tradeId=4, counterTo=3, accepting=[], rejected=[])])
        for mode in order.MODES:
            select = order.scheduler(201, 7, mode)
            self.assertEqual([s for s in SEATS if select(d, s)], ['white'])
