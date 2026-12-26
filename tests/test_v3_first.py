from unittest import TestCase

from catanatron.models.enums import Action, ActionRecord, ActionType as T

from evaluations.v3_plan_forks import DRAW, END, _fresh, fork
from tests.test_trades import opening, set_hand


class FirstOpportunityTests(TestCase):
    def setUp(self):
        self.game = opening()
        self.s = self.game.state
        self.hero = self.s.current_color()
        self.name = self.hero.name.lower()
        self.hand = (0, 0, 1, 2, 2)
        set_hand(self.game, self.hero, self.hand)
        self.actions = self.game.playable_actions
        self.draw = next(a for a in self.actions if a.action_type == DRAW)
        self.events = [self.event('setupSettlementPlaced') for _ in range(2)]
        self.events.append(self.event('diceRolled'))

    def event(self, kind, **args):
        return dict(type=kind, player=self.name, **args)

    def receive(self, **cards):
        self.events.append(self.event('resourcesProduced', production={self.name: cards}))

    def advance(self):
        self.events.extend([self.event('turnEnded'), self.event('diceRolled')])
        self.s.action_records.extend([ActionRecord(Action(self.hero, END, None), None),
                                      ActionRecord(Action(self.hero, T.ROLL, None), (2, 3))])

    def choose(self, **kw):
        return fork(self.game, self.hero, self.actions, self.draw, self.events, **kw)

    def test_earlier_buy_before_payment_even_on_same_turn(self):
        self.receive(sheep=1, wheat=1, ore=1)
        self.events.append(self.event('devCardBought'))
        self.receive(sheep=1, wheat=2, ore=2)
        self.assertIsNotNone(self.choose())
        self.assertIsNone(self.choose(first_only=True))

    def test_earlier_affordable_pass_persists_across_unaffordable_end(self):
        self.receive(sheep=1, wheat=1, ore=1)
        self.advance()
        self.events.append(dict(type='resourceStolen', player='red', target=self.name, resource='sheep'))
        self.advance()
        self.receive(sheep=1, wheat=1, ore=1)
        self.assertIsNotNone(self.choose())
        self.assertIsNone(self.choose(first_only=True))

    def test_seven_card_buy_is_outside_low_hand_window(self):
        self.receive(sheep=1, wheat=3, ore=3)
        self.events.append(self.event('devCardBought'))
        self.advance()
        self.receive(sheep=1)
        self.assertIsNotNone(self.choose())
        self.assertEqual(self.choose(first_only=True), self.choose())

    def test_prior_high_pass_still_vetoes_immediate_repeat(self):
        self.receive(sheep=1, wheat=2, ore=2, brick=2)
        self.advance()
        self.events.append(self.event('resourcesDiscarded', resources={'brick': 2}))
        self.assertIsNone(self.choose())
        self.assertIsNone(self.choose(first_only=True))
        self.events.append(dict(type='resourceStolen', player='red', target=self.name, resource='sheep'))
        self.advance()
        self.receive(sheep=1)
        self.assertIsNotNone(self.choose(first_only=True))

    def test_other_players_and_unaffordable_pass_do_not_exhaust_chance(self):
        self.receive(wheat=2, ore=2)
        self.advance()
        self.receive(sheep=1)
        self.events.append(dict(type='devCardBought', player='red'))
        self.assertIsNotNone(self.choose(first_only=True))
        self.assertEqual(self.choose(), self.choose(first_only=True))
        self.assertIsNone(self.choose(first_only=True, deadline=0))

    def test_no_memory_cannot_disprove_an_earlier_small_buy(self):
        self.assertTrue(_fresh(self.s, self.hero, self.hand, None, first_only=True))
        self.s.action_records.append(ActionRecord(self.draw, None))
        self.assertTrue(_fresh(self.s, self.hero, self.hand, None))
        self.assertFalse(_fresh(self.s, self.hero, self.hand, None, first_only=True))
