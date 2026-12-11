"""Paired late-race replays of buying a development card versus keeping the hand."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from functools import partial
import os
import random
import sys
from tempfile import TemporaryDirectory

from catanatron import Color, Game
from catanatron.models.enums import ActionType as T
from catanatron.state_functions import get_actual_victory_points, get_dev_cards_in_hand, get_player_freqdeck, get_visible_victory_points
from eval_midgame_stalls import branch
from versions import export_policy


def study(board, repeats, revision):
    from frozen_midgame.player import BotPlayer
    if revision == 'working':
        from player import BotPlayer as Candidate
    else:
        from challenger.player import BotPlayer as Candidate
    game = Game([BotPlayer(c) for c in Color], seed=board)
    while not game.winning_color() and game.state.num_turns < 1000:
        actor = game.state.current_color()
        choices = game.playable_actions
        first = game.state.current_player().decide(game, choices)
        # First qualifying decision from each independently generated board.
        # Only public and acting-seat information can qualify a position.
        if first.action_type in (T.BUY_DEVELOPMENT_CARD, T.END_TURN) and any(
                a.action_type == T.BUY_DEVELOPMENT_CARD for a in choices):
            required = game.vps_to_win - get_actual_victory_points(game.state, actor)
            hand = get_player_freqdeck(game.state, actor)
            affordable = min(hand[2:5])
            nearest = max(get_visible_victory_points(game.state, c) for c in Color if c != actor)
            unknown_vp = 5 - get_dev_cards_in_hand(game.state, actor, 'VICTORY_POINT')
            if (required in (1, 2) and required <= min(affordable, unknown_vp) and
                    required <= len(game.state.development_listdeck) and nearest >= game.vps_to_win - 2):
                break
        game.execute(first)
    else:
        return
    # The actual remaining VP count diagnoses impossible hidden worlds only
    # after selection. Policies never see it. Shuffle just the undealt deck.
    remaining_vp = game.state.development_listdeck.count('VICTORY_POINT')
    counts = []
    for kind in (T.BUY_DEVELOPMENT_CARD, T.END_TURN):
        move = next(a for a in choices if a.action_type == kind)
        wins = sum(branch(game, move, None, board * 100000 + i).wins for i in range(repeats))
        counts.append(wins)
    candidate = Candidate(actor).decide(game, choices)
    return board, len(game.state.action_records), required, nearest, remaining_vp, first.action_type.name, candidate.action_type.name, *counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--start', type=int, default=326000)
    parser.add_argument('--boards', type=int, default=96)
    parser.add_argument('--repeats', type=int, default=12)
    parser.add_argument('--workers', type=int, default=4)
    parser.add_argument('--candidate', default='working')
    args = parser.parse_args()
    if min(args.boards, args.repeats, args.workers) <= 0:
        parser.error('boards, repeats and workers must be positive')
    with TemporaryDirectory() as directory:
        export_policy(directory, 'v_12', 'frozen_midgame')
        if args.candidate != 'working':
            export_policy(directory, args.candidate, 'challenger')
        sys.path.insert(0, directory)
        with ProcessPoolExecutor(args.workers) as pool:
            rows = []
            for row in pool.map(partial(study, repeats=args.repeats, revision=args.candidate),
                                range(args.start, args.start + args.boards)):
                if row:
                    rows.append(row)
                    print(row, flush=True)
    if rows:
        diffs = [(a - b) / args.repeats for *_, a, b in rows]
        rng = random.Random(42977)
        bootstrap = sorted(sum(rng.choices(diffs, k=len(diffs))) / len(diffs) for _ in range(4000))
        print('Buy and hold actor wins', sum(r[-2] for r in rows), sum(r[-1] for r in rows),
              'each of', len(rows) * args.repeats, 'paired board bootstrap 95%', bootstrap[99], bootstrap[3899])
        print('Frozen and candidate choices', Counter((r[5], r[6]) for r in rows))
    print('Eligible boards', len(rows), 'of', args.boards)


if __name__ == '__main__':
    if os.environ.get('PYTHONHASHSEED') != '0':
        os.execve(sys.executable, [sys.executable, *sys.argv], {**os.environ, 'PYTHONHASHSEED': '0'})
    main()
