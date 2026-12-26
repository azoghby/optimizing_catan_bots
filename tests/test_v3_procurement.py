"""Public stock and archived decision regressions. Never run a continuation."""
from collections import Counter, defaultdict
from copy import deepcopy
import json
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase, SkipTest, skipUnless
from unittest.mock import patch

from evaluations import goal_v3price as price, goal_v3surplus as surplus
from evaluations.v3_memory import CachedSeat, support


class Combined(price.Candidate, surplus.Candidate):
    """Test-only composition. Both policies share one inherited observation."""

    budget = 0


class Procurement(TestCase):
    def test_cache_and_precedence(self):
        self.assertTrue(support(Combined))
        self.assertIs(Combined.decide, price.Candidate.decide)
        self.assertIs(Combined.rank, surplus.Candidate.rank)
        self.assertEqual(Combined.__mro__.count(price.Frozen), 1)

    def test_uninvolved_theft_never_reveals_resource(self):
        # Minimal stock evidence matching game 1 immediately before event 177.
        offer = dict(type='tradeProposed', player='red', tradeId=1,
                     offering={'ore':1,'sheep':1,'wood':1}, requesting={'brick':1})
        income = dict(type='resourcesProduced', production={'red':{'ore':2}})
        for detail in ({}, {'resource':'ore'}, {'resource':'wood'}):
            steal = dict(type='resourceStolen', target='red', player='orange', **detail)
            for observer, remaining in [(price.observe, {}), (surplus.update, {'ore':2})]:
                floors, quotes = defaultdict(Counter), {1:offer}
                for event in (offer, income, steal):
                    observer(floors,event,quotes)
                self.assertEqual(floors['red'], Counter(remaining))
                self.assertFalse(floors['orange'])

    def test_equal_price_counter_cannot_be_auto_confirmed(self):
        from catanatron import Color
        from catanatron.models.enums import Action, ActionType as T

        hero, seller = Color.RED, Color.BLUE
        terms = (0,0,0,0,2,0,0,0,1,0)
        cancel = Action(hero,T.CANCEL_TRADE,None)
        quote = Action(hero,T.CONFIRM_TRADE,terms+(seller,))
        s = SimpleNamespace(colors=(hero,seller,Color.WHITE,Color.ORANGE), current_turn_index=0,
                            current_trade=terms+(0,), acceptees=(False,)*4)
        g = SimpleNamespace(state=s,vps_to_win=10)
        with (patch.object(price.Frozen,'decide',return_value=cancel),
              patch.object(price.sf,'get_actual_victory_points',return_value=4),
              patch.object(price.sf,'player_can_play_dev',return_value=False),
              patch.object(price.sf,'get_player_freqdeck',return_value=(0,1,1,0,5)),
              patch.object(price,'purchase',return_value=True),
              patch.object(price,'costly',return_value=False),
              patch.object(price,'eligible',return_value=True),
              patch.object(price.sf,'get_visible_victory_points',return_value=4),
              patch.object(price,'added_risk',return_value=0.)):
            self.assertEqual(Combined(hero).decide(g,[cancel,quote]),cancel)
            s.acceptees = (False,True,False,False)
            self.assertEqual(Combined(hero).decide(g,[cancel,quote]),quote)

    def test_bank_proof_uses_real_rate_and_stock(self):
        # Game 9. Five ore leave one ore available for a development draw.
        hand = (0,1,1,0,5)
        bank = (0,0,0,0,4,0,0,0,1,0)
        quote = price.replacement(bank)
        board = SimpleNamespace(buildings={}, buildable_node_ids=lambda _: (),
                                get_player_port_resources=lambda _: ())
        state = SimpleNamespace(board=board, resource_freqdeck=[10]*5, development_listdeck=[1])
        self.assertTrue(price.purchase(state,'red',hand,quote))
        for port in (None,'ORE'):
            board.get_player_port_resources = lambda _, p=port: (p,)
            self.assertFalse(price.purchase(state,'red',hand,quote))
        board.get_player_port_resources = lambda _: ()
        state.resource_freqdeck[3] = 0
        self.assertFalse(price.purchase(state,'red',hand,quote))


