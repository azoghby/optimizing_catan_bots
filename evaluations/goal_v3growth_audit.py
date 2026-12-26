"""Prefix-only replay audit for historical local stress boards."""
from collections import Counter

from catanatron.state_functions import get_player_freqdeck, get_actual_victory_points

from bots.endgame import rates
from bots.land_strategy import DEVELOPMENT
from bots.v23 import shortage
from .goal_v3plan import projects
from .hexbridge.position import Geometry, color
from .r_valuelearn import DATA
from .v2stress import BASE, read_trace


def prompts(count, broad=False):
    for seed in range(BASE, BASE + count):
        board, frames, _ = read_trace(DATA / f'v2stress/{seed}.jsonl.gz')
        geometry = Geometry(board)
        events, history = [], []
        for frame in frames:
            history.extend(frame['delta'])
            events.extend(e for e in frame['delta'] if e['type'] in {
                'setupSettlementPlaced', 'settlementBuilt', 'cityBuilt', 'setupRoadPlaced',
                'roadBuilt', 'freeRoadPlaced', 'turnEnded', 'diceRolled', 'devCardBought'})
            d, hero = frame['state'], frame['hero']
            move = frame['results']['sites']['move']
            if (d['currentPlayer'] != hero or not d['dice'] or d['trades'] or d['pendingAction']
                    or move['type'] not in ('buyDevCard', 'endTurn', 'buildRoad', 'tradeWithBank')):
                continue
            if not broad and move['type'] != 'endTurn':
                continue
            me = next(p for p in d['players'] if p['color'] == hero)
            if sum(me['hand'].values()) < 3:
                continue
            game = geometry.project(d, hero, events)
            yield seed, game, color(hero), move, (geometry, d, hero, history)


def survey(count):
    result = Counter()
    for seed, game, hero, move, _ in prompts(count, broad=True):
        s = game.state
        pts = get_actual_victory_points(s, hero)
        if pts > 6 or not s.development_listdeck:
            continue
        hand = get_player_freqdeck(s, hero)
        prices = rates(s.board, hero)
        gaps = {c: shortage(hand, c, prices, s.resource_freqdeck) for c in projects(s, hero)}
        can_buy = gaps.pop(DEVELOPMENT) == 0
        near = min(gaps.values(), default=99)
        result[move['type'], can_buy, min(2, near)] += 1
    print(result)


def changes(count):
    from time import monotonic
    from catanatron.models.actions import generate_playable_actions
    from catanatron.models.enums import ActionPrompt, ActionType, RESOURCES
    from .hexbridge.agent import amounts
    from .goal_v3growth import Candidate, Frozen, growth

    changed, boards, caps = Counter(), set(), Counter()
    elapsed = []
    replies, originals = Counter(), Counter()
    for seed, game, hero, _, prefix in prompts(count):
        s = game.state
        s.current_prompt = ActionPrompt.PLAY_TURN
        actions = generate_playable_actions(s)
        started = monotonic()
        choice = growth(s, hero, actions, float('inf'))
        elapsed.append(1000 * (monotonic() - started))
        if not choice:
            continue
        if choice.move not in actions or not any(a.action_type == ActionType.END_TURN for a in actions):
            raise ValueError('Cannot reproduce action menu')
        if len(boards) < 5:
            print(seed, s.num_turns, choice)
        geometry, view, name, history = prefix
        live = geometry.project(view, name, history)
        live.state.current_prompt = ActionPrompt.PLAY_TURN
        live.playable_actions = generate_playable_actions(live.state)
        if growth(live.state, hero, live.playable_actions, float('inf')) != choice:
            raise ValueError('Reduced prefix changed recommendation')
        baseline = Frozen(hero)
        baseline.budget = 0
        baseline.observe_openhex(live, history)
        original = baseline.decide(live, live.playable_actions)
        originals[original.action_type.name] += 1
        if choice.move.action_type == ActionType.MARITIME_TRADE:
            trade = dict(type='bankTradeExecuted', player=name,
                         offering=amounts([choice.move.value[:-1].count(r) for r in RESOURCES]),
                         requesting={choice.move.value[-1].lower(): 1})
            live.execute(choice.move)
            actor = Candidate(hero)
            actor.budget = 0
            actor.observe_openhex(live, history + [trade])
            move = actor.decide(live, live.playable_actions)
            replies[move.action_type.name] += 1
        changed[choice.move.action_type.name] += 1
        caps[choice.ceiling] += 1
        boards.add(seed)
    elapsed.sort()
    print('boards', len(boards), 'of', count, 'conditional choices', changed, 'ceilings', caps)
    print('V2.2 with memory, no search', originals, 'post-bank with memory, no search', replies)
    if not elapsed:
        return
    print('decision ms p50 p95 p99 max', [round(elapsed[int(q * (len(elapsed)-1))], 3)
                                           for q in (.5, .95, .99, 1.)])


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--count', type=int, default=200)
    parser.add_argument('--survey', action='store_true')
    args = parser.parse_args()
    if not 1 <= args.count <= 200:
        parser.error("--count must be between 1 and 200")
    if args.survey:
        survey(args.count)
    changes(args.count)
