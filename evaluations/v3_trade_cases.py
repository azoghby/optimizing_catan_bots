"""Profile only verified first trade disagreements. No future play or raw hand exports."""
from collections import Counter
from pathlib import Path

from catanatron import state_functions as sf
from catanatron.models.enums import Action, ActionType as T, RESOURCES

from bots.endgame import rates
from bots.player import unseen_development
from bots.land_strategy import DEVELOPMENT
from bots.v23 import exchange, shortage
from .goal_auctionv22 import Candidate as Frozen
from .goal_v2threat import added_risk, deals, playable_count, posterior
from .goal_v3trade import margin, projects
from .hexbridge.position import Geometry, color, bundle
from .v3_restore import Archive

PANEL = Path('.local/v3/panel1/v3trade')
BUILD = {'city', 'settle', 'extend and settle', 'road award'}
DRAW = {'draw', 'army draw'}


def terms(root):
    """Hero pays first. For a counter, the offered price differs from the original."""
    m = root.moves[0]
    who = root.hero
    quotes = {t['tradeId']: t for t in root.view['trades']}
    if m['type'] == 'proposeTrade' and m.get('counterTo') in quotes:
        return ('off counter', root.view['nextTradeId'], root.view['currentPlayer'],
                bundle(m['offering']), bundle(m['requesting']))
    q = quotes[m['tradeId']]
    give, take = bundle(q['offering']), bundle(q['requesting'])
    if m['type'] == 'acceptTrade' and q['proposer'] != who:
        return 'off accept', m['tradeId'], q['proposer'], take, give
    if m['type'] == 'confirmTrade':
        if q.get('counterTo') is not None:
            return 'own counter', m['tradeId'], q['proposer'], take, give
        return 'own original', m['tradeId'], m['partner'], give, take
    raise ValueError('not a baseline trade')


def available(options, cards, prices, bank):
    return {p.kind for p in options if not shortage(cards, p.cost, prices, bank)}


def assess(root):
    """Only the seat's saved filtered prompt and evidence posterior reach this step."""
    channel, tid, buyer, give, take = terms(root)
    game = Geometry(root.board).project(root.view, root.hero, root.events)
    s, hero, rival = game.state, color(root.hero), color(buyer)
    player = Frozen(hero)
    player.observe_openhex(game, root.events)
    memory = player._hand_memory
    if channel.startswith('own'):
        move = Action(hero, T.CONFIRM_TRADE, give + take + (rival,))
    else:
        move = Action(hero, T.COUNTER_TRADE if channel == 'off counter' else T.ACCEPT_TRADE, take + give)
    score = margin(game, move, memory)
    if not score or score <= 0:
        raise ValueError('trade margin did not reproduce')
    pool = unseen_development(s, hero)
    vp = sf.get_visible_victory_points(s, rival)
    held = sf.player_num_dev_cards(s, rival)
    composition = deals(pool, held, playable_count(s, rival, held), 10-vp, memory.knights.odds[rival])
    near = sum(weight for points, *_, weight in composition if vp + points >= 8)
    bank = tuple(s.resource_freqdeck)
    mine = tuple(projects(s, hero, pool))
    hand = tuple(sf.get_player_freqdeck(s, hero))
    price = rates(s.board, hero)
    bought = exchange(hand, give, take)
    before = available(mine, hand, price, bank)
    after = available(mine, bought, price, bank)
    two = tuple(2 * n for n in DEVELOPMENT)
    double = bool(len(s.development_listdeck) >= 2 and shortage(hand, two, price, bank)
                  and not shortage(bought, two, price, bank))
    worlds = posterior(game, hero, memory)[rival]
    feasible = [tuple(cards) for cards in worlds if all(h >= n for h, n in zip(cards, take))]
    if not feasible:
        raise ValueError('no supporting hands')
    options = tuple(projects(s, rival, pool))
    rates_r = rates(s.board, rival)
    gains = Counter()
    for cards, freq in Counter(feasible).items():
        old = available(options, cards, rates_r, bank)
        new = available(options, exchange(cards, take, give), rates_r, bank) - old
        for category, kinds in [('build', BUILD), ('draw', DRAW)]:
            if new & kinds:
                gains[category] += freq
        if new & (BUILD | DRAW):
            gains['any'] += freq
    return dict(channel=channel, tid=tid, buyer=buyer, vp=vp, held=held, near=near,
                offered=give, requested=take,
                risk=added_risk(game, move, memory), support=len(feasible)/len(worlds),
                rival_build=gains['build']/len(feasible), rival_draw=gains['draw']/len(feasible),
                rival_any=gains['any']/len(feasible),
                double=double, own_build=bool((after-before) & BUILD), own_draw=bool((after-before) & DRAW),
                own_first=bool(after & BUILD and not before & BUILD),
                own_ready=bool(before & BUILD), score=score)


