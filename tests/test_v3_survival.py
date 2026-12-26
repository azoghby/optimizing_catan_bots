"""Synthetic public placement logs. No opponents or games are run."""
from copy import deepcopy
from unittest import SkipTest, TestCase

try:
    from openhex import generate_standard_board, to_json
    from evaluations import v3_survival as audit
except ModuleNotFoundError as exc:
    if exc.name not in ('openhex', 'numpy'):
        raise
    raise SkipTest(str(exc)) from exc


def fixture():
    terrain = to_json(generate_standard_board(19))
    geometry = audit.geometry_for(terrain)
    order = ['white', 'red', 'orange', 'blue']
    graph = audit.Board(geometry.map).buildable_subgraph
    left, events = set(geometry.map.land_nodes), []
    for i, c in enumerate(order + order[::-1]):
        n = min(left)
        left.difference_update({n}, graph[n])
        events.append(dict(type='setupSettlementPlaced', player=c, vertex=geometry.vertices[n]))
        if i >= 4:
            events.append(dict(type='setupResourcesGranted', player=c, resources={}))
        events.append(dict(type='setupRoadPlaced', player=c,
                           vertices=[geometry.vertices[k] for k in (n, min(graph[n]))]))
    return dict(gameId='example', board=terrain, events=events, turnOrder=order)


class Survival(TestCase):
    def test_visibility_order_and_swing_seat(self):
        calls = []

        class Observer(audit.OpeningDraft):
            def return_options(self, node):
                calls.append((self.color.name.lower(), len(self.board.buildings),
                              len(self.board.roads)//2, self.snake.index(self.color)))
                return super().return_options(node)

        doc = fixture()
        original = deepcopy(doc)
        result = audit.evaluate([doc], Observer)
        self.assertEqual(calls, [(c, i, i, i) for i, c in enumerate(doc['turnOrder'])])
        self.assertEqual(doc, original)
        self.assertEqual(result['contested']['observations'], 3)
        swing = result['seats'][3]
        self.assertEqual((swing['top_survives'], swing['brier'], swing['choices']), (1, 0, 1))

    def test_malformed_chronology_and_duplicate_games(self):
        for fault in ('actor', 'missing_road', 'grant', 'blocked', 'double', 'extra'):
            d = fixture()
            events = d['events']
            if fault == 'actor':
                events[0]['player'] = 'red'
            if fault == 'missing_road':
                events.pop()
            if fault == 'grant':
                events[9]['player'] = 'white'
            if fault == 'blocked':
                events[2]['vertex'] = events[0]['vertex']
            if fault == 'extra':
                events.append(events[0])
            with self.subTest(fault=fault), self.assertRaises(ValueError):
                audit.records([d, d] if fault == 'double' else [d])

    def test_probability_is_survival_not_vote_share(self):
        pred = dict(ranked=[4, 9, 8], p={4: 1., 9: .5, 8: .5}, modal=4, high=4, reverse=None,
                    scores={4: 3., 9: 2., 8: 1.}, projected=2.5, share=.5, choices=2)
        scored = audit.score(pred, {9, 8}, 9)
        self.assertAlmostEqual(scored['brier'], .5)
        self.assertEqual((scored['realized_best'], scored['value_mae']), (2., .5))
        self.assertEqual((scored['top_p'], scored['share'], scored['top_survives']), (1, .5, 0))
        self.assertEqual(audit._modal({8: 3, 1: 3, 2: 1}), (1, 8))
        with self.assertRaises(ValueError):
            audit.score(pred, {1, 4}, 1)

    def test_subclass_matching_and_cardinality(self):
        class Broken(audit.OpeningDraft):
            def return_options(self, node):
                return []

        d = fixture()
        with self.assertRaisesRegex(ValueError, 'each scenario'):
            audit.evaluate([d], Broken)
        result = audit.compare([d], audit.OpeningDraft)
        self.assertEqual(result['reference'], result['candidate'])
        self.assertEqual(result['delta']['brier'], dict(mean=0, ci95=None))
