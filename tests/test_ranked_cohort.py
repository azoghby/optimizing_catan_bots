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

    def test_acceptances_and_executed_counters(self):
        from evaluations.ranked_cohort import offers
        bid = dict(type="tradeProposed", player="a", tradeId=1,
                   offering={"ore": 1}, requesting={"brick": 2})
        yes = dict(type="tradeAccepted", tradeId=1)
        result = offers([bid, yes, yes, dict(bid, player="b", tradeId=2, counterTo=1),
                         dict(type="tradeExecuted", tradeId=2)], "a")
        self.assertEqual(result, dict(premium=1, premium_accepted=1, premium_closed=0,
                                      premium_counter_closed=1))

    def test_coastal_desert_site_is_legal(self):
        site = dict(x=3, y=0, z=-2)
        tile = dict(location=dict(x=2, y=0, z=-2), terrain="desert")
        game = dict(board=dict(tiles=[tile]), events=[
            dict(type="settlementBuilt", player="a", vertex=site),
            dict(type="diceRolled", die1=1, die2=1)])
        self.assertEqual(income(game, "a"), (0, 0))
