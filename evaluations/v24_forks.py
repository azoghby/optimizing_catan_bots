"""Compare Expert trade responses on identical positions, then play both to a winner."""
import argparse
import json
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from random import Random

from catanatron import Color, Game
from catanatron.game import TURNS_LIMIT
from catanatron.models.enums import ActionRecord, ActionType as T
from catanatron.state_functions import get_actual_victory_points, get_visible_victory_points

from bots.practice import Expert, Normal
from bots.v24 import AdaptiveExpert


def finish(root, first, seed):
    game = root.copy()
    state = game.state
    state.players = [Normal(c) for c in state.colors]
    # Game.copy shares the random stream. Isolate it and pair dice by roll index.
    game.random = state.random = Random(seed)
    Random(seed ^ 1234).shuffle(state.development_listdeck)
    dice = Random(seed ^ 5678)
    move = first
    proposer = state.colors[state.current_turn_index]
    done = False
    partner = None
    while state.num_turns < TURNS_LIMIT:
        if not done and move.action_type == T.CONFIRM_TRADE:
            partner = move.value[-1].name
            done = True
        record = None
        if move.action_type == T.ROLL:
            record = ActionRecord(move, (dice.randint(1, 6), dice.randint(1, 6)))
        game.execute(move, action_record=record)
        if not state.is_resolving_trade:
            done = True
        winner = game.winning_color()
        if winner:
            return [winner.name, partner, state.num_turns == root.state.num_turns and winner == proposer]
        move = state.current_player().decide(game, game.playable_actions)
    raise RuntimeError(seed)


def audit(task):
    seed, futures, *offset = task
    policies = (Expert, AdaptiveExpert)
    if len(offset) > 1 and offset[1]:
        from bots.v25 import MarketExpert
        policies = (AdaptiveExpert, MarketExpert)
    start = offset[0] if offset else 0
    game = Game([Normal(c) for c in Color], seed=seed)
    state = game.state
    counts = Counter()
    rng = Random(seed ^ 4321)
    sample = None
    differences = 0
    while not game.winning_color() and state.num_turns < TURNS_LIMIT:
        actor = state.current_player()
        move = actor.decide(game, game.playable_actions)
        if state.is_resolving_trade and any(a.action_type == T.REJECT_TRADE for a in game.playable_actions):
            actions = [cls(actor.color).decide(game, game.playable_actions)
                       for cls in policies]
            a, b = actions
            key = a.action_type.name + '/' + b.action_type.name
            counts[key + ('*' if a != b else '')] += 1
            if a != b:
                differences += 1
                # Reservoir sampling gives each changed reply on a board equal odds.
                if rng.randrange(differences) == 0:
                    sample = game.copy(), actions
        game.execute(move)
    if not game.winning_color():
        raise RuntimeError(seed)
    row = dict(seed=seed, counts=counts, policies=[cls.__name__ for cls in policies])
    if sample:
        root, actions = sample
        s = root.state
        hero = s.current_color()
        proposer = s.colors[s.current_turn_index]
        row.update(hero=hero.name, proposer=proposer.name, turn=s.num_turns,
                   points=get_actual_victory_points(s, hero),
                   rival=get_visible_victory_points(s, proposer),
                   offer=s.current_trade[:10], actions=[str(a) for a in actions],
                   kinds=[a.action_type.name for a in actions],
                   pairs=[[finish(root, a, (seed << 24) + i) for a in actions]
                          for i in range(start, start + futures)])
    return row


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--start', type=int, default=74400000)
    parser.add_argument('--boards', type=int, default=80)
    parser.add_argument('--workers', type=int, default=8)
    parser.add_argument('--futures', type=int, default=4)
    parser.add_argument('--offset', type=int, default=0)
    parser.add_argument('--market', action='store_true', help='compare adaptive V24 with V25')
    args = parser.parse_args()
    if min(args.boards, args.workers, args.futures) < 1 or args.offset < 0 or args.offset + args.futures >= 2**24:
        parser.error("Expected positive counts and fewer than 2**24 futures")
    with ProcessPoolExecutor(args.workers) as pool:
        for result in pool.map(audit, [(args.start+i, args.futures, args.offset, args.market) for i in range(args.boards)]):
            print(json.dumps(result), flush=True)
