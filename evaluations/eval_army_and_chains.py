"""Study city-versus-development positions and observed trade chains in the saved corpus."""

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from importlib import import_module
import gzip
import json
from pathlib import Path
from random import Random
import sys
from tempfile import TemporaryDirectory

import numpy as np
from catanatron.models.enums import ActionType as T, RESOURCES
from catanatron.serialization import action_record_from_json, action_to_json
from catanatron.state_functions import (
    get_dev_cards_in_hand,
    get_player_freqdeck,
    get_played_dev_cards,
    player_key,
)
from bots.card_memory import COST
from .eval_midgame_corpus import Board, census_path, read_trace, stable_seed, start_game
from experiments.midgame_world import branch_wins, sampled_game
from .eval_trade_styles import STYLES, styled_decision
from versions import export_policy


def race_group(state, color):
    own = get_played_dev_cards(state, color, "KNIGHT")
    rival = max(get_played_dev_cards(state, c, "KNIGHT") for c in state.colors if c != color)
    holder = next(
        (c for c in state.colors if state.player_state[player_key(state, c) + "_HAS_ARMY"]), None
    )
    if holder == color:
        return "defending close" if rival >= own - 1 else "defending clear lead"
    if holder is not None:
        return (
            "within one of holder"
            if own >= get_played_dev_cards(state, holder, "KNIGHT") - 1
            else "behind holder"
        )
    return "open race at two" if max(own, rival) >= 2 else "open race early"


def scan(path):
    with gzip.open(path, "rt") as f:
        census = json.load(f)
    key = census["board"]
    source = census["source"]
    board = Board(
        key, census["seed"], source, database="" if source in ("mixed", "v_15", "v_7") else "local"
    )
    doc = read_trace(board, path.parent)
    game = start_game(board, doc)
    targets = {
        r["move"]: r
        for r in census["choices"]
        if {"BUILD_CITY", "BUY_DEVELOPMENT_CARD"} <= {a[1] for a in r["alternatives"]}
    }
    positions, chains = [], []
    receipt = converted = last_offer = None
    for payload in doc["records"]:
        rec = action_record_from_json(payload)
        action = rec.action
        k, c = action.action_type, action.color
        move = len(game.state.action_records) + 1
        if move in targets:
            row = targets[move]
            positions.append(
                dict(
                    board=key,
                    source=source,
                    seed=board.seed,
                    move=move,
                    race=race_group(game.state, c),
                    baseline=row["baseline"],
                    city=next(a for a in row["alternatives"] if a[1] == "BUILD_CITY"),
                )
            )
        if k == T.END_TURN:
            receipt = converted = last_offer = None
        elif k == T.OFFER_TRADE:
            last_offer = move
        elif k == T.CONFIRM_TRADE:
            hand = get_player_freqdeck(game.state, c)
            give, get = action.value[:5], action.value[5:10]
            receipt = (c, move, tuple(hand), tuple(h - p + n for h, p, n in zip(hand, give, get)))
            converted = None
        elif k == T.MARITIME_TRADE and receipt and receipt[0] == c:
            paid = [r for r in action.value[:-1] if r]
            i = RESOURCES.index(paid[0])
            want = RESOURCES.index(action.value[-1])
            if receipt[3][i] > receipt[2][i]:
                converted = (
                    i,
                    want,
                    len(paid),
                    receipt[2][i],
                    receipt[3][i],
                    get_player_freqdeck(game.state, c)[want],
                )
            receipt = None
        elif k in COST and converted:
            pay, get, ratio, before, after, imported_before = converted
            needed = ratio + COST[k][pay]
            if (
                before < needed <= after
                and imported_before < COST[k][get]
                and move > census.get("shared_prefix", 0)
            ):
                if last_offer is not None:
                    chains.append(
                        dict(
                            board=key,
                            source=source,
                            seed=board.seed,
                            move=last_offer,
                            build_move=move,
                            ratio=ratio,
                            build=k.name,
                        )
                    )
            converted = None
        elif (
            k in COST
            or k == T.MARITIME_TRADE
            or k in (T.PLAY_YEAR_OF_PLENTY, T.PLAY_MONOPOLY, T.MOVE_ROBBER)
        ):
            receipt = converted = None
        game.execute(action, validate_action=False, action_record=rec)
    return positions, chains


