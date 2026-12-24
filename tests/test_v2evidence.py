import csv
from unittest import TestCase
from evaluations.v2evidence import DEFAULT, TRIALS
from evaluations.v2report import exact


class PublishedPairs(TestCase):
    def test_research_alias_is_the_tested_class(self):
        from evaluations.goal_auctionv2 import Candidate
        from evaluations.goal_v2sites import Candidate as Sites
        self.assertIs(Candidate, Sites)

    def test_confirmation_grids(self):
        with DEFAULT.open() as f:
            data = list(csv.DictReader(f))
        self.assertEqual(len(data), 2560)
        for (name, start, count, field), expected in zip(
                TRIALS, [(550,671,386,265), (170,224,133,79)], strict=True):
            group = [r for r in data if r['trial'] == name]
            self.assertEqual(len(group), count)
            for i, row in enumerate(group):
                self.assertEqual(int(row['seed']), start+i)
                self.assertEqual(int(row['seat']), i%4)
                self.assertEqual(row['field'], ('normal','mixed')[i//4%2] if field=='vary' else field)
            pairs = [(int(r['auction_win']), int(r['sites_win'])) for r in group]
            self.assertTrue(all(x in (0,1) and y in (0,1) for x,y in pairs))
            summary = (sum(x for x,y in pairs), sum(y for x,y in pairs),
                       pairs.count((0,1)), pairs.count((1,0)))
            self.assertEqual(summary, expected)
            self.assertLess(exact(*summary[-2:]), .001)