def realized(row, root, game):
    """Look at public trace suffix only for labels, never rival inventories."""
    step = root.prompt
    trace = game['trace']
    turn = trace[step][0]
    for pos in range(step, len(trace)):
        t, actor, move = trace[pos]
        if turn != t:
            break
        if (move['type'] == 'confirmTrade' and move['tradeId'] == row['tid']
                and {actor, move.get('partner', row['buyer'] if actor == root.hero else root.hero)}
                == {root.hero, row['buyer']}):
            break
    else:
        return False, (), ()
    if turn != t:
        return False, (), ()
    purchases = {}
    for name in (root.hero, row['buyer']):
        buys = []
        for _, actor, m in trace[pos+1:]:
            if actor != name:
                continue
            if m['type'] == 'endTurn':
                break
            if m['type'] in ('buildCity', 'buildSettlement', 'buyDevCard', 'buildRoad'):
                buys.append(m['type'])
        purchases[name] = tuple(buys)
    return True, purchases[root.hero], purchases[row['buyer']]


def summarize(rows):
    out = Counter(n=len(rows))
    for r in rows:
        for res, n in zip(RESOURCES, r['offered']):
            out['offered ' + res] += n
        out['one for two'] += sum(r['offered']) == 1 and sum(r['requested']) == 2
        out['new two-draw hand'] += r['double']
        out['gain'] += r['delta'] > 0
        out['loss'] += r['delta'] < 0
        out['closed'] += r['closed']
        out['new own building'] += r['own_build']
        out['first own building'] += r['own_first']
        out['new own draw'] += r['own_draw']
        out['rival_build50'] += r['rival_build'] >= .5
        out['rival_draw50'] += r['rival_draw'] >= .5
        out['rival_unchanged'] += not r['rival_any']
        out['hidden_8'] += r['vp'] < 8 and r['near'] >= .25
        out['visible_8'] += r['vp'] >= 8
        out['finish_10pp'] += r['risk'] >= .10
        out['any_finish'] += r['risk'] > 0.
        out['low_support'] += r['support'] < .5
        for key in ('our', 'their'):
            out[key+' growth'] += bool(set(r[key]) & {'buildCity', 'buildSettlement'})
            out[key+' draw'] += 'buyDevCard' in r[key]
    return dict(out)


def run():
    source = Archive(PANEL)
    rows = []
    for seed, step in source.steps.items():
        try:
            root = source.decision(seed, step)
            result = assess(root)
            pair = source._pairs[seed]['games']
            closed, our, their = realized(result, root, pair['auctionv22'])
            delta = int(pair['v3trade']['winner'] == root.hero) - int(pair['auctionv22']['winner'] == root.hero)
            row = dict(result, seed=seed, delta=delta, closed=closed, our=our, their=their)
            rows.append(row)
            print(seed, row['channel'], int(closed), delta, row['vp'], row['held'],
                  *(round(row[k], 3) for k in ('near', 'risk', 'rival_build', 'rival_draw', 'support')),
                  row['own_build'], row['own_draw'], our, their)
        except ValueError as e:
            print(seed, 'rejected', type(e).__name__)
    print('all', summarize(rows))
    for channel in sorted({r['channel'] for r in rows}):
        print(channel, summarize([r for r in rows if r['channel'] == channel]))
    for label, sub in [('closed', [r for r in rows if r['closed']]),
                       ('gain', [r for r in rows if r['delta'] > 0]),
                       ('loss', [r for r in rows if r['delta'] < 0])]:
        print(label, summarize(sub))


if __name__ == '__main__':
    run()
