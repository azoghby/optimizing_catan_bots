"""Recheck selected held-out decisions with fresh worlds and print the seat's own evidence."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from importlib import import_module
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import numpy as np
from catanatron.game import is_valid_action
from catanatron.models.enums import Action, ActionType as T, RESOURCES
from catanatron.serialization import action_record_from_json, action_to_json
from catanatron.state_functions import get_player_freqdeck
from .eval_fit_midgame import validation_board
from .eval_midgame_corpus import Board, read_trace, stable_seed, start_game
from experiments.midgame_world import branch_wins
from bots.midgame_policy import options
from versions import export_policy


def recheck(task):
    position, actions, seed = task
    return branch_wins(position, actions, seed, policy_cls=import_module('example_v16.player').BotPlayer)


def at_move(board, cache, move):
    doc = read_trace(board, cache)
    position = start_game(board, doc)
    for payload in doc['records']:
        if len(position.state.action_records) + 1 == move:
            return position
        record = action_record_from_json(payload)
        position.execute(record.action, action_record=record, validate_action=False)
    raise ValueError(f'Unknown move {move}')


def outcomes(pool, position, moves, seeds):
    return np.array(list(pool.map(recheck, ((position, moves, s) for s in seeds), chunksize=4)))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('labels', type=Path, nargs='?')
    p.add_argument('--board', '--saved-game', dest='board', help='game ID or simulation key in the trace cache')
    p.add_argument('--move', type=int)
    p.add_argument('--offer', nargs=10, type=int, metavar='N',
                   help='also test a specific offer: five give counts then five get counts in resource order')
    p.add_argument('--cache', type=Path, required=True)
    p.add_argument('--only-kind', help='compare the baseline with this one other action family in a saved game')
    p.add_argument('--offset', type=int, default=0, help='skip this many samples for an independent repeat')
    p.add_argument('--worlds', type=int, default=64)
    p.add_argument('--workers', type=int, default=6)
    args = p.parse_args()
    if min(args.worlds, args.workers) < 1:
        p.error('worlds and workers must be positive')
    with TemporaryDirectory() as directory:
        export_policy(directory, 'v_16', 'example_v16')
        sys.path.insert(0, directory)
        with ProcessPoolExecutor(args.workers) as pool:
            if args.board:
                if args.move is None:
                    p.error('--board requires --move')
                source, _, seed = args.board.rpartition('-')
                if source in ('v_15', 'v_7', 'mixed') and seed.isdecimal():
                    board = Board(args.board, int(seed), source)
                else:
                    board = Board(args.board, 0, 'local', database='local')
                pos = at_move(board, args.cache, args.move)
                actor = pos.state.current_player()
                choices = options(pos, actor.decide(pos, pos.playable_actions))
                if not choices:
                    p.error('no eligible midgame choices on this move')
                moves = [a for a, _ in choices]
                if args.offer:
                    action = Action(actor.color, T.OFFER_TRADE, tuple(args.offer))
                    if not is_valid_action(pos.playable_actions, pos.state, action):
                        p.error('the acting seat cannot make these terms in this position')
                    for rec in reversed(pos.state.action_records):
                        if rec.action.action_type == T.END_TURN:
                            break
                        if rec.action.color == actor.color and rec.action.action_type == T.OFFER_TRADE:
                            p.error('this seat already offered this turn')
                    if action not in moves:
                        moves.append(action)
                if args.only_kind:
                    moves = [moves[0]] + [a for a in moves[1:] if a.action_type.name == args.only_kind]
                    if len(moves) < 2:
                        p.error('requested alternative family unavailable')
                seeds = [stable_seed('saved-recheck', board.key, args.move, args.offset + i)
                         for i in range(args.worlds)]
                results = outcomes(pool, pos, moves, seeds)
                for i, a in enumerate(moves):
                    delta = results[:, i] - results[:, 0]
                    print(action_to_json(a), int(results[:, i].sum()), '/', args.worlds,
                          'wins; baseline only / alternative only', int(sum(delta < 0)), int(sum(delta > 0)))
                return
            if args.offer:
                p.error('--offer requires --board and --move')
            if not args.labels:
                p.error('provide labels or --saved-game and --move')
            from bots.midgame_weights import MARGIN, WEIGHTS
            validation = [r for line in args.labels.read_text().splitlines() if (r := json.loads(line))
                          and validation_board(r['seed']) and r['source'] in ('v_7', 'v_15', 'mixed')]
            families = set()
            # Select by available choices and predicted override only. Ignore rollout labels.
            for row in sorted(validation, key=lambda r: stable_seed('example', r['board'], r['move'])):
                opts = row['options']
                scores = [np.dot(WEIGHTS, o['features']) for o in opts]
                best = int(np.argmax(scores))
                pair = (opts[0]['kind'], opts[best]['kind'])
                if scores[best] <= scores[0] + MARGIN or pair in families:
                    continue
                board = Board(row['board'], row['seed'], row['source'])
                position = at_move(board, args.cache, row['move'])
                actor = position.state.current_player()
                candidates = options(position, actor.decide(position, position.playable_actions))
                assert [action_to_json(a) for a, _ in candidates] == [o['action'] for o in opts]
                moves = [candidates[i][0] for i in (0, best)]
                seeds = [stable_seed('independent-recheck', board.key, row['move'], args.offset + i) for i in range(args.worlds)]
                results = outcomes(pool, position, moves, seeds)
                delta = results[:, 1] - results[:, 0]
                hand = dict(zip(RESOURCES, get_player_freqdeck(position.state, actor.color)))
                print(board.key, 'move', row['move'], actor.color.name, 'own points', row['points'],
                      'own hand', hand, flush=True)
                print([action_to_json(a) for a in moves], 'wins', results.sum(axis=0).tolist(),
                      'of', len(results), 'only baseline/only learned', int(sum(delta < 0)),
                      int(sum(delta > 0)), flush=True)
                families.add(pair)
                if len(families) == 3:
                    break


if __name__ == '__main__':
    main()
