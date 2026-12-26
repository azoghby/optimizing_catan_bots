"""Check a complete V3 teacher ledger without fitting or playing continuations.

eligibility(folder) reads only the manifest and predecision roots.
validate(folder, rows=None) additionally reconciles every trial, label and report.
Both return {seed: first_only_eligible} for boards with a teacher prompt.
This checks internal consistency, not the authenticity of the original traces.
"""
import json
from math import isfinite
from pathlib import Path
import re

from catanatron.models.actions import generate_playable_actions
from catanatron.models.enums import ActionPrompt, ActionType

from .hexbridge.agent import connected
from .hexbridge.position import Geometry, color
from .v3_arena import FIELDS, grid
from .v3_branch import estimate
from .v3_integrity import COLORS, board_id, require
from .v3_loop import digest
from .v3_plan_forks import DRAW, END, KEYS, fork
from .v3_teacher import MOVES, PANELS


def _read(path):
    if not path.is_file():
        raise ValueError(f'Missing {path.name}')
    return json.loads(path.read_text())


def _hash(value, size=64):
    return isinstance(value, str) and re.fullmatch('[0-9a-f]{%d}' % size, value)


def _number(value):
    return type(value) in (float, int) and isfinite(value) and value >= 0


def _count(value):
    return type(value) is int and value >= 0


def _first(root):
    """Recompute both eligibility gates without invoking the incumbent or a clock."""
    hero, view, events = root['hero'], root['view'], root['events']
    owner = color(hero)
    game = Geometry(root['board']).project(view, hero, events)
    state = game.state
    state.current_prompt = ActionPrompt.PLAY_TURN
    board = state.board
    board.buildable_edges_cache[owner] = [
        e for e in board.buildable_edges(owner) if connected(board, owner, e)]
    actions = [a for a in generate_playable_actions(state)
               if a.action_type != ActionType.PLAY_YEAR_OF_PLENTY or len(a.value) == 2]
    game.playable_actions = actions
    kind = DRAW if root['inputs'][0] else END
    move = next((a for a in actions if a.action_type == kind), None)
    require(move is not None, 'Illegal incumbent')
    pair = fork(game, owner, actions, move, events)
    require(pair is not None and list(map(float, pair[1])) == root['inputs'], 'Feature mismatch')
    return fork(game, owner, actions, move, events, first_only=True) is not None


def _roots(folder):
    require(not any((folder/name).exists() for name in ('SOURCE_DRIFT', 'failures.jsonl')),
            'Quarantined teacher')
    cfg = _read(folder/'manifest.json')
    src = cfg['source']
    start, count = src['start'], src['count']
    require(PANELS.get(start) == (count, cfg['base']) and cfg['limit'] is None
            and cfg['keys'] == list(KEYS) and cfg['worlds'] in (4, 8, 16)
            and src['cached'] is True and src['policies'][0] == 'auctionv22'
            and src['fields'] == list(FIELDS) and _hash(cfg['trace_digest'])
            and all(_hash(c['revision'], 40) and _hash(c['digest']) for c in (cfg, src)),
            'Unregistered teacher source')
    keys = grid(start, count, src['fields'])
    require({p.name for p in (folder/'roots').glob('*.json')} ==
            {f'{seed}.json' for seed, _, _ in keys}, 'Incomplete teacher grid')
    prompts, flags = {}, {}
    for index, (seed, seat, field) in enumerate(keys):
        record = _read(folder/'roots'/f'{seed}.json')
        require(record.pop('checksum', None) == digest(record), 'Bad prompt checksum')
        root = record['root']
        if root is None:
            continue
        view, x = root['view'], root['inputs']
        require(_number(record['ms']) and root['index'] == index and _count(root['prompt'])
                and root['hero'] == view['currentPlayer'] == COLORS[seat]
                and view['turnOrder'] == list(COLORS) and not view['trades']
                and not view.get('pendingAction') and root['moves'] == list(MOVES)
                and digest(root['board']) == board_id(seed)
                and len(x) == len(KEYS) and x[0] in (0, 1)
                and all(type(v) in (float, int) and isfinite(v) for v in x),
                'Wrong board, seat or decision')
        flags[seed] = _first(root)
        prompts[seed] = (root, field, digest(root))
    require(_read(folder/'roots.json') == {str(s): h for s, (_, _, h) in prompts.items()},
            'Prompt selection mismatch')
    return cfg, prompts, flags


def eligibility(source):
    return _roots(Path(source))[2]


def _outcome(arm, root, move):
    monitors, hero = arm['monitors'], root['hero']
    require(arm['move'] == digest(move) and arm['winner'] in COLORS
            and _count(arm['won']) and arm['won'] == int(arm['winner'] == hero)
            and _count(arm['turns']) and arm['turns'] >= root['view']['turnNumber']
            and _count(arm['actions']) and arm['actions'] >= 2
            and _number(arm['hero_peak_ms']) and set(monitors) == set(COLORS)
            and all(_count(m['calls']) and _count(m['partial']) and m['partial'] <= m['calls']
                    and _count(m['under_two']) and _number(m['peak_ms']) for m in monitors.values())
            and arm['actions'] == 1 + sum(m['calls'] for m in monitors.values()),
            'Invalid outcome or timing ledger')
    return arm['won']


def validate(source, rows=None):
    """Optionally bind the caller's exact fitting rows to the checked labels."""
    folder = Path(source)
    cfg, prompts, flags = _roots(folder)
    worlds = cfg['worlds']
    require({p.name for p in folder.iterdir() if p.is_dir() and p.name.isdecimal()} ==
            {str(seed) for seed in prompts}, 'Unmatched continuation folders')
    checked = []
    for seed, (root, field, checksum) in prompts.items():
        directory = folder/str(seed)
        require({p.name for p in directory.glob('*.json')} ==
                {f'{i}.json' for i in range(worlds)}, 'Incomplete trial grid')
        pairs = []
        for i in range(worlds):
            trial = _read(directory/f'{i}.json')
            expected = field if i % 4 < 2 else 'pressure'
            require(trial['board'] == seed and trial['world'] == i and _count(trial['world'])
                    and trial['field'] == expected and trial['source'] == checksum
                    and trial['seed'] == cfg['base'] + 100*root['index'] + i,
                    'Incorrect trial binding')
            a, b = trial['results']
            require(_hash(a['world']) and a['world'] == b['world'], 'Unmatched hidden world')
            pairs.append([_outcome(arm, root, move) for arm, move in zip((a, b), MOVES)])
        checked.append(dict(board=seed, root=checksum, x=root['inputs'], results=pairs))
    require(digest(_read(folder/'labels.json')) == digest(checked)
            and (rows is None or digest(rows) == digest(checked)), 'Changed fitting rows')
    require(_read(folder/'report.json') == estimate(checked), 'Changed teacher report')
    return flags
