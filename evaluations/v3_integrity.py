"""Read-only ledger checks for one completed V3 paired directory.

    python -m evaluations.v3_integrity PATH [--replay N]

Checks all board hashes, turn order, ledgers, roll-seven responses and seeded
development plays. Optional deterministic samples replay fixed recorded moves
through the reference rules, including theft. No bot decisions or online calls.
Action logs do not record the actual random outcomes. These checks establish
compatibility with the matched streams, not the identity of every hidden draw.
Restore the original sources separately for the v3_verify policy replay.
"""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from random import Random

from openhex.types import Resource, STANDARD_DEV_DECK

from .hexbridge import local as ref
from .v3_market_report import read, measures

COLORS = tuple(c.value for c in ref.PlayerColor)
RESOURCES = tuple(r.value for r in Resource)
SETUP = [(c, k) for c in COLORS + COLORS[::-1]
         for k in ('placeInitialSettlement', 'placeInitialRoad')]
PLAYS = {f'play{c.value[0].upper()}{c.value[1:]}': c.value
         for c in STANDARD_DEV_DECK if c.value != 'victoryPoint'}
TRADES = {'proposeTrade', 'acceptTrade', 'rejectTrade', 'cancelTrade', 'confirmTrade'}
MAIN = {'buildCity', 'buildSettlement', 'buildRoad', 'tradeWithBank', 'buyDevCard', 'endTurn'}
OTHER = {'rollDice', 'moveRobber', 'stealFromPlayer', 'placeFreeRoad', 'discardResources'}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def initial(seed):
    return ref.GameState.new_game(ref.GameConfig(), ref.generate_standard_board(seed),
                                  list(ref.PlayerColor))


def board_id(seed):
    board = ref.convert_state_field_names(ref.to_json(initial(seed)))['board']
    return sha256(json.dumps(board, sort_keys=True).encode()).hexdigest()


def price(move):
    give, take = move['offering'], move['requesting']
    require(give and take and not give.keys() & take.keys() and
            all(k in RESOURCES and type(n) is int and n > 0
                for side in (give, take) for k, n in side.items()), 'invalid price')
    return sum(take.values()) - sum(give.values())


class Market:
    """Rebuild executions, including inverted counteroffer terms, from submissions."""
    def __init__(self):
        self.next_id = 1
        self.open = {}
        self.totals = {c: Counter() for c in COLORS}

    def record(self, actor, active, move):
        k = move['type']
        seat = self.totals[actor]
        if k not in TRADES:
            self.open.clear()
            if k == 'tradeWithBank':
                price(move)
                seat['bank_got'] += sum(move['requesting'].values())
            if k == 'buyDevCard':
                seat['dev_cards_bought'] += 1
            return
        if k == 'proposeTrade':
            parent = move.get('counterTo')
            if parent is None:
                require(actor == active, 'off-turn original')
            else:
                require(actor != active and parent in self.open and self.open[parent][0] == active,
                        'counter without active original')
            seat['offers' if parent is None else 'counters'] += 1
            self.open[self.next_id] = (actor, price(move), set(), set())
            self.next_id += 1
            return
        tid = move['tradeId']
        require(type(tid) is int and tid in self.open, 'unknown trade')
        owner, net, accepts, rejects = self.open[tid]
        if k == 'cancelTrade':
            require(actor == owner, 'wrong cancelling seat')
            del self.open[tid]
        elif k == 'confirmTrade':
            partner = move.get('partner', owner)
            require(actor == active and (partner in accepts if owner == active else partner == owner),
                    'unaccepted confirmation')
            seat['own_turn'] += 1
            self.totals[partner]['other_turn'] += 1
            change = net if actor == owner else -net
            seat['net_cards'] += change
            self.totals[partner]['net_cards'] -= change
            self.open.clear()
        else:
            require(actor != owner and (owner == active or actor == active), 'wrong respondent')
            if k == 'acceptTrade':
                require(owner == active and actor not in accepts, 'invalid acceptance')
                accepts.add(actor)
                rejects.discard(actor)
                seat['acceptances'] += 1
            else:
                require(actor not in rejects, 'duplicate rejection')
                accepts.discard(actor)
                rejects.add(actor)
                if owner != active or len(rejects) == 3:
                    del self.open[tid]


