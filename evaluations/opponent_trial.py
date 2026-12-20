"""Record public training traces alongside a matched trade-only policy trial."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import gzip
import json
from math import comb
from pathlib import Path
from random import Random

from catanatron import Color, Game
from catanatron.models.enums import ActionRecord, ActionType as T
from evaluations.eval_trade_styles import styled_decision
from evaluations.opponent_games import public_event
from evaluations.opponent_policy import Candidate, initialize, inspect_offer
from evaluations.trade_preferences import Baseline, match


def summarize(rows):
    gained = sum(r["candidate"] > r["baseline"] for r in rows)
    lost = sum(r["candidate"] < r["baseline"] for r in rows)
    flips = gained + lost
    # Exact two-sided paired sign test. Unchanged wins/losses don't vote.
    tail = sum(comb(flips, k) for k in range(min(gained, lost) + 1))
    return dict(boards=len(rows), changed=sum(bool(r["change"]) for r in rows),
                baseline=sum(r["baseline"] for r in rows),
                candidate=sum(r["candidate"] for r in rows), gained=gained, lost=lost,
                paired_p=min(1., 2 * tail / (1 << flips)))


def audit(path, start, boards):
    with path.with_suffix('.jsonl').open() as results:
        rows = [json.loads(line) for line in results]
    if [r['seed'] for r in rows] != list(range(start, start + boards)):
        raise ValueError("Missing, duplicated or unexpected trial seeds")
    with gzip.open(path.with_suffix('.gz'), 'rt') as traces:
        for result, line in zip(rows, traces, strict=True):
            game = json.loads(line)
            if game["seed"] != result["seed"] or not game["events"]:
                raise ValueError("Unmatched or empty trace")
            if not result["change"] and result["candidate"] != result["baseline"]:
                raise ValueError("Outcome changed without a differing action")
    transitions = Counter(" to ".join(r["change"][1:]) for r in rows if r["change"])
    return dict(all=summarize(rows), first_changes=dict(transitions),
                normal=summarize([r for r in rows if not r["mixed"]]),
                mixed=summarize([r for r in rows if r["mixed"]]))


def trial(seed, inspect=False):
    focal = list(Color)[seed % 4]
    game = Game([Baseline(c) for c in Color], seed=seed)
    candidate = Candidate(focal)
    dice = Random(seed + 371)
    mixed = seed % 8 < 4
    lineup = ("wheat_premium", "reluctant", "normal") if mixed else ("normal",) * 3
    styles = dict(zip((c for c in Color if c != focal), lineup))
    events = []
    change = None
    s = game.state
    while not game.winning_color() and s.num_turns < 500:
        setup = s.is_initial_build_phase
        player = s.current_player()
        actions = game.playable_actions
        move = styled_decision(styles.get(player.color, "normal"), player, game, actions)
        if (not change and player.color == focal
                and any(a.action_type == T.ACCEPT_TRADE for a in actions)):
            alternative = candidate.decide(game, actions)
            if move != alternative:
                change = [len(s.action_records), move.action_type.name, alternative.action_type.name]
                if inspect:
                    detail = inspect_offer(game, candidate.models)
                    detail.update(seed=seed, action_index=change[0], offer=s.current_trade[:10],
                                  alternative=alternative.action_type.name)
                    for label, action in (("baseline_price", move), ("candidate_price", alternative)):
                        if action.action_type != T.REJECT_TRADE:
                            price = tuple(action.value[:10])
                            detail[label] = dict(terms=price, scoring_estimate=candidate.estimate(price))
                    return detail
        record = None
        if move.action_type == T.ROLL:
            record = ActionRecord(move, (dice.randint(1, 6), dice.randint(1, 6)))
        action = game.execute(move, action_record=record).action
        if not setup:
            events.append(public_event(s, action))
    if not game.winning_color():
        raise RuntimeError(f"unfinished game {seed}")
    if inspect:
        return dict(seed=seed, change=None)
    won = int(game.winning_color() == focal)
    # Deterministic policies differ only at trade replies with a legal accept.
    # If any reply differs, run the candidate from the original starting seed.
    adjusted = match(seed, Candidate)['wins'] if change else won
    return (dict(seed=seed, mixed=mixed, change=change, baseline=won, candidate=adjusted),
            dict(seed=seed, winner=s.colors.index(game.winning_color()), events=events))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path, nargs='?')
    parser.add_argument('--start', type=int, default=58300000)
    parser.add_argument('--boards', type=int, default=1024)
    parser.add_argument('--workers', type=int, default=6)
    parser.add_argument('--inspect', type=int, metavar='SEED', help='Explain the first changed reply on a board')
    parser.add_argument('--audit', action='store_true', help='Validate existing traces and report results')
    parser.add_argument('--models', type=Path, default=Path(__file__).with_name('opponent_models.json'))
    args = parser.parse_args()
    if args.boards <= 0:
        parser.error('boards must be positive')
    if args.inspect is not None:
        initialize(args.models, 'trade')
        print(json.dumps(trial(args.inspect, inspect=True), indent=2))
        raise SystemExit
    if args.output is None:
        parser.error('provide an output prefix or --inspect SEED')
    if args.audit:
        print(json.dumps(audit(args.output, args.start, args.boards)))
        raise SystemExit
    path = args.models
    with (ProcessPoolExecutor(args.workers, initializer=initialize, initargs=(path, 'trade')) as pool,
          gzip.open(args.output.with_suffix('.gz'), 'xt', compresslevel=2) as traces,
          args.output.with_suffix('.jsonl').open('x') as results):
        for result, trace in pool.map(trial, range(args.start, args.start + args.boards)):
            print(json.dumps(trace, separators=(',', ':')), file=traces)
            print(json.dumps(result), file=results, flush=True)
    print(json.dumps(audit(args.output, args.start, args.boards)))
