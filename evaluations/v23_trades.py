"""Paired trade trials and replay checks for saved offline games."""

import argparse
import json
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from math import ceil, comb
from pathlib import Path
from random import Random
from time import perf_counter

from catanatron import Color, Game
from catanatron.game import TURNS_LIMIT, is_valid_action
from catanatron.models.enums import ActionRecord
from catanatron.models.enums import ActionType as T
from catanatron.serialization import action_record_from_json
from catanatron.state_functions import get_player_freqdeck

from bots.v23 import InvestmentExpert, InvestmentNormal, TradeExpert, TradeNormal
from browser.engine import Expert, Normal, restore

PURCHASES = {T.BUILD_CITY, T.BUILD_SETTLEMENT, T.BUILD_ROAD, T.BUY_DEVELOPMENT_CARD}


def match(task):
    seed, swap, invest, *settings = task
    expert, worlds, compare_modes, *options = settings or (False, 0, False)
    adaptive = bool(options and options[0])
    baseline, candidate = pair_for({"mode": "EXPERT" if expert else "NORMAL"}, invest)
    variant = "investment" if invest else "standard"
    if adaptive:
        from bots.v24 import AdaptiveExpert

        candidate = AdaptiveExpert
        variant = "adaptive"
    timings = [defaultdict(list), defaultdict(list)]
    if expert:
        variant += f"-expert-{worlds or 'timed'}"
    if compare_modes:
        baseline = InvestmentNormal if invest else TradeNormal
        variant += "-vs-trade-normal"
    trial = {c for i, c in enumerate(Color) if (i + swap) % 2}
    g = Game([(candidate if c in trial else baseline)(c) for c in Color], seed=seed)
    dice = Random(seed ^ 0x230)
    s = g.state
    if worlds:
        for p in s.players:
            if not isinstance(p, Expert):
                continue
            p.worlds = worlds
            p.budget = float("inf")
    stats = [Counter(), Counter()]
    deals = []
    while not g.winning_color() and s.num_turns < TURNS_LIMIT:
        p = s.current_player()
        c = p.color
        responding = s.is_resolving_trade
        start = perf_counter()
        a = p.decide(g, g.playable_actions)
        if expert:
            elapsed = round((perf_counter() - start) * 1000, 3)
            row = stats[c in trial]
            if getattr(p, "last_search", None) is not None:
                pairs, changed = p.last_search
                row["searches"] += 1
                row["pairs"] += pairs
                row["switches"] += bool(changed)
                row["under_two"] += pairs < 2
                bucket = "search"
            else:
                bucket = "trade" if responding else "routine"
            timings[c in trial][bucket].append(elapsed)
        record = (
            ActionRecord(a, (dice.randint(1, 6), dice.randint(1, 6)))
            if a.action_type == T.ROLL
            else None
        )
        g.execute(a, action_record=record)
        k = a.action_type
        row = stats[c in trial]
        if k in (
            T.OFFER_TRADE,
            T.CONFIRM_TRADE,
            T.COUNTER_TRADE,
            T.ACCEPT_TRADE,
            T.REJECT_TRADE,
            T.ROLL,
        ):
            row[k.name] += 1
        if k == T.END_TURN:
            deals.clear()
        if k == T.CONFIRM_TRADE:
            stats[a.value[-1] in trial]["partner"] += 1
            deals.append(a)
        if k in PURCHASES:
            for trade in deals.copy():
                # Without these receipts, could we pay the same sequence?
                hand = get_player_freqdeck(s, c)
                if any(
                    h + pay < get
                    for h, pay, get in zip(hand, trade.value[:5], trade.value[5:10])
                ):
                    row["needed"] += 1
                    deals.remove(trade)
    winner = g.winning_color()
    if not winner:
        raise RuntimeError(f"Game incomplete on {seed}")
    return {
        "seed": seed,
        "variant": variant,
        **({"ms": timings} if expert else {}),
        "swap": swap,
        "trial_win": winner in trial,
        "baseline": stats[0],
        "trial": stats[1],
    }


