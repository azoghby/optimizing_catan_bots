"""Experimental supplier price for a rival's immediate production increase."""
from collections import Counter
from dataclasses import dataclass

from catanatron import state_functions as sf
from catanatron.models.enums import ActionType as T

from bots.endgame import rates
from bots.land_strategy import CITY, DEVELOPMENT, ROAD_SETTLEMENT, SETTLEMENT
from bots.v20_5 import PlanningBoard
from bots.v23 import exchange, shortage
from .goal_auctionv22 import Candidate as Frozen
from .goal_v2threat import posterior
from .goal_v3expand import access, funded


def economy(board, colors):
    """Structural pips. A temporary robber does not erase a productive site."""
    output = dict.fromkeys(colors,0)
    pips = Counter()
    for tile in board.map.land_tiles.values():
        if tile.resource:
            for node in tile.nodes.values():
                pips[node] += 6-abs(7-tile.number)
    for node,(owner,kind) in board.buildings.items():
        output[owner] += pips[node]*(2 if kind=='CITY' else 1)
    return output,pips


def opportunities(board, color, pips):
    homes = [n for n,(owner,k) in board.buildings.items() if owner==color and k=='SETTLEMENT']
    cities = sum(owner==color and k=='CITY' for owner,k in board.buildings.values())
    menu = {}
    if homes and cities<4:
        menu[CITY] = max(pips[n] for n in homes)
    if len(homes)<5:
        direct,near = access(board,color)
        if direct:
            menu[SETTLEMENT] = max(pips[n] for n in direct)
        if near:
            menu[ROAD_SETTLEMENT] = max(pips[n] for n in near)
    return menu


def best(menu,hand,prices,bank):
    return max((v for recipe,v in menu.items() if funded(hand,bank,prices,recipe)),default=0)


def credit(menu,hand,after,prices,bank,deck):
    """Own production, partial progress and newly affordable dev are alternatives."""
    immediate = best(menu,after,prices,bank)-best(menu,hand,prices,bank)
    progress = max((pips/2 for cost,pips in menu.items()
                    if shortage(after,cost,prices,bank)==1 and shortage(hand,cost,prices,bank)>1),
                   default=0.)
    draw = (deck and not shortage(after,DEVELOPMENT,prices,bank)
            and shortage(hand,DEVELOPMENT,prices,bank)>0)
    return max(immediate,progress,3. if draw else 0.)


@dataclass(frozen=True)
class Price:
    ours: int
    theirs: int
    leader: int
    growth: float
    benefit: float
    premium: int

    @property
    def margin(self):
        # Relative to the strongest other seat and to our own income.
        strength = self.theirs/max(1,self.leader) * 2*self.theirs/max(1,self.theirs+self.ours)
        return self.growth*strength-self.benefit-2*(1+self.premium)


def price(game,move,memory):
    s,hero = game.state,move.color
    rival = s.colors[s.current_turn_index]
    if (move.action_type!=T.ACCEPT_TRADE or rival==hero or game.vps_to_win!=10
            or len(s.colors)!=4 or s.current_color()!=hero):
        return
    take,pay = move.value[:5],move.value[5:10]
    worlds = Counter(tuple(h) for h in posterior(game,hero,memory).get(rival,())
                     if all(n<=a for n,a in zip(take,h)))
    if not worlds:
        return
    board = PlanningBoard.snapshot(s.board)
    income,pips = economy(board,s.colors)
    menu = opportunities(board,rival,pips)
    prices,bank = rates(board,rival),s.resource_freqdeck
    growth = sum(weight * max(0,best(menu,exchange(h,take,pay),prices,bank)-best(menu,h,prices,bank))
                 for h,weight in worlds.items())/sum(worlds.values())
    hand = tuple(sf.get_player_freqdeck(s,hero))
    benefit = credit(opportunities(board,hero,pips),hand,exchange(hand,pay,take),
                     rates(board,hero),bank,bool(s.development_listdeck))
    return Price(income[hero],income[rival],max(income[c] for c in s.colors if c!=hero),
                 growth,benefit,max(0,sum(take)-sum(pay)))


class Candidate(Frozen):
    LABEL = 'Auction V3 production-aware supplier'

    def decide(self,game,playable_actions):
        move = super().decide(game,playable_actions)
        if move.action_type==T.ACCEPT_TRADE:
            p = price(game,move,getattr(self,'_hand_memory',None))
            if p and p.margin>0:
                return next((a for a in playable_actions if a.action_type==T.REJECT_TRADE),move)
        return move


def audit():
    """Compare frozen replies on the same completed control prompts, never continue them."""
    from pathlib import Path
    from random import Random
    from .goal_v3territory_audit import observed
    from .goal_v3accept import Candidate as Accept
    from .v3_restore import _action, _preflight, filtered, local
    from .v3_memory import CachedSeat

    cfg,pairs = _preflight(Path('.local/v3/trade256'))
    if (cfg['start'],cfg['count'],cfg['policies'])!=(131006000,256,['auctionv22','v3trade']):
        raise ValueError('Unexpected panel')
    validate = local.OpenHexEngine(Random(1))._validate
    counts = Counter()
    for pair in pairs[:32]:
        g = pair['games']['auctionv22']
        hero = g['hero']
        history,agents,seen = [],[],set()
        for step,board,state,events in observed(g,g['turns']-1):
            turn,actor,move = g['trace'][step]
            if actor==hero and move['type']=='acceptTrade':
                if not agents:
                    for role in (Frozen,Accept,Candidate):
                        seat = CachedSeat(board)
                        seat.policy = role
                        agents.append(seat)
                view = filtered(state,hero)
                base,old,new = [agent.decide(view,hero,history) for agent in agents]
                if base!=move:
                    raise ValueError('Unreproduced acceptance')
                root = next(t for t in view['trades'] if t['tradeId']==move['tradeId'])
                premium = sum(root['offering'].values())>sum(root['requesting'].values())
                active = view['currentPlayer']
                points = sum(1 for e in history if e.get('player')==active and e['type'] in
                             ('setupSettlementPlaced','settlementBuilt','cityBuilt'))
                points += 2*((view['longestRoadPlayer']==active)+(view['largestArmyPlayer']==active))
                counts['accepts'] += 1
                counts['both'] += int(old!=base and new!=base)
                for name,choice in [('accept',old),('supplier',new)]:
                    if choice==base:
                        continue
                    if (choice!={'type':'rejectTrade','tradeId':move['tradeId']}
                            or validate(state,_action(choice,hero))):
                        raise ValueError('Invalid veto')
                    seen.add(name)
                    counts[name] += 1
                    counts[name+'_premium'] += int(premium)
                    counts[name+'_under6'] += int(points<6)
                    for t,c,m in g['trace'][step+1:]:
                        if t!=turn:
                            break
                        if (c==active and m['type']=='confirmTrade' and m.get('partner')==hero
                                and m['tradeId']==move['tradeId']):
                            counts[name+'_filled'] += 1
                            counts[name+'_built'] += int(any(t2==turn and c2==active and
                                m2['type'] in ('buildCity','buildSettlement')
                                for t2,c2,m2 in g['trace'][step+1:]))
                            break
            history.extend(events)
        counts['boards'] += 1
        for name in seen:
            counts[name+'_boards'] += 1
    print(dict(counts))


if __name__=='__main__':
    audit()
