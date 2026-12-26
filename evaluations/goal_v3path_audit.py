"""Matched sampled continuations from archived purchases. Never execute full games."""
import argparse
from collections import Counter
from time import monotonic

from catanatron.models.actions import generate_playable_actions
from catanatron.models.enums import ActionPrompt, ActionType as T

from .goal_v3path import COST, Frozen, candidates, choose, compare, contrast, confirm
from .hexbridge.position import Geometry, color, xyz
from .r_valuelearn import DATA
from .v2stress import BASE, read_trace

PURCHASES = {'buildCity': T.BUILD_CITY, 'buildSettlement': T.BUILD_SETTLEMENT,
             'buyDevCard': T.BUY_DEVELOPMENT_CARD}


def observations(count):
    for seed in range(BASE, BASE + count):
        board, frames, _ = read_trace(DATA / f'v2stress/{seed}.jsonl.gz')
        geometry = Geometry(board)
        prefix = []
        for frame in frames:
            prefix.extend(frame['delta'])
            prior = frame['results']['sites']['move']
            kind = PURCHASES.get(prior['type'])
            if not kind:
                continue
            d, name = frame['state'], frame['hero']
            hero = color(name)
            if (d['currentPlayer'] != name or not d['dice'] or d['trades'] or d['pendingAction']):
                continue
            state = geometry.project(d, name, prefix).state
            state.current_prompt = ActionPrompt.PLAY_TURN
            actions = generate_playable_actions(state)
            node = geometry.nodes[xyz(prior['vertex'])] if 'vertex' in prior else None
            base = next(a for a in actions if a.action_type == kind and a.value == node)
            yield seed, state, hero, candidates(state, hero, actions, base)


def run(count):
    tallies, changes, markers = Counter(), Counter(), set()
    times, checks, confirmed = [], [], set()
    for seed, state, hero, actions in observations(count):
        tallies['purchases'] += 1
        if len(actions) < 2:
            continue
        tallies['compared'] += 1
        start = monotonic()
        rows = compare(state, hero, actions, start + .09)
        if rows is None:
            times.append(1000 * (monotonic() - start))
            tallies['fallback'] += 1
            continue
        tallies['paths'] += len(rows) * len(rows[0])
        tallies['finish'] += sum(o.points >= 10 for row in rows for o in row)
        new = choose(actions, rows)
        verified = confirm(state, hero, actions[0], new, start + .09)
        times.append(1000 * (monotonic() - start))
        if new == actions[0]:
            continue
        tallies['confirmed'] += verified != actions[0]
        if verified != actions[0]:
            confirmed.add(seed)
        tallies['over budget'] += times[-1] > 90
        markers.add(seed)
        selected = contrast(new, rows[0], rows[actions.index(new)])
        # No reselection. Freeze the chosen action, then switch random streams.
        independent = compare(state, hero, [actions[0], new], float('inf'), seed=614928, worlds=64)
        result = contrast(new, *independent)
        checks.append(result.gain)
        tallies['positive check'] += result.gain > 1e-12
        changes[actions[0].action_type.name, new.action_type.name] += 1
        if len(checks) <= 8:
            print('seed', seed, 'turn', state.num_turns, actions[0], 'to', new,
                  'gain', round(selected.gain, 4), 'check', round(result.gain, 4),
                  'SE', round(result.se, 4), 'confirmed', verified == new)
    print(tallies, changes, 'screened switches on', len(markers), 'boards of', count, 'confirmed boards', len(confirmed))
    if checks:
        print('same-state check mean', round(sum(checks)/len(checks), 5))
    if times:
        times.sort()
        print('ms p50 p95 p99 max', [round(times[int(q * (len(times)-1))], 3)
                                     for q in (.5, .95, .99, 1.)])


def examples():
    from statistics import mean
    from catanatron.state_functions import get_actual_victory_points, get_player_freqdeck
    from bots.endgame import rates

    for index, turn in ((127, 44), (54, 11)):
        board, frames, _ = read_trace(DATA / f'v2stress/{BASE+index}.jsonl.gz')
        geometry, history = Geometry(board), []
        for frame in frames:
            history.extend(frame['delta'])
            view, name = frame['state'], frame['hero']
            if (view['turnNumber'] != turn or
                    frame['results']['sites']['move']['type'] not in PURCHASES):
                continue
            game = geometry.project(view, name, history)
            hero, s = color(name), game.state
            s.current_prompt = ActionPrompt.PLAY_TURN
            game.playable_actions = generate_playable_actions(s)
            bot = Frozen(hero)
            bot.budget = 0
            bot.observe_openhex(game, history)
            original = bot.decide(game, game.playable_actions)
            menu = [a for a in game.playable_actions if a.action_type in COST]
            print('example', BASE+index, turn, original, get_actual_victory_points(s, hero),
                  get_player_freqdeck(s, hero), rates(s.board, hero))
            samples = compare(s, hero, menu, float('inf'), worlds=128, seed=671989)
            for move, row in zip(menu, samples, strict=True):
                print(move, round(mean(o.score for o in row), 3), sum(o.points >= 10 for o in row))
            break


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--count', type=int, default=200)
    parser.add_argument('--examples', action='store_true')
    args = parser.parse_args()
    if not 1 <= args.count <= 200:
        parser.error('--count must be between 1 and 200')
    if args.examples:
        examples()
    else:
        run(args.count)
