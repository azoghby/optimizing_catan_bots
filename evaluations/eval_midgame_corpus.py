"""Inventory saved games, replay archived seeds, and label sampled midgame alternatives."""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from functools import partial
import gzip
from hashlib import blake2b
from importlib import import_module
import json
import os
from pathlib import Path
import random
import sqlite3
import sys
import time
from tempfile import TemporaryDirectory

from catanatron import Color, Game
from catanatron.models.enums import ActionType as T
from catanatron.models.player import Player
from catanatron.serialization import (
    action_record_from_json, action_record_to_json, action_to_json, state_from_json, state_to_json,
)
from versions import export_policy


@dataclass(frozen=True)
class Board:
    key: str
    seed: int
    source: str
    database: str = ""
    expected: str = ""
    skip_prefix: int = 0


def stable_seed(*parts):
    return int.from_bytes(blake2b('|'.join(map(str, parts)).encode(), digest_size=8).digest(), 'big')


# Seed blocks with retained, individual game rows at the time of the study.
# Three boards produced no archived row, so they are outside this manifest.
ARCHIVED_BLOCKS = (
    ('v_7', 183000, 800), ('v_15', 561000, 360), ('v_15', 562000, 240),
    ('mixed', 563000, 240), ('v_15', 564000, 320), ('mixed', 565000, 320),
    ('v_15', 571000, 160), ('v_15', 573000, 200),
)
NO_ARCHIVED_ROW = {564066, 565010, 565136}


def saved_prefix(base):
    """Recover a stored checkpoint's prefix only when it replays to the same position."""
    info = base['game']
    game = Game([Player(c) for c in Color], seed=info['seed'], vps_to_win=info['vps_to_win'],
                discard_limit=info['discard_limit'], friendly_robber=info['friendly_robber'])
    start = state_to_json(game)
    start['player_state'] = dict(start['player_state'])
    if start['map'] != base['map'] or start['colors'] != base['colors']:
        return None
    for item in base['action_records']:
        record = action_record_from_json(item)
        game.execute(record.action, validate_action=False, action_record=record)
    replayed = state_to_json(game)
    # Replay reuses recorded outcomes and therefore does not advance the live RNG.
    for key, value in base.items():
        if key not in ('game', 'random_state') and replayed.get(key) != value:
            return None
    start['game']['id'] = info['id']
    return start


def inventory(databases, archive):
    boards = []
    histories = defaultdict(list)
    for path in databases:
        with sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True) as db:
            for uuid, initial, final in db.execute(
                'SELECT uuid,base_state,head_state FROM games ORDER BY head_index DESC,uuid'
            ):
                base, head = json.loads(initial), json.loads(final)
                seed = base['game']['seed']
                skip = 0
                if saved_prefix(base) is not None:
                    records = head['action_records']
                    for old in histories[seed]:
                        common = next((i for i, (a,b) in enumerate(zip(records, old)) if a != b),
                                      min(len(records), len(old)))
                        skip = max(skip, common)
                    histories[seed].append(records)
                boards.append(Board(uuid, seed, path.name, str(path), skip_prefix=skip))
    seen = {}
    for path in sorted([*archive.glob('catan16-*.jsonl'), *archive.glob('coverage_v7.jsonl')]):
        version = 'v_7' if path.name == 'coverage_v7.jsonl' else 'mixed' if 'mixed' in path.name else 'v_15'
        with path.open() as f:
            for line in f:
                row = json.loads(line)
                if version == 'v_7':
                    seed = row[0]
                    # This archive identifies the winning seat by opening order.
                    expected = str(next((i for i, seat in enumerate(row[2]) if seat[2]), ''))
                else:
                    seed, expected = row['seed'], row['winner'] or ''
                key = f'{version}-{seed}'
                if key not in seen or expected:
                    seen[key] = Board(key, seed, version, expected=expected)
    for version, start, count in ARCHIVED_BLOCKS:
        for seed in range(start, start + count):
            if seed not in NO_ARCHIVED_ROW:
                key = f'{version}-{seed}'
                seen.setdefault(key, Board(key, seed, version))
    return boards + list(seen.values())


def trace_path(board, cache):
    return cache / (board.key + '.json.gz')