def collect(cache, output, workers, chain_output):
    paths = sorted(cache.glob(census_path(Board("*", 0, ""), cache).name))
    if not paths:
        raise ValueError("no cached census files")
    races, ratios = Counter(), Counter()
    all_chains = []
    local_chains = []
    with ProcessPoolExecutor(workers) as pool, output.open("w") as out:
        for positions, chains in pool.map(scan, paths, chunksize=8):
            for row in positions:
                print(json.dumps(row), file=out)
                races[row["race"]] += 1
            all_chains.extend(chains)
            for row in chains:
                ratios[row["ratio"], row["build"]] += 1
                if not row["board"].startswith(("v_", "mixed-")):
                    local_chains.append(row)
    if chain_output:
        with chain_output.open("w") as f:
            for row in all_chains:
                print(json.dumps(row), file=f)
    print("City and development available", sum(races.values()), dict(races))
    print(
        "Observed domestic receipts crossing a bank threshold, then a build using the imported resource",
        sum(ratios.values()),
        sorted(ratios.items()),
    )
    print("Local examples", local_chains)


def apply_candidate(rows, cache):
    policy = import_module("army_candidate.player").BotPlayer
    by_move = {row["move"]: row for row in rows}
    first = rows[0]
    board = Board(
        first["board"],
        first["seed"],
        first["source"],
        database="" if first["source"] in ("mixed", "v_15", "v_7") else "local",
    )
    doc = read_trace(board, cache)
    game = start_game(board, doc)
    players = {c: policy(c) for c in game.state.colors}
    for payload in doc["records"]:
        move = len(game.state.action_records) + 1
        if move in by_move:
            actor = players[game.state.current_color()]
            by_move[move]["candidate"] = action_to_json(actor.decide(game, game.playable_actions))
        if move == max(by_move):
            break
        record = action_record_from_json(payload)
        game.execute(record.action, action_record=record, validate_action=False)
    return rows


def audit(row, cache, worlds):
    from .eval_midgame_examples import at_move
    from catanatron.serialization import action_from_json

    board = Board(
        row["board"],
        row["seed"],
        row["source"],
        database="" if row["source"] in ("mixed", "v_15", "v_7") else "local",
    )
    game = at_move(board, cache, row["move"])
    hero = game.state.current_color()
    previous = import_module("army_reference.player").BotPlayer
    candidate = import_module("army_candidate.player").BotPlayer
    old = previous(hero).decide(game, game.playable_actions)
    if action_to_json(old) != row["baseline"]:
        raise RuntimeError(f"baseline mismatch on {board.key} at {row['move']}")
    new = candidate(hero).decide(game, game.playable_actions)
    city = action_from_json(row["city"])
    dev = next(a for a in game.playable_actions if a.action_type == T.BUY_DEVELOPMENT_CARD)
    choices = list(dict.fromkeys((city, dev, old, new)))
    outcomes = np.array(
        [
            branch_wins(
                game, choices, stable_seed("army-study", board.key, row["move"], i), policy_cls=previous
            )
            for i in range(worlds)
        ]
    )
    return dict(
        row,
        new=action_to_json(new),
        wins={
            name: int(outcomes[:, choices.index(a)].sum())
            for name, a in [("city", city), ("dev", dev), ("old", old), ("new", new)]
        },
    )


