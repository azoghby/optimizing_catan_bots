"""Historical city affordability, production and timing audit. No policy override."""
from collections import Counter, defaultdict
from statistics import mean

from catanatron.models.actions import generate_playable_actions
from catanatron.models.enums import Action, ActionPrompt, ActionType as T

from bots.endgame import rates
from .goal_v3yield_site import best, site, substitute
from bots.land_strategy import CITY, DEVELOPMENT, ROAD_SETTLEMENT
from bots.v23 import shortage
from .goal_v3expand import Frozen, expand
from .goal_v3open import draft_scores
from .goal_v3path import candidates
from .hexbridge.position import color, cube, xyz, bundle
from .r_valuelearn import DATA, Ledger
from .v2stress import BASE, read_trace


def gross(tiles, blocked, future, until=16):
    """Replay-only label for marginal gross cards with historical robber movement."""
    total = rolls = 0
    if until == 0:
        return 0
    for event in future:
        if event['type'] in ('knightPlayed', 'robberMoved'):
            blocked = cube(event['hex'])
        if event['type'] == 'diceRolled':
            total += sum(n == event['die1'] + event['die2'] and pos != blocked for pos, n, _ in tiles)
            rolls += 1
            if rolls == until:
                return total
    return None


def basket(board, hero, upgrade, hand, future):
    """Labels for a four-round static-board income basket after a direct upgrade."""
    prices = rates(board, hero)
    held = [h - c for h, c in zip(hand, CITY)]
    blocked = board.robber_coordinate
    payouts = Counter()
    for node, (owner, piece) in board.buildings.items():
        if owner == hero:
            for tile in site(board, hero, node).tiles:
                payouts[tile] += 1 + int(piece == 'CITY') + int(node == upgrade.node)
    rolls = 0
    for e in future:
        if e['type'] in ('knightPlayed', 'robberMoved'):
            blocked = cube(e['hex'])
        if e['type'] == 'diceRolled':
            rolls += 1
            for (pos, n, r), count in payouts.items():
                if pos != blocked and n == e['die1'] + e['die2']:
                    held[r] += count
            if rolls == 16:
                return tuple(int(not shortage(held, cost, prices, (19,)*5))
                             for cost in (CITY, ROAD_SETTLEMENT, tuple(2*x for x in DEVELOPMENT)))


def wait(frames, start, actions):
    """Own build windows from the prompt, including later moves in the same turn."""
    begin = frames[start]['state']['turnNumber']
    for i in range(start, len(frames)):
        if frames[i]['results']['sites']['move']['type'] in actions:
            return (frames[i]['state']['turnNumber'] - begin) // 4
    return None


def complete(hand):
    return hand['wheat'] >= 2 and hand['ore'] >= 3


def transaction(events, actor):
    """First revealed exit from a city-funded hand, through the next own turn end."""
    for e in events:
        k = e['type']
        if e.get('player') == actor and k in ('cityBuilt', 'turnEnded', 'resourcesDiscarded',
                                                'devCardBought', 'settlementBuilt'):
            return k
        if k == 'resourceStolen' and e.get('target') == actor and e.get('resource') in ('ore', 'wheat'):
            return 'theft'
        if (k == 'monopolyPlayed' and e['resource'] in ('ore', 'wheat')
                and e['collected'].get(actor, 0)):
            return 'monopoly'
        if k in ('tradeExecuted', 'bankTradeExecuted') and actor in (e.get('player'), e.get('partner')):
            pay = e['offering'] if e['player'] == actor else e['requesting']
            if pay.get('ore') or pay.get('wheat'):
                return 'sold inputs'
    return 'censored'


def conversion(events, actor):
    for e in events:
        if e.get('player') == actor:
            if e['type'] == 'cityBuilt':
                return 'city'
            if e['type'] == 'turnEnded':
                return 'miss'
    return 'censored'


def draft(view, frame, prefix):
    g = view.geometry.project(frame['state'], frame['hero'], prefix)
    h = color(frame['hero'])
    actions = [Action(h, T.BUILD_SETTLEMENT, n) for n in g.state.board.board_buildable_ids]
    scores = list(draft_scores(g.state, h, actions))
    base = max(scores, key=lambda x: x[1])
    vertex = frame['results']['sites']['move']['vertex']
    if base[0].value != view.geometry.nodes[xyz(vertex)]:
        raise ValueError('draft reproduction')
    return base != max(scores, key=lambda x: x[1] - x[2])


