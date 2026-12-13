"""Replay port-funded city decisions when the actor could buy development immediately."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import csv
from functools import partial
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import numpy as np
from catanatron.models.enums import ActionType as T
from catanatron.serialization import action_record_from_json, action_to_json
from catanatron.state_functions import get_player_freqdeck
from bots.bank_city_candidate import BotPlayer as Candidate
from .eval_midgame_corpus import Board, read_trace, stable_seed, start_game
from .eval_midgame_examples import at_move
from experiments.midgame_world import branch_wins
from versions import export_policy


def eligible_rows(index, excluded):
    groups = {}
    with index.open() as stream:
        for row in csv.DictReader(stream):
            if row['board'] in excluded or row['source'] not in ('v_15', 'mixed', 'v_7'):
                continue
            kinds = {a[1] for a in json.loads(row['available_representatives'])}
            if ('MARITIME_TRADE' in kinds and 'BUY_DEVELOPMENT_CARD' in kinds
                    and 'BUILD_CITY' not in kinds and int(row['points']) < 9):
                board = Board(row['board'], int(row['seed']), row['source'])
                groups.setdefault(board, []).append(int(row['move']))
    return groups


def scan(item, cache):
    from bank_city_v17.player import BotPlayer
    board, moves = item
    targets = set(moves)
    doc = read_trace(board, cache)
    game = start_game(board, doc)
    old = {c: BotPlayer(c) for c in game.state.colors}
    new = {c: Candidate(c) for c in game.state.colors}
    rows = []
    for payload in doc['records']:
        move = len(game.state.action_records) + 1
        if move in targets:
            actor = game.state.current_color()
            previous = old[actor].decide(game, game.playable_actions)
            if previous.action_type == T.MARITIME_TRADE:
                proposed = new[actor].decide(game, game.playable_actions)
                if proposed != previous:
                    if proposed.action_type != T.BUY_DEVELOPMENT_CARD:
                        raise AssertionError('unexpected candidate action')
                    rows.append(dict(board=board.key, source=board.source, seed=board.seed, move=move,
                                     hand=list(get_player_freqdeck(game.state, actor)),
                                     previous=action_to_json(previous), candidate=action_to_json(proposed)))
            targets.remove(move)
            if not targets:
                break
        record = action_record_from_json(payload)
        game.execute(record.action, action_record=record, validate_action=False)
    return rows


def replay(row, cache, worlds, salt):
    from bank_city_v17.player import BotPlayer
    from catanatron.serialization import action_from_json
    board = Board(row['board'], row['seed'], row['source'])
    game = at_move(board, cache, row['move'])
    actions = [action_from_json(row[k]) for k in ('previous', 'candidate')]
    after_bank = game.copy()
    after_bank.execute(actions[0])
    followup = BotPlayer(after_bank.state.current_color()).decide(after_bank, after_bank.playable_actions)
    counts = [0, 0]
    for i in range(worlds):
        wins = branch_wins(game, actions, stable_seed(salt, board.key, row['move'], i), policy_cls=BotPlayer)
        counts = [a + b for a, b in zip(counts, wins)]
    return dict(row, following=action_to_json(followup), wins=counts, worlds=worlds)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('stage', choices=('scan', 'replay'))
    p.add_argument('--cache', type=Path, required=True)
    p.add_argument('--index', type=Path, help='decision CSV from eval_midgame_index')
    p.add_argument('--exclude-labels', type=Path, help='exclude entire boards from a previous study')
    p.add_argument('--positions', type=Path, required=True)
    p.add_argument('--output', type=Path)
    p.add_argument('--limit', type=int, default=64)
    p.add_argument('--worlds', type=int, default=16)
    p.add_argument('--workers', type=int, default=4)
    p.add_argument('--salt', default='bank-city-confirm')
    args = p.parse_args()
    with TemporaryDirectory() as directory:
        export_policy(directory, 'v_17', 'bank_city_v17')
        sys.path.insert(0, directory)
        excluded = set()
        if args.exclude_labels:
            excluded = {json.loads(line)['board'] for line in args.exclude_labels.open()}
        with ProcessPoolExecutor(args.workers) as pool:
            if args.stage == 'scan':
                if not args.index:
                    p.error('scan needs --index')
                groups = eligible_rows(args.index, excluded)
                print('Boards', len(groups), 'eligible positions', sum(map(len, groups.values())), flush=True)
                found = 0
                with args.positions.open('w') as f:
                    for rows in pool.map(partial(scan, cache=args.cache), groups.items(), chunksize=4):
                        for row in rows:
                            print(json.dumps(row), file=f)
                        found += len(rows)
                print('Changed positions', found)
                return
            if not args.output or min(args.limit, args.worlds) < 1:
                p.error('replay needs --output and positive counts')
            rows = sorted((json.loads(line) for line in args.positions.open()),
                          key=lambda r: stable_seed(args.salt, r['board'], r['move']))
            selected = {}
            for row in rows:
                if row['board'] in excluded:
                    continue
                selected.setdefault(row['board'], row)
            cases = list(selected.values())[:args.limit]
            if not cases:
                p.error('no changed positions')
            with args.output.open('w') as f:
                for r in pool.map(partial(replay, cache=args.cache, worlds=args.worlds, salt=args.salt), cases):
                    print(json.dumps(r), file=f, flush=True)
            result = np.array([json.loads(s)['wins'] for s in args.output.open()])
            diff = (result[:, 1] - result[:, 0]) / args.worlds
            sample = np.random.default_rng(5217).choice(diff, (5000, len(diff))).mean(axis=1)
            print(len(result), 'boards,', args.worlds, 'worlds per board; old/new wins', result.sum(axis=0))
            print('Gain and paired 95% board interval', diff.mean(), np.quantile(sample, [.025, .975]))


if __name__ == '__main__':
    main()