def chain_turns(row, cache, worlds):
    from .eval_midgame_examples import at_move

    previous = import_module("army_reference.player").BotPlayer
    candidate = import_module("army_candidate.player").BotPlayer
    board = Board(
        row["board"],
        row["seed"],
        row["source"],
        database="" if row["source"] in ("mixed", "v_15", "v_7") else "local",
    )
    game = at_move(board, cache, row["move"])
    hero = game.state.current_color()
    result = Counter()
    for i in range(worlds):
        seed = stable_seed("trade-turn", board.key, row["move"], i)
        root = sampled_game(game, seed)
        rng = Random(seed ^ 0x9156)
        styles = {c: rng.choice(STYLES) if c != hero else "normal" for c in root.state.colors}
        for name, policy in [("old", previous), ("new", candidate)]:
            sim = root.copy()
            sim.random = sim.state.random = Random(seed ^ 0x8644)
            sim.state.players = [policy(c) if c == hero else previous(c) for c in sim.state.colors]
            achieved = set()
            for _ in range(200):
                actor = sim.state.current_player()
                action = styled_decision(styles[actor.color], actor, sim, sim.playable_actions)
                sim.execute(action)
                if action.color == hero:
                    if action.action_type.name == row["build"]:
                        achieved.add("original_build_type")
                    if action.action_type in (T.BUILD_CITY, T.BUILD_SETTLEMENT):
                        achieved.add("point_build")
                    if action.action_type == T.CONFIRM_TRADE:
                        achieved.add("confirmed")
                if action.action_type == T.END_TURN or sim.winning_color():
                    break
            else:
                raise RuntimeError("turn did not finish")
            result.update(name + "_" + item for item in achieved)
    return dict(row, outcomes=dict(result))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("stage", choices=("scan", "decide", "compare", "chains"))
    p.add_argument("--cache", type=Path, required=True)
    p.add_argument("--positions", type=Path, required=True)
    p.add_argument("--chain-positions", type=Path, help="optional second output for scan")
    p.add_argument("--candidate")
    p.add_argument("--output", type=Path)
    p.add_argument("--boards-per-group", type=int, default=16)
    p.add_argument(
        "--city-switches", action="store_true", help="sample only baseline cities changed to a purchase"
    )
    p.add_argument(
        "--changed-only", action="store_true", help="sample changed decisions from the decide stage"
    )
    p.add_argument(
        "--sampling-key", default="sample-army", help="fix a different deterministic position sample"
    )
    p.add_argument("--worlds", type=int, default=12)
    p.add_argument("--workers", type=int, default=5)
    args = p.parse_args()
    if args.stage == "scan":
        collect(args.cache, args.positions, args.workers, args.chain_positions)
        return
    if (
        not args.candidate
        or not args.output
        or min(args.boards_per_group, args.worlds, args.workers) < 1
    ):
        p.error("compare requires --candidate, --output and positive counts")
    rows = sorted(
        (json.loads(line) for line in args.positions.open()),
        key=lambda r: stable_seed(args.sampling_key, r["board"], r["move"]),
    )
    selected, used = defaultdict(list), set()
    if args.changed_only:
        rows = [r for r in rows if r["baseline"] != r["candidate"]]
    if args.city_switches:
        rows = [
            r
            for r in rows
            if r["baseline"][1] == "BUILD_CITY" and r["candidate"][1] == "BUY_DEVELOPMENT_CARD"
        ]
    for r in rows:
        group = r["ratio"] if args.stage == "chains" else r["race"]
        if args.city_switches:
            group = "city changed to development"
        if len(selected[group]) < args.boards_per_group and r["board"] not in used:
            selected[group].append(r)
            used.add(r["board"])
    with TemporaryDirectory() as d:
        export_policy(d, "v_16", "army_reference")
        export_policy(d, args.candidate, "army_candidate")
        sys.path.insert(0, d)
        with ProcessPoolExecutor(args.workers) as pool, args.output.open("w") as f:
            if args.stage == "chains":
                for ratio, group in sorted(selected.items()):
                    counts = Counter()
                    for row in pool.map(
                        partial(chain_turns, cache=args.cache, worlds=args.worlds), group
                    ):
                        counts.update(row["outcomes"])
                        print(json.dumps(row), file=f)
                    print("Rate", ratio, "worlds", len(group) * args.worlds, dict(counts), flush=True)
                return
            if args.stage == "decide":
                by_board = defaultdict(list)
                for row in rows:
                    by_board[row["board"]].append(row)
                kinds = Counter()
                changes = Counter()
                for group in pool.map(
                    partial(apply_candidate, cache=args.cache), by_board.values(), chunksize=4
                ):
                    for row in group:
                        print(json.dumps(row), file=f)
                        if row["baseline"] != row["candidate"]:
                            kinds[row["baseline"][1], row["candidate"][1]] += 1
                            changes[row["race"]] += 1
                print("Action changes", kinds.most_common(), "by Army race", dict(changes))
                return
            for race, group in selected.items():
                cases = list(pool.map(partial(audit, cache=args.cache, worlds=args.worlds), group))
                for case in cases:
                    print(json.dumps(case), file=f)
                print(
                    race,
                    len(cases) * args.worlds,
                    "paired futures",
                    {k: sum(c["wins"][k] for c in cases) for k in ("city", "dev", "old", "new")},
                    sum(c["baseline"] != c["new"] for c in cases),
                    "changes",
                    flush=True,
                )


if __name__ == "__main__":
    main()