def game(seed, counts, rows):
    board, frames, summary = read_trace(DATA / f'v2stress/{seed}.jsonl.gz')
    name = frames[0]['hero']
    hero = color(name)
    view = Ledger(board, frames[0]['state']['turnOrder'], name)
    events = [e for frame in frames for e in frame['delta']]
    # The cached deltas end before the last recorded action. Use only its
    # confirmed type to close a trade observation, never as a policy input.
    terminal = frames[-1]['results']['sites']['move']['type']
    closing = {'buildCity': 'cityBuilt', 'endTurn': 'turnEnded'}
    outcomes = events
    if terminal in closing and summary['hero_moves'].get(terminal, 0) == 1 + sum(
            e['type'] == closing[terminal] and e.get('player') == name for e in events):
        outcomes = events + [dict(type=closing[terminal], player=name)]
    offset = 0
    first = True
    dual = True
    draws = 0
    built = False
    changed = False
    for i, frame in enumerate(frames):
        for e in frame['delta']:
            kind = e['type']
            offset += 1
            trade = (kind in ('bankTradeExecuted', 'tradeExecuted') and
                     name in (e.get('player'), e.get('partner')) and not complete(view.hand))
            view.apply(e)
            if trade and complete(view.hand):
                pieces = Counter(piece for c, piece in view.board.buildings.values() if c == hero)
                if pieces['CITY'] < 4 and pieces['SETTLEMENT']:
                    result = conversion(outcomes[offset:], name)
                    counts['trade', kind, result] += 1
                    if result == 'miss':
                        counts['miss', transaction(outcomes[offset:], name)] += 1
        state = frame['state']
        move = frame['results']['sites']['move']
        kind = move['type']
        if state['isSetupPhase']:
            if kind == 'placeInitialSettlement':
                changed |= draft(view, frame, events[:offset])
                counts['draft changes'] += int(changed and seed not in rows['draft'])
                if changed:
                    rows['draft'].add(seed)
            continue
        if (state['currentPlayer'] != name or not state['dice'] or state['trades']
                or state['pendingAction']):
            continue
        me = next(p for p in state['players'] if p['color'] == name)
        if Counter(me['hand']) != view.hand:
            raise ValueError('ledger mismatch')
        hand = bundle(view.hand)
        is_draw = kind == 'buyDevCard'
        if is_draw:
            draws += 1
        if is_draw and not built and draws <= 2:
            projected = view.geometry.project(state, name, events[:offset])
            st = projected.state
            st.current_prompt = ActionPrompt.PLAY_TURN
            menu = generate_playable_actions(st)
            hold = expand(st, hero, menu, float('inf'), draws)
            delay = wait(frames, i, ('buildCity', 'buildSettlement'))
            rows['early'].append((seed, draws, bool(hold), delay, changed))
        if kind in ('buildCity', 'buildSettlement'):
            built = True
        if not complete(view.hand):
            continue
        buildings = [n for n, (c, piece) in view.board.buildings.items()
                     if c == hero and piece == 'SETTLEMENT']
        if not buildings or sum(c == hero and p == 'CITY' for c, p in view.board.buildings.values()) >= 4:
            continue
        can_draw = hand[2] > 0 and state['devCardDeck']['remaining'] > 0
        if not (first or (can_draw and (dual or is_draw))):
            continue
        sites = [site(view.board, hero, n) for n in buildings]
        raw, port = best(sites, False), best(sites, True)
        future = events[offset:]
        blocked = view.board.robber_coordinate
        city = wait(frames, i, ('buildCity',))
        growth = wait(frames, i, ('buildCity', 'buildSettlement'))
        picked = (site(view.board, hero, view.geometry.nodes[xyz(move['vertex'])])
                  if kind == 'buildCity' else None)
        later = next((j for j in range(i + 1, len(frames))
                      if frames[j]['results']['sites']['move']['type'] in ('buildSettlement', 'buildCity')), None)
        next_build = ((frames[later]['state']['turnNumber'] - state['turnNumber']) // 4
                      if later is not None else None)
        measure = dict(seed=seed, turn=state['turnNumber'], action=kind, changed=changed, city=city,
                       growth=growth, raw=raw, port=port, picked=picked, next_build=next_build,
                       realized=gross(picked.tiles, blocked, future) if picked else None, gross=gross(raw.tiles, blocked, future),
                       alternate=gross(port.tiles, blocked, future), can_draw=can_draw)
        if first and picked:
            measure['basket'] = basket(view.board, hero, picked, hand, future)
            measure['raw_basket'] = basket(view.board, hero, raw, hand, future)
            measure['premium'] = raw.pips - picked.pips
            measure['switch'] = False
            if raw.pips >= picked.pips + 2:
                projected = view.geometry.project(state, name, events[:offset])
                st = projected.state
                st.current_prompt = ActionPrompt.PLAY_TURN
                projected.playable_actions = generate_playable_actions(st)
                frozen = Frozen(hero)
                frozen.budget = 0
                frozen.observe_openhex(projected, events[:offset])
                base = frozen.decide(projected, projected.playable_actions)
                counts['premium', base == Action(hero, T.BUILD_CITY, picked.node)] += 1
                trial = substitute(st, hero, projected.playable_actions, base)
                if trial != base:
                    if trial != Action(hero, T.BUILD_CITY, raw.node):
                        raise ValueError('alternate target mismatch')
                    measure['switch'] = True
        if first:
            rows['first'].append(measure)
            first = False
        if can_draw and dual:
            rows['dual'].append(measure)
            dual = False
        if not is_draw:
            continue
        g = view.geometry.project(state, name, events[:offset])
        g.state.current_prompt = ActionPrompt.PLAY_TURN
        g.playable_actions = actions = generate_playable_actions(g.state)
        draw = next(a for a in actions if a.action_type == T.BUY_DEVELOPMENT_CARD)
        if not any(a.action_type == T.BUILD_CITY for a in actions):
            raise ValueError('expected city')
        frozen = Frozen(hero)
        frozen.budget = 0
        frozen.observe_openhex(g, events[:offset])
        base = frozen.decide(g, actions)
        path = candidates(g.state, hero, actions, draw)
        rows['draw'].append(dict(measure, frozen=base == draw, path=bool(path), held=hand,
                                 lost=gross(raw.tiles, blocked, future, min(16, 4*city) if city is not None else 16),
                                 both=all(h >= c+d for h, c, d in zip(hand, CITY, DEVELOPMENT))))


