"""Public turn-start army race and next-turn revealed card attribution.

    python -m evaluations.v3_army_timing

No games or private replay card labels. Rates count purchases, even if multiple.
A Knight play on the following own turn identifies a unique earlier draw only
if that draw was the sole card left in hand after the purchase turn. New cards
cannot be played on the same turn. Other paths remain censored.
"""
from collections import Counter, defaultdict
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
from statistics import fmean

from .v3_shift import HERO, LEADERS, IDS


PLAYS = ('knightPlayed','monopolyPlayed','roadBuildingPlayed','yearOfPlentyPlayed')
RACES = ('quiet','close','two','far','owner')


def race(knights, owner, who):
    if owner == who:
        return 'owner'
    if not max(knights.values()):
        return 'quiet'
    gap = max(knights.values()) - knights[who]
    return 'far' if gap >= 3 else 'two' if gap == 2 else 'close'


@dataclass
class Turn:
    game: str
    who: str
    n: int
    state: str
    stock: int
    hand: int
    buys: int = 0
    bought_after_claim: int = 0
    played: str = ''
    award: bool = False
    won: bool = False
    later: str = ''

    @property
    def isolated(self):
        return self.buys == 1 and self.hand == int(bool(self.played))


def public_turns(doc):
    order = doc['turnOrder']
    hand, knights = Counter(), dict.fromkeys(order,0)
    if len(knights)!=4 or len(order)!=4:
        raise ValueError('Expected four seats')
    owner, remaining = None,25
    rows = []
    index = 0
    current = None
    winner = None
    for e in doc['events']:
        kind = e['type']
        if kind not in (*PLAYS,'devCardBought','largestArmyAwarded','turnEnded','gameWon'):
            continue
        who = order[index%4]
        if winner is not None or e['player'] != who:
            raise ValueError('Unexpected action order')
        if current is None:
            current = Turn(doc['gameId'],who,index//4+1,race(knights,owner,who),remaining,hand[who])
        if kind=='devCardBought':
            if not remaining:
                raise ValueError('Empty deck')
            current.buys += 1
            current.bought_after_claim += int(current.award)
            remaining -= 1
            hand[who] += 1
        elif kind in PLAYS:
            if current.played or not current.hand:
                raise ValueError('Invalid development play')
            current.played = kind
            hand[who] -= 1
            if kind=='knightPlayed':
                knights[who] += 1
        elif kind=='largestArmyAwarded':
            if (current.played!='knightPlayed' or owner==who or knights[who]<3 or
                    knights[who]<=max(knights[c] for c in order if c!=who)):
                raise ValueError('Inconsistent award')
            owner = who
            current.award = True
        else:
            if e.get('turnNumber', index+1)!=index+1:
                raise ValueError('Bad turn index')
            if kind=='gameWon':
                winner = who
            rows.append(current)
            current = None
            index += 1
    if not winner:
        raise ValueError('Incomplete game')
    for i,t in enumerate(rows):
        t.won = t.who==winner
        if t.buys:
            if i+4>=len(rows):
                t.later = 'ended'
            else:
                follow = rows[i+4]
                if not t.isolated:
                    t.later = 'mixed'
                elif follow.award:
                    t.later = 'award'
                elif follow.played=='knightPlayed':
                    t.later = 'knight'
                else:
                    t.later = 'other' if follow.played else 'unknown'
    return rows


def collect():
    out = defaultdict(list)
    used = set()
    for group,folder in [('elite','.local/v3/elite'), ('live','.local/ladder/live22/replays')]:
        ids = []
        for p in sorted(Path(folder).glob('????????????????.json')):
            d = json.loads(p.read_text())
            if any(e['type']=='playerLeft' for e in d['events']):
                continue
            if (d['status']!='completed' or d['config']['victoryPoints']!=10
                    or d['gameId']!=p.stem or p.stem in used):
                raise ValueError('Replay mismatch')
            ids.append(p.stem)
            used.add(p.stem)
            names = {player['color']:player['name'] for player in d['players']}
            for t in public_turns(d):
                if group=='live':
                    out['v22' if names[t.who]==HERO else 'opponents'].append(t)
                elif names[t.who] in LEADERS:
                    out['leaders'].append(t)
        if sha256('\n'.join(ids).encode()).hexdigest()!=IDS[group]:
            raise ValueError('Unpinned archive')
    return out


def totals(rows):
    outcomes = Counter()
    for r in rows:
        if r.buys:
            outcomes[r.later] += r.buys
    return dict(games=len({t.game for t in rows}), seats=len({(t.game,t.who) for t in rows}),
                turns=len(rows), purchased=sum(t.buys>0 for t in rows), draws=sum(outcomes.values()),
                knights=sum(t.played=='knightPlayed' for t in rows), awards=sum(t.award for t in rows),
                after_claim=sum(t.bought_after_claim for t in rows), next_turn=dict(outcomes))


def contrast(rows, same_hand=False, min_games=1):
    """Standardize close to trailing turns at exact own turn and optional old-card status."""
    close = defaultdict(list)
    for t in rows:
        if t.state=='close':
            close[t.n,bool(t.hand) if same_hand else None].append(t)
    pairs = []
    for t in rows:
        if t.state!='far':
            continue
        donors = [x for x in close[t.n,bool(t.hand) if same_hand else None] if x.game!=t.game]
        if len({d.game for d in donors})>=min_games:
            pairs.append((t,fmean(d.buys for d in donors),fmean(d.buys-d.bought_after_claim for d in donors)))
    return dict(turns=len(pairs),games=len({t.game for t,_,_ in pairs}),
                far=fmean(t.buys for t,_,_ in pairs) if pairs else None,
                close=fmean(v for _,v,_ in pairs) if pairs else None,
                close_no_post_claim=fmean(v for _,_,v in pairs) if pairs else None)


def report(data):
    out = {}
    for label,rows in data.items():
        available = [t for t in rows if t.stock]
        cuts = {'all':available,'wins':[t for t in available if t.won],
                'losses':[t for t in available if not t.won],
                'opening':[t for t in available if t.n<=6],
                'middle':[t for t in available if 7<=t.n<=12],
                'late':[t for t in available if t.n>=13]}
        result = dict(full=totals(rows),stock_empty=len(rows)-len(available),
                      turn_matched=contrast(available),hand_matched=contrast(available,True),
                      supported=contrast(available,True,4))
        for name,subset in cuts.items():
            result[name] = {'total':totals(subset),**{k:totals([t for t in subset if t.state==k]) for k in RACES}}
        out[label] = result
    return out


if __name__=='__main__':
    print(json.dumps(report(collect()), indent=2))
