"""First and second direct draws on the archived Sites and ranked V2.2 paths."""
from collections import Counter
from time import monotonic

from catanatron.models.actions import generate_playable_actions
from catanatron.models.enums import ActionPrompt, ActionType as T
from catanatron.state_functions import get_player_freqdeck
from .goal_v2growth import growth
from .goal_v3expand import Frozen, expand
from .goal_v3plan_audit import games
from .hexbridge.position import Geometry, color
from .r_position import _restore
from .r_valuelearn import DATA
from .v2stress import BASE, read_trace


def ranked():
    from .hexbridge import local
    for idx, doc in games():
        actor = next(p['color'] for p in doc['players'] if p['name'] == 'AuctionV22')
        purchase = 0
        for i, e in enumerate(doc['events']):
            if e['type'] == 'diceRolled':
                dice = e
            if e.get('player') != actor:
                continue
            if e['type'] in ('settlementBuilt', 'cityBuilt'):
                break
            if e['type'] == 'devCardBought':
                prefix = doc['events'][:i]
                state = _restore(doc, prefix, dice)
                d = local.convert_state_field_names(local.filter_state_for_player(local.to_json(state), actor))
                # _restore reconstructs the deck and held cards, but omits
                # fresh-card cooldown. Recover our own from this turn only.
                fresh = Counter()
                for event in reversed(prefix):
                    if event['type'] == 'turnEnded':
                        break
                    if event['type'] == 'devCardBought' and event['player'] == actor:
                        fresh[event['card']] += 1
                me = next(p for p in d['players'] if p['color'] == actor)
                me['devCardsBoughtThisTurn'] = dict(fresh)
                history = [local.convert_event_field_names(local.filter_event_for_player(v, actor))
                           for v in prefix]
                purchase += 1
                yield purchase, idx, Geometry(d['board']).project(d, actor, history), color(actor), list(history)
                if purchase == 2:
                    break


def stress(count):
    for seed in range(BASE, BASE + count):
        board, frames, _ = read_trace(DATA / f'v2stress/{seed}.jsonl.gz')
        history = []
        purchase = 0
        for frame in frames:
            history.extend(frame['delta'])
            actor, d = frame['hero'], frame['state']
            kind = frame['results']['sites']['move']['type']
            if d['isSetupPhase']:
                continue
            if kind in ('buildCity', 'buildSettlement'):
                break
            if kind == 'buyDevCard':
                if d['currentPlayer'] != actor or not d['dice'] or d['trades'] or d['pendingAction']:
                    raise ValueError('unexpected purchase')
                purchase += 1
                yield purchase, seed, Geometry(board).project(d, actor, history), color(actor), list(history)
                if purchase == 2:
                    break


def audit(rows, purchase):
    changes, elapsed = Counter(), []
    for idx, game, hero, history in rows:
        state = game.state
        state.current_prompt = ActionPrompt.PLAY_TURN
        game.playable_actions = actions = generate_playable_actions(state)
        draw = next(a for a in actions if a.action_type == T.BUY_DEVELOPMENT_CARD)
        before = monotonic()
        option = expand(state, hero, actions, float('inf'), purchase)
        elapsed.append((monotonic() - before) * 1000)
        strict = expand(state, hero, actions, float('inf'), purchase, trade_weight=0)
        changes['no swap'] += strict is not None
        changes['only with swap'] += option is not None and strict is None
        old = growth(game, actions, draw, None, 0)
        baseline = Frozen(hero)
        baseline.budget = 0
        baseline.observe_openhex(game, history)
        original = baseline.decide(game, actions)
        changes['probes'] += 1
        changes['draw reproduced'] += original == draw
        changes['old changed'] += old != draw
        if option:
            if option.action not in actions:
                raise ValueError('illegal recommendation')
            changes[option.action.action_type.name] += 1
            changes['incremental'] += old == draw
            changes['changes where frozen draws'] += original == draw
            print(idx, tuple(get_player_freqdeck(state, hero)), 'old', old.action_type.name,
                  'frozen', original.action_type.name, 'trial', option)
    print(changes)
    elapsed.sort()
    if elapsed:
        print('ms p50 / 95 / 99 / max', [round(elapsed[int(q * (len(elapsed)-1))], 3)
                                          for q in (.5, .95, .99, 1.)])


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--count', type=int, default=200)
    args = parser.parse_args()
    if not 0 <= args.count <= 200:
        parser.error('count must be between zero and 200')
    for source in (ranked(), stress(args.count)):
        samples = list(source)
        for purchase in (1, 2):
            print('Purchase', purchase)
            audit([r[1:] for r in samples if r[0] == purchase], purchase)
