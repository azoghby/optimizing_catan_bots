"""Audit the three completed panel2 purchase ablations using paired public actions."""
from collections import Counter
from pathlib import Path
from random import Random

from .v3_panel import first_difference
from .v3_restore import _action, _preflight, digest, local

BASE = 'auctionv22'
ARMS = ('v3expand', 'v3expand2', 'v3patient')
ROOT = Path('.local/v3/panel2')


def comparisons():
    expected = {}
    for arm in ARMS:
        cfg, pairs = _preflight(ROOT / arm)
        if (cfg['start'] != 131005000 or cfg['count'] != 128
                or cfg['revision'] != 'fd50d73038ebca93364ba4784fd7def5a2e1f245'
                or cfg['policies'] != [BASE,arm]):
            raise ValueError('wrong panel')
        controls = {pair['key'][0]: pair['games'][BASE]['actions_sha256'] for pair in pairs}
        if expected and controls != expected:
            raise ValueError('inconsistent common control')
        expected = controls
        yield arm, pairs


def observed(game, cutoff):
    """Replay recorded actions only. Stop before any roll beyond the window."""
    seed = game['seed']
    state = local.GameState.new_game(local.GameConfig(),local.generate_standard_board(seed),
                                     list(local.PlayerColor))
    board = local.convert_state_field_names(local.to_json(state))['board']
    if digest(board) != game['board_id']:
        raise ValueError('wrong board')
    engine = local.OpenHexEngine(Random(seed))
    streams = {k: Random(f'{prefix}-{seed}') for k, prefix in
               [('rollDice', 'dice'), ('buyDevCard', 'deck'), ('stealFromPlayer', 'theft')]}
    other = Random(f'other-{seed}')
    for index,(turn,actor,move) in enumerate(game['trace']):
        if turn > cutoff:
            break
        if state.turn_number != turn or state.winner:
            raise ValueError('turn mismatch')
        engine.rng = streams.get(move['type'], other)
        result = engine.execute_action(state, _action(move, actor))
        if not result.success:
            raise ValueError('invalid recorded action')
        events = [local.convert_event_field_names(local.filter_event_for_player(
            local.to_json(e), game['hero'])) for e in result.events]
        yield index, board, state, events
        state = result.state


def timing(game, step):
    """Subsequent builds and purchases in table turns, including this prompt."""
    kinds = {'buildSettlement':'S','buildCity':'C','buyDevCard':'D','buildRoad':'R'}
    return [(t,kinds[m['type']]) for t,c,m in game['trace'][step:]
            if c == game['hero'] and m['type'] in kinds]


def result(game, step, start):
    h = game['hero']
    row = Counter()
    buys = timing(game,step)
    growth = [(t,k) for t,k in buys if k in ('S','C')]
    row['first'] = growth[0][0] if growth else None
    row['growth'] = sum(t <= start+16 for t,k in growth)
    row['draws'] = sum(t <= start+16 and k=='D' for t,k in buys)
    row['window'] = ' '.join(f'{k}{t}' for t,k in buys if t <= start+16)
    row['won'] = int(game['winner']==h)
    if game['turns'] <= start+16:
        raise ValueError('censored production window')
    for index, _, _, events in observed(game, start+16):
        if index < step:
            continue
        for event in events:
            c, kind = event.get('player'), event['type']
            if kind=='resourcesProduced':
                row['income'] += sum(event['production'].get(h,{}).values())
            if kind=='diceRolled':
                row['rolls'] += 1
            if kind=='tradeExecuted' and h in (c,event['partner']):
                row['deals'] += 1
                row['net'] += (1 if h==c else -1)*(sum(event['requesting'].values())-
                                                    sum(event['offering'].values()))
            if kind=='bankTradeExecuted' and c==h:
                row['fees'] += sum(event['offering'].values()) - sum(event['requesting'].values())
            if kind=='resourcesDiscarded' and c==h:
                row['discard'] += sum(event['resources'].values())
            if kind=='resourceStolen':
                row['steal'] += int(c==h)-int(event['target']==h)
            if kind=='monopolyPlayed':
                row['mono'] += (sum(event.get('collected',{}).values()) if c==h else
                                -event.get('collected',{}).get(h,0))
    if row['rolls']!=16:
        raise ValueError('window mismatch')
    return row