def save_trace(board, cache):
    path = trace_path(board, cache)
    if path.exists() and not board.database:
        return
    if board.database:
        with sqlite3.connect(Path(board.database).resolve().as_uri() + '?mode=ro', uri=True) as db:
            base, start, end = db.execute('SELECT base_state,base_index,head_index FROM games WHERE uuid=?',
                                         (board.key,)).fetchone()
            records = [json.loads(row[0]) for row in db.execute(
                'SELECT payload FROM game_actions WHERE uuid=? ORDER BY "index"', (board.key,))]
            if len(records) != end - start:
                raise ValueError(f'incomplete action log for {board.key}')
            has_marks = db.execute("SELECT 1 FROM sqlite_master WHERE name='practice_bookmarks'").fetchone()
            marks = [row[0] for row in db.execute(
                'SELECT move FROM practice_bookmarks WHERE game_id=?', (board.key,))] if has_marks else []
        base = json.loads(base)
        start = saved_prefix(base)
        if start is not None:
            records = base['action_records'] + records
            base = start
        doc = dict(base=base, records=records, marks=marks, matched=None, shared_prefix=board.skip_prefix)
    else:
        versions = [board.source] * 4 if board.source != 'mixed' else ['v_15', 'v_11'] * 2
        players = [import_module('archive_' + ver + '.player').BotPlayer(c) for c, ver in zip(Color, versions)]
        game = Game(players, seed=board.seed)
        base = state_to_json(game)
        base["player_state"] = dict(base["player_state"])
        winner = game.play()
        if not winner:
            raise RuntimeError(f'no winner on {board.key}')
        actual = str(game.state.colors.index(winner)) if board.source == 'v_7' else winner.name
        doc = dict(base=base, records=[action_record_to_json(r) for r in game.state.action_records],
                   marks=[], matched=actual == board.expected if board.expected else None)
    tmp = path.with_suffix('.tmp')
    with gzip.open(tmp, 'wt', compresslevel=1) as out:
        json.dump(doc, out, separators=(',', ':'))
    tmp.replace(path)


def read_trace(board, cache):
    with gzip.open(trace_path(board, cache), 'rt') as f:
        doc = json.load(f)
    return doc


def start_game(board, doc):
    from bots.player import BotPlayer
    if not board.database:
        return Game([BotPlayer(c) for c in Color], seed=board.seed)
    return state_from_json(doc['base'], [BotPlayer(Color[name]) for name in doc['base']['colors']])


def census_path(board, cache):
    return cache / (board.key + '.v2.choices.gz')


def scan_board(board, cache):
    from catanatron.state_functions import get_actual_victory_points
    from bots.card_memory import COST
    from bots.midgame_policy import options

    path = census_path(board, cache)
    if path.exists() and path.stat().st_mtime_ns >= trace_path(board, cache).stat().st_mtime_ns:
        return
    doc = read_trace(board, cache)
    game = start_game(board, doc)
    marks = set(doc['marks'])
    choices = []
    for payload in doc['records']:
        record = action_record_from_json(payload)
        actor = game.state.current_player()
        legal = game.playable_actions
        kinds = {a.action_type for a in legal}
        unique = len(game.state.action_records) >= board.skip_prefix
        if (unique and T.END_TURN in kinds and kinds.intersection(COST)
                and 3 <= get_actual_victory_points(game.state, actor.color) <= 8):
            baseline = actor.decide(game, legal)
            alternatives = options(game, baseline)
            if len(alternatives) > 1:
                move = len(game.state.action_records) + 1
                recorded = record.action
                if recorded.action_type == T.BUY_DEVELOPMENT_CARD:
                    recorded = recorded._replace(value=None)
                choices.append(dict(move=move, color=actor.color.name, recorded=action_to_json(recorded),
                                    baseline=action_to_json(baseline),
                                    alternatives=[action_to_json(a) for a, _ in alternatives],
                                    bookmarked=move in marks, points=get_actual_victory_points(game.state, actor.color)))
        game.execute(record.action, validate_action=False, action_record=record)
    winner = game.winning_color()
    if not board.database:
        if winner is None:
            raise RuntimeError(f'archived log failed to replay to a winner for {board.key}')
        predicted = str(game.state.colors.index(winner)) if board.source == 'v_7' else winner.name
        if board.expected and predicted != board.expected:
            raise RuntimeError(f'archived winner disagrees with replay for {board.key}')
    result = dict(source=board.source, board=board.key, seed=board.seed, matched=doc['matched'],
                  winner=winner.name if winner else None,
                  records=len(doc['records']), shared_prefix=board.skip_prefix,
                  start=len(doc['base']['action_records']), bookmarks=sorted(marks),
                  choices=choices)
    tmp = path.with_suffix('.tmp')
    with gzip.open(tmp, 'wt', compresslevel=1) as out:
        json.dump(result, out, separators=(',', ':'))
    tmp.replace(path)