CACHE = Path('.local/ladder/live22/replays')


@skipUnless(CACHE.is_dir(), 'Requires local public V2.2 replay archive')
class PublicDecisions(TestCase):
    def prompt(self, game_id, stop):
        try:
            from evaluations.hexbridge import local
            from evaluations.r_position import _restore
            from evaluations.v3_restore import _private_check
        except ModuleNotFoundError as exc:
            if exc.name not in ('openhex','numpy'):
                raise
            raise SkipTest(str(exc)) from exc
        doc = json.loads((CACHE/(game_id+'.json')).read_text())
        self.assertEqual((doc['status'],doc['gameId']), ('completed',game_id))
        hero, = [p['color'] for p in doc['players'] if p['name']=='AuctionV22']
        prefix = doc['events'][:stop]
        roll = next(e for e in reversed(prefix) if e['type']=='diceRolled')
        # The original archive contains all hands. Keep those inside the restorer.
        state = _restore(doc, prefix, roll)
        view = local.convert_state_field_names(local.filter_state_for_player(local.to_json(state),hero))
        history = [local.convert_event_field_names(local.filter_event_for_player(e,hero)) for e in prefix]
        _private_check(view,history,hero)
        return view, hero, history

    def choose(self, cls, view, hero, history):
        class Replay(cls):
            budget = 0
        seat = CachedSeat(view['board'],'expert')
        seat.policy = Replay
        return seat.decide(deepcopy(view),hero,deepcopy(history))

    def test_game_1_port_before_winning_settlement(self):
        view, hero, history = self.prompt('fde1f6a6396647eb',3178)
        self.assertEqual(history[177], dict(type='resourceStolen',target='red',player='orange'))
        for observer, n in ((price.observe,0), (surplus.update,2)):
            floors, quotes = defaultdict(Counter), {}
            for e in history[:178]:
                if e['type']=='tradeProposed':
                    quotes[e['tradeId']] = e
                observer(floors,e,quotes)
            self.assertEqual(floors['red'], Counter(ore=n))
        with patch.object(surplus.Candidate,'rank',side_effect=AssertionError('proof repriced')):
            for cls in (price.Frozen,Combined):
                self.assertEqual(self.choose(cls,view,hero,history),
                                 dict(type='tradeWithBank',offering={'wheat':3},requesting={'brick':1}))

    def test_game_2_live_counter_and_expired_original(self):
        view, hero, history = self.prompt('57feb5fdb9ae4f93',55)
        # Restoration does not preserve pending orders. Read them from the prefix.
        for event in (history[51], history[53]):
            view['trades'].append(dict(tradeId=event['tradeId'], proposer=event['player'],
                offering=event['offering'], requesting=event['requesting'],
                counterTo=event.get('counterTo'), accepting=[],
                rejecting=[e['player'] for e in history if e['type']=='tradeRejected'
                           and e['tradeId']==event['tradeId']]))
        for cls in (price.Frozen,Combined):
            self.assertEqual(self.choose(cls,view,hero,history),dict(type='confirmTrade',tradeId=7))
        # Stress variant. Only the counter remains. A fresh chooser must still use ID 7.
        view['trades'].pop(0)
        self.assertEqual(self.choose(Combined,view,hero,history),dict(type='confirmTrade',tradeId=7))

    def test_game_9_bank_replacement_stays_in_its_own_hook(self):
        view, hero, history = self.prompt('370c3a2dcdab49ec',1174)
        for cls in (price.Frozen,surplus.Candidate):
            self.assertEqual(self.choose(cls,view,hero,history),
                             dict(type='tradeWithBank',offering={'ore':4},requesting={'wheat':1}))
        for cls in (price.Candidate,Combined):
            self.assertEqual(self.choose(cls,view,hero,history),
                             dict(type='proposeTrade',offering={'ore':2},requesting={'wheat':1}))