def finish_labels(game):
    """Outcome diagnostics only. Do not expose earlier or later card identities to a policy."""
    summary = Counter()
    for _, _, state, events in observed(game, game['turns']):
        for e in events:
            if e.get('player') != game['hero']:
                continue
            if e['type'] in ('cityBuilt','settlementBuilt','knightPlayed','devCardBought'):
                summary[e['type']] += 1
                summary['drawn_points'] += e.get('card') == 'victoryPoint'
            if e['type'] in ('longestRoadAwarded','largestArmyAwarded'):
                summary[e['type']] = state.turn_number
    return dict(summary)


def audit():
    cache = {}
    for arm, pairs in comparisons():
        totals = Counter()
        for pair in pairs:
            diff = first_difference(pair,[BASE,arm])
            if not diff:
                continue
            if (diff['control']['type']!='buyDevCard' or diff['trial']['type']!='endTurn'
                    or diff['player']!=diff['hero']):
                raise ValueError('unexpected intervention')
            step, turn = diff['step'], diff['turn']
            rows = []
            repeated = False
            for name in (BASE, arm):
                game = pair['games'][name]
                key = (game['seed'], game['actions_sha256'], step)
                if key not in cache:
                    cache[key] = result(game,step,turn)
                elif name == arm:
                    repeated = True
                rows.append(cache[key])
            left,right = rows
            totals['n'] += 1
            totals['repeated'] += repeated
            totals['earlier'] += right['first'] < left['first']
            totals['later'] += right['first'] > left['first']
            fields = ('won','growth','draws','income','net','deals','fees','discard','steal','mono')
            delta = {k:right[k]-left[k] for k in fields}
            totals.update(delta)
            if delta['won'] and not repeated:
                print('finish',pair['key'][0],*[finish_labels(pair['games'][n]) for n in (BASE,arm)])
            print(arm,pair['key'][0],turn, left['window'],'/',right['window'],delta)
        print(arm,dict(totals))


def purchase_roots():
    """First two recorded draw decisions before growth on original paths."""
    from .v3_restore import _replay
    from .hexbridge.position import Geometry, color
    from catanatron.models.actions import generate_playable_actions
    from catanatron.models.enums import ActionPrompt

    _, pairs = _preflight(ROOT/'v3expand')
    for pair in pairs:
        g = pair['games'][BASE]
        seat = g['hero']
        purchase = 0
        for index,(turn,actor,move) in enumerate(g['trace']):
            if actor != seat:
                continue
            if move['type'] in ('buildSettlement','buildCity'):
                break
            if move['type']!='buyDevCard':
                continue
            purchase += 1
            board,d,history = _replay(g['seed'],g,index)
            game = Geometry(board).project(d,seat,history)
            game.state.current_prompt = ActionPrompt.PLAY_TURN
            game.playable_actions = generate_playable_actions(game.state)
            yield g['seed'],turn,purchase,game,color(seat),history
            if purchase == 2:
                break


def exposure():
    from time import monotonic
    from .goal_v3territory import Candidate, Frozen, pause
    from catanatron.models.enums import ActionType as T
    import json
    changed = {arm: set(map(int,json.loads((ROOT/arm/'changes.json').read_text()))) for arm in ARMS}
    counts = Counter()
    times = []
    for seed,turn,purchase,game,hero,history in purchase_roots():
        if purchase != 1:
            continue
        counts['first_draws'] += 1
        begin = monotonic()
        choice = pause(game.state,hero,game.playable_actions,history,float('inf'))
        times.append((monotonic()-begin)*1000)
        if not choice:
            continue
        for cls, expected in ((Frozen,T.BUY_DEVELOPMENT_CARD),(Candidate,T.END_TURN)):
            bot = cls(hero)
            bot.budget = 0
            bot.observe_openhex(game,history)
            move = bot.decide(game,game.playable_actions)
            if move.action_type != expected or move not in game.playable_actions:
                raise ValueError('unreproduced action')
        counts['holds'] += 1
        for arm, prior in changed.items():
            counts[arm] += seed in prior
        print(seed,turn,round(choice.saving,3),round(choice.drawing,3))
    print(dict(counts),'ms', [round(sorted(times)[int((len(times)-1)*q)],2) for q in (.5,.95,1.)])


if __name__ == '__main__':
    audit()
    exposure()