def check_game(game, expected_board):
    require(game.get('board_id') == expected_board, 'board differs from reference seed')
    trace = game.get('trace')
    require(trace and len(trace) == game['actions'] and len(trace) > len(SETUP), 'missing action trace')
    measures(game)
    seed = game['seed']
    dice, draws = Random(f'dice-{seed}'), Random(f'deck-{seed}')
    pile = [c.value for c, n in STANDARD_DEV_DECK.items() for _ in range(n)]
    held = {c: Counter() for c in COLORS}
    fresh = Counter()
    counts = {c: Counter() for c in COLORS}
    turn = 1
    rolled = seven = played = False
    digest = sha256()
    market = Market()
    for i, (stamp, actor, move) in enumerate(trace):
        kind = move['type']
        require(actor in COLORS and type(stamp) is int, 'invalid actor or turn')
        digest.update(json.dumps([actor, move], sort_keys=True).encode())
        counts[actor][kind] += 1
        if i < len(SETUP):
            require(stamp == 0 and (actor, kind) == SETUP[i], 'wrong setup order')
            continue
        active = COLORS[(turn - 1) % 4]
        require(stamp == turn and (kind in MAIN | TRADES | OTHER or kind in PLAYS),
                'unexpected turn or action')
        require(actor == active or kind in TRADES or kind == 'discardResources', 'wrong active seat')
        if seven:
            require(kind in ('discardResources', 'moveRobber'), 'seven missing robber')
        elif kind in ('discardResources', 'moveRobber'):
            raise ValueError('robber or discard without seven')
        if kind in MAIN or kind in TRADES:
            require(rolled, 'post-roll action before roll')
        market.record(actor, active, move)
        if kind == 'rollDice':
            require(not rolled, 'multiple rolls')
            rolled = True
            seven = dice.randint(1, 6) + dice.randint(1, 6) == 7
        elif kind == 'moveRobber':
            seven = False
        elif kind == 'buyDevCard':
            require(pile, 'empty deck')
            fresh[pile.pop(draws.randrange(len(pile)))] += 1
        elif kind in PLAYS:
            face = PLAYS[kind]
            require(not played and held[actor][face] > 0, 'impossible development play')
            held[actor][face] -= 1
            played = True
        elif kind == 'endTurn':
            held[actor].update(fresh)
            fresh.clear()
            turn += 1
            rolled = played = False
    require(not seven and turn == game['turns'] and game['winner'] == COLORS[(turn-1) % 4],
            'inconsistent terminal turn')
    require(digest.hexdigest() == game.get('actions_sha256'), 'action digest mismatch')
    require(dict(sum(counts.values(), Counter())) == game['counts']
            and dict(counts[game['hero']]) == game['hero_moves'], 'action tally mismatch')
    for c, monitor in zip(COLORS, game['monitors'], strict=True):
        require(type(monitor['moves']) is int and sum(counts[c].values()) == monitor['moves'],
                'seat action tally mismatch')
        require(type(monitor['peak']) is int and monitor['peak'] >= 0
                and type(monitor['over_budget']) is int and 0 <= monitor['over_budget'] <= monitor['moves']
                and bool(monitor['over_budget']) == (monitor['peak'] >= 1250000),
                'seat timing counters disagree')
        require(market.totals[c] == Counter(game['market'][c]), 'market mismatch')
    times = game['us']
    m = game['monitors'][game['seat']]
    require(times and all(type(t) is int and t >= 0 for t in times)
            and max(times) == m['peak'] and sum(t >= 1250000 for t in times) == m['over_budget'],
            'hero timing mismatch')