def pair_for(doc, invest):
    if doc.get("mode") == "EXPERT":
        return Expert, InvestmentExpert if invest else TradeExpert
    return Normal, InvestmentNormal if invest else TradeNormal


def replay(path, invest=False):
    """Compare each historical choice independently, keeping the log fixed."""
    doc = json.loads(Path(path).read_text())
    game = restore(doc, "0")
    policies = pair_for(doc, invest)
    for index, entry in enumerate(doc["head"]["action_records"], 1):
        rec = action_record_from_json(entry)
        a = rec.action
        if a.color != Color.RED and a.action_type in {
            T.ACCEPT_TRADE,
            T.REJECT_TRADE,
            T.COUNTER_TRADE,
            T.CONFIRM_TRADE,
            T.CANCEL_TRADE,
        }:
            choices = [
                cls(a.color).decide(game, game.playable_actions) for cls in policies
            ]
            if not all(
                is_valid_action(game.playable_actions, game.state, m) for m in choices
            ):
                raise ValueError(f"Illegal choice at {index}")
            yield {
                "file": Path(path).name,
                "move": index,
                "seat": a.color.name,
                "recorded": a.action_type.name,
                "baseline": choices[0].action_type.name,
                "trial": choices[1].action_type.name,
                "changed": choices[0] != choices[1],
            }
        game.execute(a, validate_action=False, action_record=rec)


def continuation(task):
    """Hold actual hands fixed and compare two replies under the same future dice."""
    path, index, seed, invest = task
    doc = json.loads(Path(path).read_text())
    game = restore(doc, str(index - 1))
    hero = game.state.current_color()
    if not game.state.is_resolving_trade or hero == Color.RED:
        raise ValueError("Expected a bot trade decision")
    policies = pair_for(doc, invest)
    choices = [p(hero).decide(game, game.playable_actions) for p in policies]
    if choices[0] == choices[1]:
        raise ValueError("Both bots already agree")
    outcomes = []
    for move in choices:
        g = game.copy()
        s = g.state
        s.players = [Normal(c) for c in s.colors]
        s.random = g.random = Random(seed)
        Random(seed ^ 0xCD).shuffle(s.development_listdeck)
        dice = Random(seed ^ 0x230)
        g.execute(move)
        while not g.winning_color() and s.num_turns < TURNS_LIMIT:
            a = s.current_player().decide(g, g.playable_actions)
            roll = (
                ActionRecord(a, (dice.randint(1, 6), dice.randint(1, 6)))
                if a.action_type == T.ROLL
                else None
            )
            g.execute(a, action_record=roll)
        if not g.winning_color():
            raise RuntimeError("Incomplete continuation")
        outcomes.append(g.winning_color() == hero)
    return {
        "file": Path(path).name,
        "move": index,
        "seed": seed,
        "baseline_win": outcomes[0],
        "trial_win": outcomes[1],
    }


def latency(samples):
    """Nearest-rank percentiles, in milliseconds."""
    values = sorted(samples)
    return {
        "n": len(values),
        "median": values[ceil(0.5 * len(values)) - 1],
        "p95": values[ceil(0.95 * len(values)) - 1],
        "max": values[-1],
    }


def board_interval(paired):
    """Resample whole seat-swapped boards, preserving within-board dependence."""
    rng = Random(230734)
    rates = [sum(pair.values()) / 2 for _, pair in sorted(paired.items())]
    n = len(rates)
    if len(set(rates)) == 1:
        return None
    estimates = sorted(sum(rng.choices(rates, k=n)) / n for _ in range(5000))
    return [estimates[124], estimates[4874]]


