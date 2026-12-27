"""Descriptive funding of observed paid settlements and cities in pinned replays.

    python -m evaluations.v3_funding

Track one player's own hand, including transfers involving that player only.
Remove specified net transfers, retaining other recorded flows. This measures
recipe deficits, not whether another strategy could make the purchase.
"""
from collections import Counter, defaultdict
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path

from .hexbridge.replay import BUILD_COSTS
from .v3_shift import LEADERS, HERO, IDS


@dataclass(frozen=True)
class Purchase:
    game: str
    who: str
    turn: int
    kind: str
    preceded: bool
    banked: bool
    domestic: bool
    bank: bool
    supplier: bool
    both: bool
    window_trade: bool
    any_exchange: bool


def deficit(hand, cost, *flows):
    """Only flag a shortage of an actual recipe input. Keep signed flows."""
    return any(hand[r]-sum(f[r] for f in flows)<n for r,n in Counter(cost).items())


def purchases(doc, who):
    order = doc['turnOrder']
    hand, domestic, bank, supplier = Counter(),Counter(),Counter(),Counter()
    t,had_trade,had_bank = 1,False,False
    for event in doc['events']:
        actor,k = event.get('player'),event['type']
        active = order[(t-1)%4]
        if k in ('gameWon','turnEnded'):
            if actor!=active or event.get('turnNumber',t)!=t:
                raise ValueError('Invalid turn')
            if k=='gameWon':
                return
            if active==who:
                domestic.clear()
                bank.clear()
                supplier.clear()
                had_trade = had_bank = False
            t += 1
            continue
        if k=='resourcesProduced':
            hand.update(event['production'].get(who,{}))
        elif k in ('setupResourcesGranted','yearOfPlentyPlayed') and actor==who:
            hand.update(event['resources'])
        elif k=='resourcesDiscarded' and actor==who:
            hand.subtract(event['resources'])
        elif k=='resourceStolen' and who in (actor,event['target']):
            hand[event['resource']] += 1 if actor==who else -1
        elif k=='monopolyPlayed':
            collected = event['collected']
            hand[event['resource']] += sum(collected.values()) if actor==who else -collected.get(who,0)
        elif k in ('tradeExecuted','bankTradeExecuted') and who in (actor,event.get('partner')):
            pay,get = event['offering'],event['requesting']
            if actor!=who:
                pay,get = get,pay
            if k=='bankTradeExecuted':
                if actor!=active:
                    raise ValueError('Off-turn bank')
                flow = bank
                had_bank = True
            elif active not in (actor,event['partner']):
                raise ValueError('Inactive transfer')
            elif active==who:
                flow = domestic
                had_trade = True
            else:
                flow = supplier
            for pile in (flow,hand):
                pile.update(get)
                pile.subtract(pay)
        elif k in BUILD_COSTS and actor==who:
            cost = BUILD_COSTS[k]
            if actor!=active or deficit(hand,cost):
                raise ValueError('Unfunded recorded purchase')
            if k in ('cityBuilt','settlementBuilt'):
                yield Purchase(doc['gameId'],who,(t-1)//4+1,k,had_trade,had_bank,
                               deficit(hand,cost,domestic),deficit(hand,cost,bank),
                               deficit(hand,cost,supplier),deficit(hand,cost,domestic,bank),
                               deficit(hand,cost,domestic,supplier),
                               deficit(hand,cost,domestic,bank,supplier))
            hand.subtract(cost)
        if any(n<0 for n in hand.values()):
            raise ValueError('Inconsistent resource ledger')
    raise ValueError('Missing winner')


def collect():
    data = defaultdict(list)
    used = set()
    for label,folder in [('elite','.local/v3/elite'),('live','.local/ladder/live22/replays')]:
        ids = []
        for p in sorted(Path(folder).glob('????????????????.json')):
            d = json.loads(p.read_text())
            if any(e['type']=='playerLeft' for e in d['events']):
                continue
            if (d['status']!='completed' or d['gameId']!=p.stem or len(d['turnOrder'])!=4
                    or d['config']['victoryPoints']!=10 or p.stem in used):
                raise ValueError('Invalid replay')
            ids.append(p.stem)
            used.add(p.stem)
            for player in d['players']:
                if label=='elite' and player['name'] not in LEADERS:
                    continue
                cohort = 'leaders' if label=='elite' else 'V22' if player['name']==HERO else 'opponents'
                data[cohort].extend(purchases(d,player['color']))
        if sha256('\n'.join(ids).encode()).hexdigest()!=IDS[label]:
            raise ValueError('Unpinned replay sample')
    return data


def summarize(rows):
    return dict(total=len(rows),preceded=sum(x.preceded for x in rows),
                untouched=sum(not x.preceded and not x.banked for x in rows),
                domestic_only=sum(x.domestic and not x.bank for x in rows),
                bank_only=sum(x.bank and not x.domestic for x in rows),
                each=sum(x.domestic and x.bank for x in rows),
                neither=sum(not x.domestic and not x.bank for x in rows),
                jointly_removed=sum(x.both for x in rows),supplier=sum(x.supplier for x in rows),
                window_trade=sum(x.window_trade for x in rows),
                any_exchange=sum(x.any_exchange for x in rows))


if __name__=='__main__':
    for name,rows in collect().items():
        for n in (6,12):
            for kind in ('all','cityBuilt','settlementBuilt'):
                print(name,n,kind,summarize([r for r in rows if r.turn<=n and kind in ('all',r.kind)]))