def run(count):
    counts, rows = Counter(), defaultdict(list)
    rows['draft'] = set()
    for seed in range(BASE, BASE + count):
        game(seed, counts, rows)
    print(counts, rows['draft'])
    for d in (1, 2):
        for changed in (True, False):
            subset = [(seed, delay) for seed, num, hold, delay, _ in rows['early']
                      if d == num and hold == changed]
            print(d, changed, len(subset), Counter(min(delay, 5) if delay is not None else None
                                                   for _, delay in subset),
                  'draft overlap', len(set(s for s, _ in subset) & rows['draft']))
    for which in ('first', 'dual', 'draw'):
        sub = rows[which]
        if not sub:
            continue
        print(which, len(sub), 'boards', len({r['seed'] for r in sub}), Counter(r['action'] for r in sub),
              'city delays', Counter(min(5, r['city']) if r['city'] is not None else None for r in sub))
        uncensored = [r for r in sub if r['gross'] is not None]
        for label in ('buildCity', 'buyDevCard', 'other'):
            cohort = [r for r in sub if (r['action'] if r['action'] in ('buildCity', 'buyDevCard') else 'other') == label]
            if cohort:
                print(label, 'next build', Counter(min(r['next_build'],5) if r['next_build'] is not None else None for r in cohort))
        picked = [r for r in uncensored if r['picked']]
        if picked:
            print('picked', len(picked), 'sum expected', sum(r['picked'].pips*16/36 for r in picked),
                  'sum gross',sum(r['realized'] for r in picked), 'same raw',sum(r['picked']==r['raw'] for r in picked),
                  'raw alternative',sum(r['gross'] for r in picked))
        if not uncensored:
            print('no full windows')
            continue
        print('with 16 rolls', len(uncensored), 'expected', mean(r['raw'].pips*16/36 for r in uncensored),
              'actual', mean(r['gross'] for r in uncensored))
        flips = [r for r in uncensored if r['raw'] != r['port']]
        print('port flips', len(flips), sum(r['gross'] for r in flips), sum(r['alternate'] for r in flips))
    flips = [r for r in rows['first'] if r.get('switch')]
    held = {seed for seed, _, hold, _, _ in rows['early'] if hold}
    print('trial boards', len(flips), 'draft/', len(rows['draft'] & {r['seed'] for r in flips}),
          'hold/', len(held & {r['seed'] for r in flips}))
    for gap in (0, 1, 2, 3, 'trial'):
        subset = [r for r in rows['first'] if r['picked'] and r['raw'] != r['picked']
                  and (r['switch'] if gap == 'trial' else r['premium'] >= gap) and r['basket'] is not None]
        print('gap', gap, len(subset), 'paired gross', sum(r['realized'] for r in subset),
              sum(r['gross'] for r in subset), 'basket vs raw', *[
                  [sum(r[policy][k] for r in subset) for k in range(3)]
                  for policy in ('basket', 'raw_basket')],
              'tradeoffs', sum(r['picked'].export > r['raw'].export for r in subset))
        if gap == 'trial':
            print('higher equal lower', Counter((r['gross'] > r['realized']) - (r['gross'] < r['realized']) for r in subset))
            print('next upgrade', Counter(None if r['next_build'] is None else min(r['next_build'], 5) for r in subset))
        if gap == 2:
            for r in subset:
                print('premium', r['seed'], r['picked'].pips, r['raw'].pips,
                      r['realized'], r['gross'], r['basket'], r['raw_basket'])
    for r in rows['draw']:
        print(r['seed'],r['turn'],r['held'],r['raw'].pips,r['port'].export,r['city'],r['growth'],
              r['gross'],r['lost'],r['frozen'],r['path'],r['both'])


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--count', type=int, default=200, choices=range(1,201))
    run(parser.parse_args().count)
