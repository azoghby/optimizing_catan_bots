"""Regression tests for the public trade label, information and ranking boundaries."""
from copy import deepcopy
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from evaluations.goal_rtradelearn import Candidate, rerank, snapshot
from evaluations.r_tradelearn import Book, SCHEMA, dataset, examples, learn, metrics, predict
from tests.test_trades import opening, set_public_points

SEATS = ['orange', 'blue', 'red', 'white']
WOOD = (1, 0, 0, 0, 0)
ORE = (0, 0, 0, 0, 1)
WHEAT = (0, 0, 0, 1, 0)
GIVE = WOOD + ORE
ALT = WOOD + WHEAT


def proposal(tid, actor='orange', **kwargs):
    return dict(type='tradeProposed', player=actor, offering={'wood': 1},
                requesting={'ore': 1}, tradeId=tid, **kwargs)


def doc(*events):
    return dict(gameId='unit', turnOrder=SEATS, events=list(events))


def rejected(tid):
    return dict(type='tradeCancelled', player='orange', reason='allRejected', tradeId=tid)


class TradeLearnTests(unittest.TestCase):
    def test_link_counter_after_cancellation_and_censor_silent_quote(self):
        rows = examples(doc(
            proposal(0), proposal(1, 'red', counterTo=0),
            dict(type='tradeCancelled', player='orange', tradeId=0, reason='currentPlayerMoved'),
            dict(type='tradeExecuted', player='red', partner='orange', offering={'wood': 1},
                 requesting={'ore': 1}, tradeId=1),
            proposal(2), rejected(2), proposal(3),
            dict(type='tradeCancelled', player='orange', tradeId=3, reason='currentPlayerMoved')))
        self.assertEqual([r.outcome for r in rows], ['counter', 'refused'])
        self.assertEqual(rows[0].responses, {'red'})

    def test_positive_answer_without_execution_is_negative(self):
        rows = examples(doc(proposal(1),
                            dict(type='tradeAccepted', tradeId=1, player='blue'),
                            dict(type='tradeCancelled', tradeId=1, player='orange', reason='cancelled')))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0].outcome, 'unclosed')
        self.assertEqual(rows[0].y, 0)

    def test_private_card_types_and_future_events_cannot_change_inputs(self):
        d = doc(dict(type='setupResourcesGranted', player='blue',
                     resources={'ore': 2, 'wheat': 2, 'sheep': 1}),
                dict(type='resourceStolen', player='white', target='blue', resource='ore'),
                dict(type='devCardBought', player='blue', card='knight'),
                proposal(1), rejected(1))
        changed = deepcopy(d)
        changed['events'][1]['resource'] = 'wheat'
        changed['events'][2]['card'] = 'victoryPoint'
        changed['events'].extend([proposal(2), rejected(2)])
        self.assertEqual(examples(d)[0].x, examples(changed)[0].x)
        for event in changed['events']:
            if event['type'] in ('resourceStolen', 'devCardBought'):
                event.pop('resource', None)
                event.pop('card', None)
        self.assertEqual(examples(d)[0].x, examples(changed)[0].x)

    def test_public_supply_and_shared_robbery_uncertainty(self):
        b = Book(SEATS)
        b.observe(dict(type='resourcesProduced', production={'red': {'ore': 2, 'wood': 1}}))
        self.assertEqual(b.features('orange', WOOD, ORE)['certain'], 1)
        b.observe(dict(type='resourceStolen', player='white', target='red'))
        self.assertEqual(b.features('orange', WOOD, ORE)['possible'], 2)
        self.assertEqual(b.features('orange', WOOD, ORE)['certain'], 1)
        b.observe(dict(type='monopolyPlayed', player='orange', collected={'red': 1, 'white': 1},
                       resource='ore'))
        self.assertEqual(b.seats['red'].known[-1], 0)
        self.assertEqual(b.seats['white'].count, 0)

    def test_json_codec_can_omit_empty_resource_collections(self):
        b = Book(SEATS)
        b.observe(dict(type='monopolyPlayed', player='red', resource='ore'))
        b.observe(dict(type='resourcesProduced'))
        b.observe(dict(type='setupResourcesGranted', player='blue'))
        self.assertEqual(sum(s.count for s in b.seats.values()), 0)

    def test_proposer_interest_is_causal_and_reset(self):
        b = Book(SEATS)
        b.observe(dict(type='setupResourcesGranted', player='red', resources={'ore': 1}))
        b.observe(proposal(1, 'red'))
        self.assertEqual(b.features('orange', ORE, WOOD)['mutual'], 0)
        b.observe(dict(type='resourcesProduced', production={'red': {'wood': 1}}))
        self.assertEqual(b.features('orange', ORE, WOOD)['mutual'], 1)
        b.observe(dict(type='diceRolled', player='red'))
        self.assertEqual(b.features('orange', ORE, WOOD)['mutual'], 0)

    def test_aborted_game_with_completion_time_is_excluded(self):
        with TemporaryDirectory() as directory:
            d = doc(proposal(1), rejected(1))
            d.update(completedAt='2026-01-01T00:00:00Z', status='aborted')
            root = Path(directory)
            (root / '1234567890abcdef.json').write_text(json.dumps(d))
            with self.assertRaises(ValueError):
                dataset(root)
            d.update(gameId='second', status='completed')
            (root / '1234567890abcdee.json').write_text(json.dumps(d))
            self.assertEqual([gid for _, gid, _ in dataset(root)], ['second'])

    def test_rolling_fit_never_trains_on_last_block(self):
        def cohort(offset, name):
            d = doc(proposal(1), rejected(1), proposal(2),
                    dict(type='tradeExecuted', player='orange', partner='red', tradeId=2,
                         offering={'wood': 1}, requesting={'ore': 1}))
            d['gameId'] = name
            return [(datetime(2026, 1, 1, tzinfo=timezone.utc) + timedelta(days=offset),
                     name, examples(d))]
        first, later, last = cohort(0, 'a'), cohort(1, 'b'), cohort(2, 'c')
        model, report = learn([first, later, last])
        self.assertEqual(model['offers'], 4)
        self.assertEqual(model['executed'], 2)
        self.assertEqual([r['train_games'] for r in report], [1, 2])
        last[0][2][0].outcome = 'direct'
        self.assertEqual(learn([first, later, last])[0], model)
        with self.assertRaises(ValueError):
            learn([later, first])
        with self.assertRaises(ValueError):
            learn([first, cohort(2, 'a')])

    def test_tied_predictions_and_schema(self):
        d = doc(proposal(1), rejected(1), proposal(2), rejected(2))
        rows = examples(d)
        rows[1].outcome = 'direct'
        self.assertEqual(metrics(rows, [.5, .5])['auc'], .5)
        self.assertEqual(metrics(rows, [.1, .9])['auc'], 1.)
        with self.assertRaises(ValueError):
            predict({'schema': 'stale'}, rows[0].x)
        self.assertEqual(set(snapshot()['weights']), set(rows[0].x))
        self.assertGreater(predict(snapshot(), rows[0].x), 0.)

    def test_bounded_ranking_and_late_guard(self):
        b = Book(SEATS)
        model = {'schema': SCHEMA, 'weights': {'buy_wheat': 8, 'bias': -5}}
        self.assertEqual(rerank([(1., GIVE), (.98, ALT)], b, 'orange', model), ALT)
        self.assertEqual(rerank([(1., GIVE), (.90, ALT)], b, 'orange', model), GIVE)
        game = opening()
        h = game.state.colors[0]
        bot = Candidate(h)
        bot._messages = [dict(type='diceRolled', player=h.name.lower())]
        premium = WOOD + (0, 0, 0, 2, 0)
        with patch('evaluations.goal_rtradelearn.snapshot', return_value=model):
            self.assertEqual(bot.rank(game.state, h, [(1., GIVE), (.99, premium)]), GIVE)
            self.assertEqual(bot.rank(game.state, h, [(1., GIVE), (.98, ALT)]), ALT)
            set_public_points(game, h, 7)
            self.assertEqual(bot.rank(game.state, h, [(1., GIVE), (.98, ALT)]), GIVE)
