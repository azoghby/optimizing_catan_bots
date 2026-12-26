"""Restore the first disagreement in a *completed* local arena or shared panel.

Only recorded prefix actions are executed. The two proposed root actions are
validated, never executed. CLI output excludes private state and action payloads.
"""
import argparse
from collections import Counter
from copy import deepcopy
from hashlib import sha256
from importlib import import_module
import json
import os
from pathlib import Path
from random import Random
import subprocess
from types import MappingProxyType

from catanatron.models.enums import RESOURCES
from openhex import DevCard

from . import v3_changes, v3_market_report, v3_panel
from .hexbridge import local
from .r_actionlearn import Decision
from .r_convert_audit import filtered, restore
from .v3_memory import CachedSeat


def digest(obj):
    return sha256(json.dumps(obj, sort_keys=True).encode()).hexdigest()


def _actor(raw):
    order = sorted(raw['turnOrder'], key=lambda c: c == raw['currentPlayer'])
    return next((c for c in order if local.eligible(raw, c)), None)


def ordered(move):
    # Arena JSON sorts object keys. Recreate Seat.amounts insertion order
    # before the engine adds trade receipts to its theft sampling list.
    if move['type'] == 'proposeTrade':
        move = dict(move)
        for k in ('offering', 'requesting'):
            ordered = {r.lower(): move[k][r.lower()] for r in RESOURCES if r.lower() in move[k]}
            if ordered != move[k]:
                raise ValueError('unexpected resource')
            move[k] = ordered
    return move


def _action(move, actor):
    return local._action_from_json(dict(local.normalize_action_fields(ordered(move)), player=actor))


def _private_check(view, history, hero):
    if (set(view['devCardDeck']) != {'remaining'}
            or set(view.get('balancedDice', {})) - {'remaining'}
            or any(p.get(key) for p in view['players'] if p['color'] != hero
                   for key in ('hand', 'devCards', 'devCardsBoughtThisTurn'))
            or any(local.filter_event_for_player(e, hero) != e for e in history)):
        raise ValueError('unfiltered prompt')


def _allowed(raw, hero, move):
    if raw['currentPlayer'] == hero:
        return True
    return (not raw.get('pendingAction') and bool(raw['trades']) and (
        move['type'] in ('acceptTrade', 'rejectTrade') or
        (move['type'] == 'proposeTrade' and move.get('counterTo') is not None)))


def _replay(seed, game, step):
    """Match local.run's chronological scheduling and independent simulator streams."""
    engine = local.OpenHexEngine(Random(seed))
    streams = {k: Random(f'{prefix}-{seed}') for k, prefix in
               [('rollDice', 'dice'), ('buyDevCard', 'deck'), ('stealFromPlayer', 'theft')]}
    fallback = Random(f'other-{seed}')
    state = local.GameState.new_game(local.GameConfig(), local.generate_standard_board(seed),
                                     list(local.PlayerColor))
    initial = local.convert_state_field_names(local.to_json(state))['board']
    if digest(initial) != game['board_id']:
        raise ValueError('starting geometry mismatch')
    history = []
    hero = game['hero']
    for i, (turn, actor, move) in enumerate(game['trace'][:step+1]):
        raw = local.to_json(state)
        if state.winner or _actor(raw) != actor or turn != raw['turnNumber']:
            raise ValueError('scheduler mismatch')
        action = _action(move, actor)
        if i == step:
            if actor != hero or state.is_setup_phase or not _allowed(raw, hero, move):
                raise ValueError('requires hero action or pending trade response')
            if engine._validate(state, action):
                raise ValueError('recorded root action illegal')
            view = filtered(state, hero)
            _private_check(view, history, hero)
            return initial, view, history
        engine.rng = streams.get(move['type'], fallback)
        result = engine.execute_action(state, action)
        if not result.success:
            raise ValueError('recorded prefix action illegal')
        for e in result.events:
            clean = local.filter_event_for_player(local.to_json(e), hero)
            history.append(local.convert_event_field_names(clean))
        state = result.state
    raise ValueError('missing requested step')


def restore_observer(board, view, history, seed, *, hero, simulator_history=False):
    """Reconstruct from the observer's view. Never send the raw return to a policy."""
    _private_check(view, history, hero)
    active = view['currentPlayer']
    # The older restorer keys its observation filter off currentPlayer.
    # Temporarily bind that field to the observer only for reconstruction.
    anchor = dict(view, currentPlayer=hero)
    for attempt in range(64):
        key = seed if attempt == 0 else f'observer:{seed}:{attempt}'
        state, events = restore(board, anchor, history, key, simulator_history=True)
        state.current_player = local.PlayerColor(active)
        if active != hero:
            if not view.get('trades') or view.get('pendingAction'):
                raise ValueError('off-turn observer requires live trades')
            fresh = Counter()
            for e in reversed(events):
                if e['type'] == 'turnEnded':
                    break
                if e['type'] == 'devCardBought' and e['player'] == active:
                    fresh[DevCard(e['card'])] += 1
            player = state.get_player(state.current_player)
            if fresh - Counter(player.dev_cards):
                raise ValueError('inconsistent fresh development inventory')
            player.dev_cards_bought_this_turn = dict(fresh)
        if state.compute_vp(state.current_player) >= state.config.victory_points:
            if active == hero:
                raise ValueError('terminal observer')
            continue
        if (filtered(state, hero) != view or _actor(local.to_json(state)) != hero
                or [local.filter_event_for_player(e, hero) for e in events] != history):
            raise ValueError('filtered reconstruction mismatch')
        return (state, events) if simulator_history else state
    raise ValueError('could not construct a nonterminal active player')