def replay(game):
    """Validate saved submissions only. Restore the bridge's original resource order."""
    seed = game['seed']
    state = initial(seed)
    engine = ref.OpenHexEngine(Random(seed))
    streams = {k: Random(f'{tag}-{seed}') for k, tag in
               [('rollDice', 'dice'), ('buyDevCard', 'deck'), ('stealFromPlayer', 'theft')]}
    fallback = Random(f'other-{seed}')
    for index, (turn, actor, move) in enumerate(game['trace']):
        require(turn == state.turn_number, 'reference turn mismatch')
        payload = ref.normalize_action_fields(move)
        # Sorted ledger JSON loses insertion order, which can affect a later theft.
        for side in ('offering', 'requesting'):
            if side in payload:
                payload[side] = {r: payload[side][r] for r in RESOURCES if r in payload[side]}
        engine.rng = streams.get(move['type'], fallback)
        result = engine.execute_action(state, ref._action_from_json(dict(payload, player=actor)))
        require(result.success, f'reference rejected step {index}: {result.error}')
        state = result.state
    require(state.winner and state.winner.value == game['winner'] and state.turn_number == game['turns'],
            'reference winner or turn mismatch')


def divergence(left, right):
    """Identify changed decisions even when the winner stays the same."""
    for step, (a, b) in enumerate(zip(left['trace'], right['trace'])):
        if a != b:
            require(a[:2] == b[:2], 'turn or actor changed before any choice')
            return dict(step=step, turn=a[0], player=a[1], hero=left['hero'], control=a[2],
                        trial=b[2], rival_first=a[1] != left['hero'])
    require(left['actions'] == right['actions'] and left['winner'] == right['winner'],
            'different endings with no choice divergence')


def audit(folder, replay_pairs=0):
    folder = Path(folder)
    require(replay_pairs >= 0 and (folder / 'report.json').is_file(), 'need completed paired panel')
    config = json.loads((folder / 'manifest.json').read_text())
    shared = config.get('shared_control', False)
    root = folder.parent if shared else folder
    require(not (root / 'SOURCE_DRIFT').exists(), 'quarantined source')
    if shared:
        parent = json.loads((root / 'manifest.json').read_text())
        names = parent['policies']
        require(names[0] == config['policies'][0] and folder.name in names[1:]
                and config == dict(parent, policies=[names[0], folder.name], shared_control=True),
                'inconsistent parent manifest')
        require(all(n.isidentifier() and (root / n / 'report.json').is_file() for n in names[1:]),
                'unfinished shared panel')
    manifest, report, rows = read(folder)
    require(replay_pairs <= len(rows), 'sample exceeds panel')
    sample = set(Random(712913).sample(range(len(rows)), replay_pairs))
    changes = {}
    for i, row in enumerate(rows):
        seed = row['key'][0]
        expected = board_id(seed)
        for name, game in row['games'].items():
            try:
                if shared:
                    require(game == json.loads((root / 'games' / f'{seed}-{name}.json').read_text()),
                            'raw game differs from pair')
                check_game(game, expected)
                if i in sample:
                    replay(game)
            except (KeyError, IndexError, TypeError, ValueError) as error:
                raise ValueError(f'{seed} {name}: {error}') from error
        diff = divergence(*(row['games'][p] for p in config['policies']))
        if diff:
            changes[str(seed)] = diff
    if shared:
        require(changes == json.loads((folder / 'changes.json').read_text()),
                'first divergence ledger mismatch')
    return dict(policies=manifest['policies'], revision=manifest['revision'], digest=manifest['digest'],
                pairs=report['pairs'], games=2*len(rows), replayed_seeds=[rows[i]['key'][0] for i in sorted(sample)],
                changed=len(changes), rival_first=sum(d['rival_first'] for d in changes.values()),
                failure_journal=(root / 'failures.jsonl').exists() or any((root / 'games').glob('*.failure')))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    parser.add_argument('--replay', dest='replay_pairs', type=int, default=0,
                        help='fixed trace pairs to check in reference engine')
    print(json.dumps(audit(**vars(parser.parse_args(argv))), indent=2))


if __name__ == '__main__':
    main()