def label_targets(boards, n):
    # Equal representation across observed archived seed blocks, up to rounding.
    saved = [b for b in boards if b.database]
    groups = defaultdict(list)
    for b in boards:
        if not b.database:
            groups[(b.source, b.seed // 1000)].append(b)
    for g in groups.values():
        g.sort(key=lambda b: stable_seed('board', b.key))
    chosen = []
    while groups and len(chosen) < n:
        for key in sorted(groups):
            chosen.append(groups[key].pop())
            if not groups[key]:
                del groups[key]
            if len(chosen) >= n:
                break
    return saved + chosen


def label_board(board, cache, samples, extra, *, completed=frozenset()):
    from experiments.midgame_world import branch_wins
    from bots.midgame_policy import options

    with gzip.open(census_path(board, cache), 'rt') as f:
        census = json.load(f)
    if not census['choices']:
        return []
    if board.database:
        selected = census['choices']
    else:
        rng = random.Random(stable_seed('position', board.key))
        selected = [rng.choice(census['choices'])]
    targets = {r['move']: r for r in selected if (board.key, r['move']) not in completed}
    if not targets:
        return []
    doc = read_trace(board, cache)
    game = start_game(board, doc)
    rows = []
    for payload in doc['records']:
        move = len(game.state.action_records) + 1
        if move in targets:
            actor = game.state.current_player()
            baseline = actor.decide(game, game.playable_actions)
            choices = options(game, baseline)
            if [action_to_json(a) for a, _ in choices] != targets[move]['alternatives']:
                raise RuntimeError(f'census/replay mismatch at {board.key} move {move}')
            actions = [a for a, _ in choices]
            wins = [0] * len(choices)
            outcomes = []
            count = samples
            for i in range(samples + extra):
                if i == samples:
                    top = sorted(wins, reverse=True)
                    if top[0] - top[1] > max(1, samples // 4):
                        break
                    count += extra
                trial = branch_wins(game, actions, stable_seed('world', board.key, move, i))
                outcomes.append(trial)
                wins = [a+b for a,b in zip(wins, trial, strict=True)]
            rows.append(dict(board=board.key, seed=board.seed, source=board.source, **targets[move],
                             observed_winner=census.get('winner'),
                             options=[dict(action=action_to_json(a), kind=a.action_type.name,
                                           features=f, wins=w) for (a, f), w in zip(choices, wins)],
                             samples=count, paired=outcomes))
        if move == max(targets):
            break
        record = action_record_from_json(payload)
        game.execute(record.action, validate_action=False, action_record=record)
    return rows


def await_input(work, next_file, wait, board):
    path = next_file(board)
    deadline = time.monotonic() + wait
    while not path.exists():
        if time.monotonic() >= deadline:
            raise FileNotFoundError(path)
        time.sleep(.5)
    return work(board)


def verify_board(board, cache):
    """Check endpoints even when using an existing census from an earlier scan."""
    file = census_path(board, cache)
    with gzip.open(file, 'rt') as f:
        census = json.load(f)
    trace = read_trace(board, cache)
    game = start_game(board, trace)
    for payload in trace['records']:
        record = action_record_from_json(payload)
        game.execute(record.action, validate_action=False, action_record=record)
    winner = game.winning_color()
    if not board.database:
        if winner is None:
            raise RuntimeError(f'simulation replay failed to finish for {board.key}')
        observed = str(game.state.colors.index(winner)) if board.source == 'v_7' else winner.name
        if board.expected and observed != board.expected:
            raise RuntimeError(f'archive outcome mismatch during replay of {board.key}')
    else:
        with sqlite3.connect(Path(board.database).resolve().as_uri() + '?mode=ro', uri=True) as db:
            head = json.loads(db.execute('SELECT head_state FROM games WHERE uuid=?', (board.key,)).fetchone()[0])
        if len(head['action_records']) != len(game.state.action_records):
            raise ValueError(f'saved game advanced since trace was collected: {board.key}')
        replayed = state_to_json(game)
        # Normalize order-only representations by checking state through the engine.
        original = start_game(board, {'base': head})
        normalized = state_to_json(original)
        differing = [k for k in normalized if k not in ('game', 'random_state') and replayed[k] != normalized[k]]
        census['checkpoint_differences'] = differing
        if differing and census['choices']:
            raise ValueError(f'usable saved game {board.key} differs at head in {differing}')
        if differing:
            print(f'Saved replay {board.key} differs in {differing}; no eligible choices', flush=True)
            winner = original.winning_color()
    census['winner'] = winner.name if winner else None
    for row in census['choices']:
        if row['recorded'][1] == 'BUY_DEVELOPMENT_CARD':
            row['recorded'][2] = None
    tmp = file.with_suffix('.checked')
    with gzip.open(tmp, 'wt', compresslevel=1) as out:
        json.dump(census, out, separators=(',', ':'))
    tmp.replace(file)


def run_stage(args, boards):
    if args.stage == 'report':
        totals = Counter()
        kinds = Counter()
        for board in boards:
            with gzip.open(census_path(board, args.cache), 'rt') as f:
                census = json.load(f)
            rows = census['choices']
            totals.update(boards=1, saved=bool(board.database), actions=census['records'],
                          decisions=len(rows), bookmarks=len(census['bookmarks']),
                          agrees=sum(r['recorded'] == r['baseline'] for r in rows),
                          same_kind=sum(r['recorded'][1] == r['baseline'][1] for r in rows),
                          archived_winner_matched=census['matched'] is True,
                          archived_winner_differed=census['matched'] is False)
            kinds.update(a[1] for r in rows for a in r['alternatives'])
        print('Census', dict(totals))
        print('Representative actions', dict(kinds))
        return
    if args.stage == 'verify':
        work = partial(await_input, partial(verify_board, cache=args.cache),
                       partial(census_path, cache=args.cache), args.wait)
        with ProcessPoolExecutor(args.workers) as pool:
            for _ in pool.map(work, boards, chunksize=2):
                pass
        return
    if args.stage == 'scan':
        with ProcessPoolExecutor(args.workers) as pool:
            work = partial(await_input, partial(scan_board, cache=args.cache),
                           partial(trace_path, cache=args.cache), args.wait)
            for _ in pool.map(work, boards, chunksize=2):
                pass
        return
    if args.output is None:
        raise ValueError('--output required for labels')
    targets = label_targets(boards, args.label_boards)
    completed = set()
    if args.resume and args.output.exists():
        with args.output.open() as existing:
            for line in existing:
                row = json.loads(line)
                if row['samples'] not in (args.samples, args.samples + args.extra):
                    raise ValueError('prior labels use a different sample budget')
                completed.add((row['board'], row['move']))
    work = partial(label_board, cache=args.cache, samples=args.samples, extra=args.extra,
                   completed=frozenset(completed))
    from concurrent.futures import as_completed
    with ProcessPoolExecutor(args.workers) as pool, args.output.open('a' if args.resume else 'x') as out:
        targets.sort(key=lambda b: not census_path(b, args.cache).exists())
        guarded = partial(await_input, work, partial(census_path, cache=args.cache), args.wait)
        futures = [pool.submit(guarded, b) for b in targets]
        for future in as_completed(futures):
            for row in future.result():
                print(json.dumps(row, separators=(',', ':')), file=out, flush=True)

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--stage', choices=('trace', 'scan', 'label', 'verify', 'report'), default='trace')
    p.add_argument('--cache', type=Path, required=True, help='local-only directory for private game data')
    p.add_argument('--database', type=Path, action='append')
    p.add_argument('--board', help='process just this board key or saved game ID')
    p.add_argument('--archive', type=Path, default=Path('/tmp'))
    p.add_argument('--workers', type=int, default=6)
    p.add_argument('--wait', type=int, default=0, help='allow preceding concurrent stage time to publish each board')
    p.add_argument('--output', type=Path)
    p.add_argument('--resume', action='store_true', help='complete a partial label run with the same policy and settings')
    p.add_argument('--label-boards', type=int, default=256)
    p.add_argument('--samples', type=int, default=4)
    p.add_argument('--extra', type=int, default=4)
    args = p.parse_args()
    if os.environ.get('PYTHONHASHSEED') != '0':
        os.execve(sys.executable, sys.orig_argv, {**os.environ, 'PYTHONHASHSEED':'0'})
    args.cache.mkdir(parents=True, exist_ok=True)
    if min(args.workers, args.label_boards, args.samples) < 1 or args.extra < 0:
        p.error('counts must be positive (extra may be zero)')
    databases = args.database or [p for p in (Path('games.sqlite'), args.archive / 'winter-counter-smoke.sqlite')
                                  if p.exists()]
    boards = inventory(databases, args.archive)
    if args.board:
        boards = [b for b in boards if b.key == args.board]
        if not boards:
            p.error('unknown board key or saved game ID')
    print('Unique boards', dict(Counter(b.source for b in boards)), flush=True)
    if args.stage == 'trace':
        with TemporaryDirectory() as d:
            for v in ('v_7','v_11','v_15'):
                export_policy(d, v, 'archive_'+v)
            sys.path.insert(0, d)
            with ProcessPoolExecutor(args.workers) as pool:
                for _ in pool.map(partial(save_trace, cache=args.cache), boards, chunksize=4):
                    pass
        return
    run_stage(args, boards)


if __name__ == '__main__':
    main()