def _verify_world(board, view, history, hero, moves):
    """Redeterminize hidden history independently of the generating simulator."""
    state = restore_observer(board, view, history, 740193, hero=hero)
    engine = local.OpenHexEngine(Random(71))
    if any(engine._validate(state, _action(move, hero)) for move in moves):
        raise ValueError('redetermined action illegal')


def _choose(policy, cached, board, view, hero, events):
    cls = import_module('evaluations.goal_' + policy).Candidate

    class Replay(cls):
        budget = 0

    seat = (CachedSeat if cached else local.Seat)(deepcopy(board), 'expert')
    seat.policy = Replay
    return seat.decide(deepcopy(view), hero, deepcopy(events))


def _check_pair(pair, names):
    for name in names:
        game = pair['games'][name]
        v3_panel.validate(game)
        v3_market_report.measures(game)
        trace = game['trace']
        if (Counter(m['type'] for _, _, m in trace) != game['counts']
                or Counter(m['type'] for _, c, m in trace if c == game['hero']) != game['hero_moves']):
            raise ValueError('action ledger mismatch')
    return v3_panel.first_difference(pair, names)


def _preflight(folder):
    for parent in (folder, folder.parent):
        if (parent / 'SOURCE_DRIFT').exists():
            raise ValueError('quarantined panel')
    if not all((folder / name).is_file() for name in ('manifest.json', 'report.json')):
        raise ValueError('requires completed comparison')
    cfg = json.loads((folder / 'manifest.json').read_text())
    report = json.loads((folder / 'report.json').read_text())
    names = cfg.get('policies', [])
    if (len(names) != 2 or report.get('pairs') != cfg.get('count')
            or set(report.get('arms', {})) != set(names)
            or not all(name.isidentifier() for name in names)
            or not isinstance(cfg.get('cached'), bool)):
        raise ValueError('incomplete comparison')
    if cfg.get('shared_control'):
        current, pairs, _ = v3_changes.read(folder)
    else:
        current, result, pairs = v3_market_report.read(folder)
        if result != report:
            raise ValueError('changed report')
    if current != cfg:
        raise ValueError('changed manifest')
    return cfg, pairs


class Archive:
    """Load once. Global zero-based trace steps are distinct from own-turn numbers."""
    def __init__(self, folder):
        if os.getenv('PYTHONHASHSEED') != '0':
            raise ValueError('set PYTHONHASHSEED=0')
        self._cfg, records = _preflight(Path(folder))
        cfg = self._cfg
        names = cfg['policies']
        files = [f'evaluations/goal_{name}.py' for name in names] + [
            'evaluations/hexbridge/local.py', 'evaluations/hexbridge/position.py',
            'evaluations/hexbridge/agent.py', 'evaluations/v3_memory.py']
        for path in files:
            stored = subprocess.run(['git', 'show', cfg['revision'] + ':' + path],
                                    capture_output=True)
            if stored.returncode or stored.stdout != Path(path).read_bytes():
                raise ValueError('policy or bridge revision mismatch')
        self.lineage = dict(revision=cfg['revision'], digest=cfg['digest'], policies=tuple(names),
                            start=cfg['start'], count=cfg['count'], cached=cfg['cached'],
                            runtime=v3_panel.fingerprint(), schema=2)
        self.steps = {}
        self._pairs = {}
        for pair in records:
            diff = _check_pair(pair, names)
            if diff and diff['hero'] == diff['player']:
                seed = pair['key'][0]
                self.steps[seed] = diff['step']
                self._pairs[seed] = pair
        self.steps = MappingProxyType(self.steps)

    def decision(self, seed, step):
        if type(seed) is not int or type(step) is not int or self.steps.get(seed) != step:
            raise ValueError('not the first recorded hero divergence')
        games = self._pairs[seed]['games']
        names = self._cfg['policies']
        hero = games[names[0]]['hero']
        roots = [_replay(seed, games[name], step) for name in names]
        if roots[0] != roots[1]:
            raise ValueError('observer histories diverged')
        board, view, events = roots[0]
        moves = tuple(deepcopy(games[name]['trace'][step][2]) for name in names)
        _verify_world(board, view, events, hero, moves)
        for name, move in zip(names, moves):
            if _choose(name, self._cfg['cached'], board, view, hero, events) != move:
                raise ValueError('policy action mismatch')
        return Decision(seed - self._cfg['start'], step, board, view, hero, events, moves, 0., ())


def audit(folder, seed=None, step=None):
    archive = Archive(folder)
    selection = archive.steps.items() if seed is None else [(seed, step)]
    results = Counter()
    for ident, prompt in selection:
        try:
            root = archive.decision(ident, prompt)
        except ValueError as exc:
            results['rejected_' + type(exc).__name__] += 1
            continue
        results['verified'] += 1
        results['proposal_pairs'] += all(m['type'] == 'proposeTrade' for m in root.moves)
    return dict(lineage=archive.lineage, first_hero_differences=len(archive.steps), results=results)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    parser.add_argument('--seed', type=int)
    parser.add_argument('--step', type=int)
    args = parser.parse_args()
    if (args.seed is None) != (args.step is None):
        parser.error('provide both --seed and --step')
    print(json.dumps(audit(**vars(args)), sort_keys=True))
