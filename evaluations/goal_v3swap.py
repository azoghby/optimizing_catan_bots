"""Opt-in supplier substitution. See docs/V3_SWAP.md for the archived prefix audit."""
from collections import Counter

from catanatron import state_functions as sf
from catanatron.game import is_valid_action
from catanatron.models.enums import Action, ActionType as T

from bots.endgame import rates
from bots.land_strategy import ROAD_SETTLEMENT
from bots.v23 import exchange, shortage
from .goal_auctionv22 import Candidate as Frozen
from .goal_opposition import bundles, history, valuation
from .goal_rfund import costly
from .goal_v2bargain import allowance
from .goal_v2threat import added_risk, posterior
from .goal_v3plan import projects


def substitutes(state, hero, hand, offer, requested):
    """Keep every currently affordable major recipe. Add at least one new one."""
    if (sum(offer)!=1 or sum(requested) not in (1,2)
            or all(n<=h for n,h in zip(requested,hand))):
        return
    menu = tuple(cost for cost in projects(state,hero) if cost!=ROAD_SETTLEMENT)
    prices = rates(state.board,hero)
    def ready(cards):
        return {c for c in menu if not shortage(cards,c,prices,state.resource_freqdeck)}
    before = ready(hand)
    for pay in bundles(hand,1):
        if any(p and (a or b) for p,a,b in zip(pay,offer,requested)):
            continue
        if ready(exchange(hand,pay,offer))>before:
            yield pay


def substitute(game, hero, actions, events, memory):
    s = game.state
    rival = s.colors[s.current_turn_index]
    if (not events or rival==hero or s.current_color()!=hero or not s.current_trade
            or any(a.action_type in (T.ACCEPT_TRADE,T.CANCEL_TRADE) for a in actions)):
        return
    hand = tuple(sf.get_player_freqdeck(s,hero))
    offer,requested = tuple(s.current_trade[:5]),tuple(s.current_trade[5:10])
    if sum(hand)<3 or history(s,hero,T.COUNTER_TRADE):
        return
    options = list(substitutes(s,hero,hand,offer,requested))
    if not options or not allowance(events,hero,rival):
        return
    # An adapter can censor secondary replies in the compact action history.
    for event in reversed(events):
        if event['type']=='turnEnded':
            break
        if event['type']=='tradeProposed' and event['player']==hero.name.lower():
            return
    seen = history(s,rival)
    samples = Counter(tuple(cards) for cards in posterior(game,hero,memory).get(rival,())
                      if all(h>=n for h,n in zip(cards,offer)))
    if not samples:
        return
    mine,other = valuation(s,hero),valuation(s,rival)
    points = sf.get_visible_victory_points(s,rival)
    prices = []
    for pay in options:
        move = Action(hero,T.COUNTER_TRADE,offer+pay)
        if (move.value in seen or not is_valid_action(actions,s,move)
                or costly(s,hero,hand,pay,offer)):
            continue
        gain = mine(exchange(hand,pay,offer))-mine(hand)
        if gain<=.11+.09*max(0,points-5):
            continue
        score = 0.
        for cards,weight in samples.items():
            benefit = other(exchange(cards,offer,pay))-other(cards)
            surplus = gain-(.12+.12*max(0,points-4))*benefit
            if benefit>.005 and surplus>.05:
                score += weight*surplus
        if score>=.05*sum(samples.values()):
            prices.append((score,move))
    for _,move in sorted(prices,key=lambda pair:pair[0],reverse=True):
        if added_risk(game,move,memory)<.06:
            return move


class Candidate(Frozen):
    LABEL = 'Auction V3 supplier substitution'

    def decide(self,game,playable_actions):
        move = super().decide(game,playable_actions)
        if move.action_type!=T.REJECT_TRADE or self.limit==0:
            return move
        return substitute(game,self.color,playable_actions,getattr(self,'_messages',()),
                          getattr(self,'_hand_memory',None)) or move


def audit():
    """Replay recorded prefixes only. Validate substitutions without executing them."""
    from pathlib import Path
    from random import Random
    from .goal_v3territory_audit import observed
    from .v3_restore import _action, _preflight, filtered, local
    from .v3_memory import CachedSeat
    cfg,pairs = _preflight(Path('.local/v3/trade256'))
    if (cfg['start'],cfg['count'],cfg['policies'])!=(131006000,256,['auctionv22','v3trade']):
        raise ValueError('Wrong comparison')
    validate = local.OpenHexEngine(Random(1))._validate
    counts = Counter()
    for pair in pairs[:32]:
        g = pair['games']['auctionv22']
        hero = g['hero']
        history_log = []
        seat = None
        changed = set()
        for step,board,state,events in observed(g,min(g['turns']-1,48)):
            turn,actor,move = g['trace'][step]
            if actor==hero and state.current_player.value!=hero and move['type']=='rejectTrade':
                counts['rejections'] += 1
                if turn in changed:
                    continue
                view = filtered(state,hero)
                if seat is None:
                    seat = CachedSeat(board)
                    seat.policy = Candidate
                candidate = seat.decide(view,hero,history_log)
                if candidate!=move:
                    if (candidate['type']!='proposeTrade' or candidate.get('counterTo')!=move['tradeId']
                            or validate(state,_action(candidate,hero)) or turn in changed):
                        raise ValueError('Unexpected or invalid counter')
                    check = CachedSeat(board)
                    check.policy = Frozen
                    if check.decide(view,hero,history_log)!=move:
                        raise ValueError('Incumbent failed to reproduce')
                    changed.add(turn)
                    counts['changed'] += 1
                    print(g['seed'],step,turn,candidate,flush=True)
            history_log.extend(events)
        counts['boards'] += 1
        counts['exposed'] += bool(changed)
    print(counts)


if __name__=='__main__':
    audit()
