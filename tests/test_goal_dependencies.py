import unittest

from evaluations.goal_dependencies import audit


class DependencyTests(unittest.TestCase):
    def record(self, *events):
        return audit(dict(players=[dict(name="CatanOfflineExpert",color="red")],
                          events=[
                              dict(type="diceRolled", player="blue"),
                              dict(type="resourcesProduced", production={
                                  "blue":dict(sheep=1,wheat=1,wood=1),
                                  "red":dict(ore=1,brick=1)}),
                              dict(type="tradeExecuted",player="blue",partner="red",tradeId=1,
                                   offering=dict(wood=1),requesting=dict(ore=1)),
                              *events]))[0]

    def test_both_sides_spend_before_turn_ends(self):
        r = self.record(dict(type="devCardBought",player="blue"),
                        dict(type="turnEnded",player="blue"),
                        dict(type="diceRolled",player="red"),
                        dict(type="roadBuilt",player="red"))
        self.assertEqual(r["partner"], ("devCardBought",1))
        self.assertEqual(r["hero"], ("roadBuilt",2))

    def test_new_supply_and_censoring(self):
        r = self.record(dict(type="turnEnded",player="blue"),
                        dict(type="resourcesProduced",production={"red":{"wood":1}}),
                        dict(type="roadBuilt",player="red"))
        self.assertEqual(r["partner"],("unused",1))
        self.assertEqual(r["hero"],("censored",1))

    def test_theft_before_spending(self):
        r = self.record(dict(type="resourceStolen",player="blue",target="red",resource="wood"),
                        dict(type="turnEnded",player="blue"))
        self.assertEqual(r["hero"], ("resourceStolen",1))
