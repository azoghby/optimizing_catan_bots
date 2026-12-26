"""Public paired-price census and bounded filtered root checks. No game continuations.

    PYTHONHASHSEED=0 python -m evaluations.goal_v3surplus_audit [--prefixes]
"""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path

from .goal_v3price_audit import events
from .goal_v3surplus import spare, update
from .hexbridge.position import bundle, terms
from .v3_market_report import read
from .v3_panel import validate
from .v3_restore import _choose, _replay

CONTROLS = (Path('.local/v3/panel1/v3trade'), Path('.local/v3/trade256'))


def census(stream, actors, seats):
    """Classify each ask from its preceding public history only."""
    orders, floors = {}, defaultdict(Counter)
    first, prompts, closed = set(), {}, {}
    for e in stream:
        k, c, tid = e['type'], e.get('player'), e.get('tradeId')
        if k == 'turnEnded':
            first.clear()
        if k == 'tradeExecuted':
            closed[tid] = e['partner']
        if k == 'tradeProposed' and e.get('counterTo') is None and c in actors:
            initial = c not in first
            first.add(c)
            price = terms(e)
            ask = price[5:]
            if sum(price[:5]) == 1 and sum(ask) in (1,2):
                proven, surplus = set(), set()
                for s in seats:
                    if s == c:
                        continue
                    stock = bundle(floors[s])
                    if all(a>=b for a,b in zip(stock,ask)):
                        proven.add(s)
                    if spare(stock,ask):
                        surplus.add(s)
                level = 'spare' if surplus else 'covered' if proven else 'unknown'
                prompts[tid] = (initial, sum(ask), level, surplus)
        update(floors,e,orders)
    out = defaultdict(Counter)
    for tid, (initial, n, level, surplus) in prompts.items():
        for scope in (('all','first') if initial else ('all',)):
            r = out[f'{scope}/{n}/{level}']
            r['asked'] += 1
            r['direct'] += tid in closed
            r['spare_seller'] += closed.get(tid) in surplus
    return out


def public(seen):
    for folder, name in [('ladder/live22/replays','v22'), ('v3/elite','elite')]:
        for path in sorted((Path('.local')/folder).glob('*.json')):
            if path.stem in seen:
                continue
            doc = json.loads(path.read_text())
            if doc['gameId'] != path.stem or doc['status'] != 'completed':
                raise ValueError('Unexpected replay')
            if len(doc['players']) != 4 or any(e['type']=='playerLeft' for e in doc['events']):
                continue
            seen.add(path.stem)
            actors = [p['color'] for p in doc['players'] if name=='elite' or p['name']=='AuctionV22']
            if len(actors) != (4 if name=='elite' else 1):
                raise ValueError('Invalid seats')
            yield name, census(doc['events'],actors,doc['turnOrder'])


def inspect(game):
    """Bounded sample by scheduled board and turn, independent of outcome."""
    done, count = set(), Counter()
    for step, (turn, c, m) in enumerate(game['trace']):
        if turn > 40:
            break
        if (c != game['hero'] or turn in done or m['type'] != 'proposeTrade'
                or m.get('counterTo') is not None):
            continue
        done.add(turn)
        board, view, stream = _replay(game['seed'],game,step)
        old, new = [_choose(n,True,board,view,c,stream) for n in ('auctionv22','v3surplus')]
        if old != m:
            raise ValueError('Original first offer did not reproduce')
        count['verified'] += 1
        if new != old:
            if (new['type'] != 'proposeTrade' or new['offering'] != old['offering']
                    or sum(new['requesting'].values()) != 2):
                raise ValueError('Unexpected reprice')
            count['parity_upgrade' if sum(old['requesting'].values())==1 else 'premium_swap'] += 1
            print(game['seed'],turn,old,new,flush=True)
    return count


def analyze(prefixes=False):
    out = defaultdict(lambda:defaultdict(Counter))
    def add(name, stats):
        out[name]['games']['count'] += 1
        for key, values in stats.items():
            out[name][key].update(values)
    for name, stats in public(set()):
        add(name,stats)
    for path in CONTROLS:
        manifest, _, pairs = read(path)
        if (manifest['policies'] != ['auctionv22','v3trade'] or
                any((p/'SOURCE_DRIFT').exists() for p in (path,path.parent))):
            raise ValueError('Wrong comparison')
        for i,pair in enumerate(pairs):
            g = pair['games']['auctionv22']
            validate(g)
            stats = census(events(g['trace']),[g['hero']],g['market'])
            if prefixes and i < 6:
                stats['prefixes'] = inspect(g)
            add(path.name,stats)
        del pairs
    return out


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--prefixes',action='store_true')
    print(json.dumps(analyze(parser.parse_args().prefixes),indent=2,sort_keys=True))
