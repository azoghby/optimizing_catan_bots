from unittest import TestCase
from unittest.mock import patch

from catanatron.models.enums import ActionType as T
from catanatron.serialization import state_to_json

from evaluations import goal_v3territory as trial
from evaluations.goal_v3territory_audit import timing
from tests.test_trades import opening, set_hand, set_public_points


def prefix(name):
    return [dict(type='setupSettlementPlaced',player=name) for _ in range(2)] + [
        dict(type='setupResourcesGranted',player=name,resources={'sheep':1,'ore':1}),
        dict(type='diceRolled',player=name),
        dict(type='turnEnded',player=name),
        dict(type='resourcesProduced',production={name:{'wheat':1}}),
        dict(type='diceRolled',player=name)]


class TerritoryTests(TestCase):
    def test_one_chance_even_if_stolen_and_recovered(self):
        events = prefix('blue')
        self.assertTrue(trial.first_chance(events,'blue',(0,0,1,1,1)))
        self.assertFalse(trial.first_chance(events[1:],'blue',(0,0,1,1,1)))
        events += [dict(type='turnEnded',player='blue'),
                   dict(type='resourceStolen',player='red',target='blue',resource='wheat'),
                   dict(type='resourcesProduced',production={'blue':{'wheat':1}}),
                   dict(type='diceRolled',player='blue')]
        self.assertFalse(trial.first_chance(events,'blue',(0,0,1,1,1)))

    def test_large_natural_pass_cannot_have_been_a_pause(self):
        events = prefix('blue')
        events.insert(4,dict(type='resourcesProduced',production={'blue':{'wood':4,'wheat':1}}))
        events.insert(6,dict(type='resourcesDiscarded',player='blue',resources={'wood':4}))
        self.assertTrue(trial.first_chance(events,'blue',(0,0,1,2,1)))

    def test_filter_involved_trades_and_hidden_thefts(self):
        events = prefix('blue') + [
            dict(type='resourceStolen',player='orange',target='red'),
            dict(type='tradeExecuted',player='orange',partner='blue',
                 offering={'wood':1,'brick':1},requesting={'wheat':1}),
            dict(type='roadBuilt',player='blue'),
            dict(type='resourcesProduced',production={'blue':{'wheat':1}})]
        self.assertTrue(trial.first_chance(events,'blue',(0,0,1,1,1)))
        self.assertFalse(trial.first_chance(events,'blue',(1,0,1,1,1)))
        events[7]['target']='blue'
        self.assertFalse(trial.first_chance(events,'blue',(0,0,1,1,1)))

    def test_preserve_legal_action_if_expired_or_missing_history(self):
        g = opening()
        hero = g.state.current_color()
        set_hand(g,hero,(0,0,1,1,1))
        events = prefix(hero.name.lower())
        before = state_to_json(g)
        self.assertIsNone(trial.pause(g.state,hero,g.playable_actions,events,0))
        self.assertIsNone(trial.pause(g.state,hero,g.playable_actions,(),float('inf')))
        self.assertEqual(before,state_to_json(g))
        with patch.object(trial,'score',side_effect=(2.5,.5)):
            option = trial.pause(g.state,hero,g.playable_actions,events,float('inf'))
            self.assertEqual(option.action.action_type,T.END_TURN)
            self.assertIn(option.action,g.playable_actions)
        set_public_points(g,g.state.colors[1],4)
        self.assertIsNone(trial.pause(g.state,hero,g.playable_actions,events,float('inf')))

    def test_previous_draw_and_turn_limit(self):
        events = prefix('blue')
        hand = (0,0,1,1,1)
        events[4:4]=[dict(type='turnEnded',player='blue'),dict(type='diceRolled',player='blue')]*3
        self.assertFalse(trial.first_chance(events,'blue',hand))
        bought = prefix('blue')+[dict(type='devCardBought',player='blue')]
        self.assertFalse(trial.first_chance(bought,'blue',hand))

    def test_purchase_timing_respects_step_and_seat(self):
        game = dict(hero='blue', trace=[
            [2,'blue',dict(type='buyDevCard')],[2,'orange',dict(type='buildCity')],
            [6,'blue',dict(type='buildRoad')],[6,'blue',dict(type='buildSettlement')]])
        self.assertEqual(timing(game,1),[(6,'R'),(6,'S')])
