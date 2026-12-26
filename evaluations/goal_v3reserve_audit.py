"""Rebuild historical incoming offers just before the observer accepted."""
from copy import deepcopy
from collections import Counter
from catanatron.state_functions import get_actual_victory_points
from .goal_v3reserve import Candidate as Reserve, compare
from .goal_v3trade import margin
from .goal_auctionv22 import Candidate as Frozen
from .goal_v3learn import Candidate as Learn
from .goal_v3plan_audit import games
from .goal_v3trade import Candidate as Trade
from .hexbridge import local
from .hexbridge.agent import Seat
from .r_position import _restore


def accepted(doc, selected):
    actor = next(p['color'] for p in doc['players'] if p['name'] == 'AuctionV22')
    offers = {}
    for index, e in enumerate(doc['events']):
        if e['type'] == 'diceRolled':
            dice = e
        if e['type'] == 'tradeProposed':
            offers[e['tradeId']] = dict(proposer=e['player'], accepting=[], rejected=[],
                                        counterTo=e.get('counterTo'), **{k:e[k] for k in
                                        ('tradeId', 'offering', 'requesting')})
        if e['type'] not in ('tradeRejected', 'tradeAccepted'):
            continue
        offer = offers[e['tradeId']]
        if (e['type'] == 'tradeAccepted' and e['player'] == actor
                and offer['counterTo'] is None and e['tradeId'] in selected):
            prefix = doc['events'][:index]
            state = _restore(doc, prefix, dice)
            view = local.convert_state_field_names(local.filter_state_for_player(local.to_json(state), actor))
            history = [local.convert_event_field_names(local.filter_event_for_player(v, actor))
                       for v in prefix]
            view['trades'] = [deepcopy(offer)]
            yield e['tradeId'], actor, view, history
        offer['accepting' if e['type'] == 'tradeAccepted' else 'rejected'].append(e['player'])


def probe(policy, actor, view, history):
    seat = Seat(view['board'], 'expert')
    seat.policy = policy
    return seat.decide(view, actor, history)['type']


class Trace(Frozen):
    def decide(self, game, playable_actions):
        move = super().decide(game, playable_actions)
        print("points", get_actual_victory_points(game.state, self.color),
              "margin", margin(game, move, self._hand_memory) if move.action_type.name == "ACCEPT_TRADE" else None,
              "reserve", compare(game.state, self.color, move, float('inf')))
        return move


def audit():
    total = Counter()
    for i, doc in games():
        actor = next(p['color'] for p in doc['players'] if p['name'] == 'AuctionV22')
        executed = set()
        roll, last = 0, 0
        for e in doc['events']:
            if e['type'] == 'diceRolled':
                roll += 1
            if e['type'] == 'tradeExecuted' and actor in (e['player'], e['partner']):
                executed.add(e['tradeId'])
                last = roll
        if i in (13, 18, 20):
            print(i, 'last domestic deal on roll', last)
        for tid, who, view, history in accepted(doc, executed):
            total['probes'] += 1
            original = probe(Frozen, who, view, history)
            candidate = probe(Reserve, who, view, history)
            total['accepted by frozen'] += original == 'acceptTrade'
            total['changed'] += original != candidate
            if (i == 13 and tid in (260, 261)) or i in (18, 20) or original != candidate:
                print(i, tid, 'V22, trade, learn, reserve', original,
                      probe(Trade, who, view, history), probe(Learn, who, view, history), candidate)
                probe(Trace, who, view, history)
    print(total)


if __name__ == '__main__':
    audit()