def report(rows):
    """Aggregate rates by policy and compare sweeps across independent boards."""
    paired = defaultdict(dict)
    counts = {"baseline": Counter(), "trial": Counter()}
    variants = set()
    timings = [defaultdict(list), defaultdict(list)]
    for row in rows:
        seed, swap = row["seed"], row["swap"]
        variants.add(row.get("variant", "standard"))
        if swap not in (0, 1) or swap in paired[seed]:
            raise ValueError("Repeated or invalid seat assignment")
        paired[seed][swap] = row["trial_win"]
        if "ms" in row:
            for totals, measurements in zip(timings, row["ms"], strict=True):
                for bucket, values in measurements.items():
                    totals[bucket].extend(values)
        for name, stats in counts.items():
            stats.update(row[name])
    if not paired or len(variants) != 1 or any(len(v) != 2 for v in paired.values()):
        raise ValueError("Supply complete paired boards for a single candidate")
    wins = Counter(sum(v.values()) for v in paired.values())
    n = wins[0] + wins[2]
    tail = sum(comb(n, k) for k in range(min(wins[0], wins[2]) + 1)) / 2**n
    for row in counts.values():
        row["purchase_share"] = row["needed"] / max(1, row["CONFIRM_TRADE"])
        row["purchases_per_turn"] = row["needed"] / max(1, row["ROLL"])
    extra = {}
    if any(timings):
        extra["trial_win_fraction_ci95"] = board_interval(paired)
        extra["latency_ms"] = {
            name: {k: latency(v) for k, v in times.items() if v}
            for name, times in zip(counts, timings, strict=True)
        }
    return {
        **extra,
        "variant": next(iter(variants)),
        "boards": len(paired),
        "trial_wins": 2 * wins[2] + wins[1],
        "trial_sweeps": wins[2],
        "baseline_sweeps": wins[0],
        "split": wins[1],
        "two_sided_p": min(1.0, 2 * tail),
        **counts,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start", type=int, default=73000000)
    parser.add_argument("--boards", type=int, default=96)
    parser.add_argument("--workers", type=int, default=5)
    parser.add_argument("--replay", nargs="+")
    parser.add_argument("--fork", action="append", metavar="SAVE:MOVE")
    parser.add_argument("--invest", action="store_true")
    parser.add_argument("--report", nargs="+", metavar="JSONL")
    parser.add_argument("--expert", action="store_true")
    parser.add_argument(
        "--compare-modes",
        action="store_true",
        help="Use the matching V23 Normal as the Expert opponent",
    )
    parser.add_argument(
        "--worlds",
        type=int,
        default=0,
        help="Fixed Expert samples per search, zero uses the published clock",
    )
    parser.add_argument(
        "--adaptive",
        action="store_true",
        help="Test V24 Expert against published Expert",
    )
    args = parser.parse_args()
    if args.adaptive:
        if args.invest or args.compare_modes:
            parser.error("Use --adaptive alone for V24")
        args.expert = True
    if (
        args.worlds < 0
        or ((args.worlds or args.compare_modes) and not args.expert)
        or (args.expert and (args.replay or args.fork))
    ):
        parser.error("Use --expert for matched games only and --worlds with --expert")
    if args.report:
        rows = [
            json.loads(line)
            for file in args.report
            for line in Path(file).read_text().splitlines()
            if line.strip()
        ]
        print(json.dumps(report(rows), indent=2))
        return
    if min(args.boards, args.workers) < 1:
        parser.error("Boards and workers must be positive")
    if args.fork:
        forks = [f.rsplit(":", 1) for f in args.fork]
        tasks = (
            (path, int(move), args.start + i, args.invest)
            for i in range(args.boards)
            for path, move in forks
        )
        with ProcessPoolExecutor(args.workers) as pool:
            for result in pool.map(continuation, tasks):
                print(json.dumps(result), flush=True)
        return
    if args.replay:
        for path in args.replay:
            for row in replay(path, args.invest):
                print(json.dumps(row))
        return
    with ProcessPoolExecutor(args.workers) as pool:
        for row in pool.map(
            match,
            (
                (
                    i,
                    j,
                    args.invest,
                    args.expert,
                    args.worlds,
                    args.compare_modes,
                    args.adaptive,
                )
                for i in range(args.start, args.start + args.boards)
                for j in range(2)
            ),
        ):
            print(json.dumps(row), flush=True)


if __name__ == "__main__":
    main()
