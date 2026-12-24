from unittest import TestCase

from evaluations.ranked_cohort import income, study


class Income(TestCase):
    def test_upgrade_and_departure(self):
        v = dict(x=1, y=0, z=1)
        roll = dict(type="diceRolled", die1=3, die2=3)
        game = dict(board=dict(tiles=[dict(location=dict(x=0,y=0,z=0),
                                           terrain="forest", number=6)]),
                    events=[roll, dict(player="a", type="setupSettlementPlaced", vertex=v),
                            roll, dict(player="a", type="cityBuilt", vertex=v),
                            roll, dict(type="diceRolled", die1=1, die2=3),
                            dict(player="a", type="playerLeft"), roll])
        self.assertEqual(income(game, "a"), (3, round(25/36, 2)))
        self.assertEqual(income(game, "b"), (0, 0))

    def test_completed_only(self):
        with self.assertRaises(ValueError):
            study(dict(status="active"))
