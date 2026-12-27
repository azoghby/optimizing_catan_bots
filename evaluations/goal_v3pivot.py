"""Pre-growth second or third development purchase, with one bounded funding window."""
from collections import Counter
from time import monotonic

from catanatron import state_functions as sf
from catanatron.game import is_valid_action
from catanatron.models.enums import ActionPrompt, ActionType as T

from bots.endgame import rates
from bots.land_strategy import CITY, DEVELOPMENT, SETTLEMENT
from bots.turn_search import fund
from bots.v23 import shortage
from .goal_auctionv22 import Candidate as Champion
from .goal_opposition import history
from .goal_v2growth import growth_trade
from .goal_v3expand import targets
from .goal_v3plan import projects
from .hexbridge.position import bundle
from .hexbridge.replay import BUILD_COSTS
from .v3_plan_forks import DRAW, END, KEYS, _recipe, fork


BUDGET = .20


def window(events, name, hand, limit, bought):
    """Reconstruct the first qualifying reserve and expire on the next end."""
    cards = Counter()
    homes = draws = rolls = ends = 0
    held = False
    for e in events:
        actor,k = e.get('player'),e['type']
        if k in ('playerLeft','gameWon'):
            return
        if actor==name:
            if k in ('cityBuilt','settlementBuilt'):
                return
            if k=='setupSettlementPlaced':
                homes += 1
            elif k=='diceRolled':
                if rolls!=ends:
                    return
                rolls += 1
            elif k=='turnEnded':
                if held or rolls!=ends+1:
                    return
                ends += 1
                held = 1<=draws<=2 and sum(cards.values())<min(7,limit) and _recipe(bundle(cards))
            elif k in BUILD_COSTS:
                if k=='devCardBought':
                    if held:
                        return
                    draws += 1
                cards.subtract(BUILD_COSTS[k])
            elif k in ('setupResourcesGranted','yearOfPlentyPlayed'):
                cards.update(e['resources'])
            elif k=='resourcesDiscarded':
                cards.subtract(e['resources'])
            elif k in ('bankTradeExecuted','tradeExecuted'):
                cards.subtract(e['offering'])
                cards.update(e['requesting'])
        if k=='tradeExecuted' and e['partner']==name:
            cards.subtract(e['requesting'])
            cards.update(e['offering'])
        elif k=='resourcesProduced':
            cards.update(e['production'].get(name,{}))
        elif k=='monopolyPlayed':
            take = e['collected']
            cards[e['resource']] += sum(take.values()) if actor==name else -take.get(name,0)
        elif k=='resourceStolen' and name in (actor,e['target']):
            if not e.get('resource'):
                return
            cards[e['resource']] += 1 if actor==name else -1
        if any(n<0 for n in cards.values()):
            return
    if (homes==2 and 1<=draws==bought<=2 and rolls==ends+1 and rolls<=6+held
            and bundle(cards)==hand):
        return 'follow' if held else 'entry'


def live_race(state,hero):
    """Keep Knight tempo if the next draw could complete our third Knight."""
    knights = sf.get_played_dev_cards(state,hero,'KNIGHT') + sf.get_dev_cards_in_hand(state,hero,'KNIGHT')
    high = max(sf.get_played_dev_cards(state,c,'KNIGHT') for c in state.colors if c!=hero)
    return knights>=2 or (knights==1 and high==2)


def follow(game,bot,actions,options,hand,prices,bank):
    """Use actual sites and import prices. Do not force an unfunded road."""
    s,hero = game.state,bot.color
    for t in options:
        payment = fund(t.cost,hand,bank,prices,(0,)*5)
        if payment is None:
            continue
        action = T.BUILD_CITY if t.cost==CITY else T.BUILD_SETTLEMENT
        if payment[2] is not None:
            return next((a for a in actions if a.action_type==T.MARITIME_TRADE and a.value==payment[2]),None)
        return next((a for a in actions if a.action_type==action and a.value==t.node),None)
    # Never displace another funded project or repeat bidding this turn.
    if (bot.limit==0 or history(s,hero) or any(cost!=DEVELOPMENT and
            not shortage(hand,cost,prices,bank) for cost in projects(s,hero))):
        return
    memory = getattr(bot,'_observed',None)
    if not memory or memory.index!=len(s.action_records):
        return
    bid = growth_trade(game,hero,memory,hand,[(t.cost,t.pips*t.safety/36) for t in options])
    return bid if bid and is_valid_action(actions,s,bid) else None


def alternative(bot,game,actions,move,deadline):
    s,hero = game.state,bot.color
    if (move.action_type not in (DRAW,END,T.OFFER_TRADE) or game.vps_to_win!=10
            or len(s.colors)!=4 or s.is_initial_build_phase or s.is_resolving_trade
            or s.current_prompt!=ActionPrompt.PLAY_TURN or s.current_color()!=hero
            or s.colors[s.current_turn_index]!=hero or not sf.player_has_rolled(s,hero)
            or sf.get_actual_victory_points(s,hero)>4 or monotonic()>=deadline):
        return
    bought = sf.get_dev_cards_in_hand(s,hero)+sf.get_played_dev_cards(s,hero)
    if (bought not in (1,2) or live_race(s,hero)
            or any(sf.get_visible_victory_points(s,c)+sf.player_num_dev_cards(s,c)>=8
                   for c in s.colors if c!=hero)
            or any(a.action_type.name.startswith('PLAY_') for a in actions)
            or not any(a.action_type==END for a in actions)):
        return
    hand,bank = tuple(sf.get_player_freqdeck(s,hero)),tuple(s.resource_freqdeck)
    events = getattr(bot,'_messages',None)
    try:
        phase = window(events,hero.name.lower(),hand,s.discard_limit,bought)
    except (KeyError,ValueError,TypeError,AttributeError):
        return
    if not phase or (phase=='entry' and move.action_type!=DRAW) or (phase=='follow' and not bot.PLAN):
        return
    prices = rates(s.board,hero)
    options = sorted((t for t in targets(s,hero) if t.cost in (CITY,SETTLEMENT)
                      and t.safety>=.75 and shortage(hand,t.cost,prices,bank)<=2),
                     key=lambda t:(-t.pips*t.safety,t.node))
    if not options or monotonic()>=deadline:
        return
    if phase=='follow':
        return follow(game,bot,actions,options,hand,prices,bank)
    pair = fork(game,hero,actions,move,events,deadline=deadline)
    if not pair:
        return
    end,features = pair
    if not bot.PLAN:
        return end
    bid = follow(game,bot,actions,options,hand,prices,bank)
    if bid:
        return bid
    info = dict(zip(KEYS,features,strict=True))
    # City has a single recipe. Site in fork includes road-linked builds.
    # For sites recheck the direct settlement recipe only.
    if (any(t.cost==CITY for t in options) and info['save_city']-info['draw_city']>=1/6):
        return end
    if any(t.cost==SETTLEMENT for t in options):
        from .goal_rfund import production
        from .v3_plan_forks import _forecast
        law = production(s.board,hero)
        left = tuple(h-d for h,d in zip(hand,DEVELOPMENT))
        stock = tuple(b+d for b,d in zip(bank,DEVELOPMENT))
        before = _forecast(law,hand,bank,s.discard_limit,prices,{SETTLEMENT:1},deadline)
        after = _forecast(law,left,stock,s.discard_limit,prices,{SETTLEMENT:1},deadline)
        if before and after and before[1]-after[1]>=1/6:
            return end


class Candidate(Champion):
    LABEL = 'V3 early development pivot'
    PLAN = True
    plan_expired = None

    def decide(self,game,playable_actions):
        start = monotonic()
        original = super().decide(game,playable_actions)
        if original.action_type not in (DRAW,END,T.OFFER_TRADE):
            return original
        deadline = min(start+1.1,monotonic()+BUDGET)
        result = alternative(self,game,playable_actions,original,deadline)
        if monotonic()>=deadline:
            if self.plan_expired is not None:
                self.plan_expired()
            return original
        return result if result is not None else original


def audit():
    """First deviations on the first 64 trade256 controls. No alternative execution."""
    from pathlib import Path
    from random import Random
    from .goal_v3territory_audit import observed
    from .v3_memory import CachedSeat
    from .v3_restore import _action, _preflight, filtered, local
    from .goal_v3second import Candidate as Hold

    cfg,pairs = _preflight(Path('.local/v3/trade256'))
    if (cfg['start'],cfg['count'],cfg['policies'])!=(131006000,256,['auctionv22','v3trade']):
        raise ValueError('Unexpected controls')
    validate = local.OpenHexEngine(Random(1))._validate
    totals = Counter()
    for pair in pairs[:64]:
        g = pair['games']['auctionv22']
        hero = g['hero']
        past,changed = [],set()
        draws = 0
        carried = False
        totals['boards'] += 1
        for j,board,state,events in observed(g,28):
            t,c,m = g['trace'][j]
            kind = m['type']
            if c==hero and kind in ('buildCity','buildSettlement'):
                break
            if (c==hero and draws in (1,2) and kind in ('buyDevCard','endTurn','proposeTrade')
                    and not state.trades and not state.pending_action and state.current_player.value==hero):
                view = filtered(state,hero)
                hand = bundle(next(p['hand'] for p in view['players'] if p['color']==hero))
                if (kind=='buyDevCard' and t<=24) or carried:
                    def choose(role):
                        seat = CachedSeat(board,'expert')
                        seat.policy = role
                        return seat.decide(view,hero,past)
                    if choose(Champion)!=m:
                        raise ValueError(('Unreproduced incumbent',g['seed'],j))
                    totals['verified'] += 1
                    if not carried:
                        totals['draw'+str(draws+1)] += 1
                    for label,role in [('hold',Hold),('pivot',Candidate)]:
                        if label in changed:
                            continue
                        action = choose(role)
                        if action!=m:
                            if validate(state,_action(action,hero)):
                                raise ValueError('Invalid candidate action')
                            changed.add(label)
                            totals[label+'_'+('follow' if carried else 'entry')+'_'+action['type']] += 1
                            print(g['seed'],j,label,kind,action['type'],flush=True)
                if kind=='endTurn':
                    if carried:
                        break
                    carried = _recipe(hand) and sum(hand)<7
            if c==hero and kind=='buyDevCard':
                draws += 1
            if draws>=3 or len(changed)==2:
                break
            past.extend(events)
        for k in changed:
            totals[k] += 1
        totals['both'] += int(len(changed)==2)
    print(dict(totals))


if __name__=='__main__':
    audit()
