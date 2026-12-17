"""Screen several focal policies on identical boards, seats and opponent mixes."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from importlib import import_module
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from catanatron import Color, Game
from catanatron.models.player import Player

from bots.v18 import MODEL, BotPlayer, load_model
from bots.v18_offers import TRADE_MODEL
from versions import RELEASES, export_policy
from .v18_gate import V17, TABLES, check_block, latency, play, summarize

LINEUPS = TABLES + (("v_7", "v_15", "v_16"),)
POLICIES = {
    "v18": ("bots.v18", "BotPlayer"),
    "advanced": ("bots.v20", "Advanced"),
    "expert": ("bots.v20", "Expert"),
    "fast": ("bots.v20", "Fast"),
    "negotiator": ("bots.v19", "Negotiator"),
    "combined": ("bots.v19", "Combined"),
    "forecast": ("bots.v19", "BotPlayer"),
    "sites": ("bots.v19", "Sites"),
    "trades": ("bots.v19", "Trades"),
    "offers": ("bots.v18_offers", "BotPlayer"),
    "planning": ("bots.v18_plan", "BotPlayer"),
    "opening": ("bots.v18_phases", "OpeningPlayer"),
    "endgame": ("bots.v18_phases", "EndgamePlayer"),
}


def schedule(index, practice_only=False):
    if practice_only:
        return 0, index % 4, LINEUPS[0]
    block, table = divmod(index, len(LINEUPS))
    rotation, seat = divmod(block, 4)
    opponents = LINEUPS[table]
    offset = rotation % 3
    return table, seat, opponents[offset:] + opponents[:offset]


class ReferencePlayer(BotPlayer):
    LABEL = "v18 earlier checkpoint"


class ChallengerPlayer(BotPlayer):
    LABEL = "v18 additional challenger"


def freeze_model(path, digest, reference=None, reference_digest=None,
                 challenger=None, challenger_digest=None):
    load_model.cache_clear()
    for cls, source, expected in ((BotPlayer, path, digest),
                                  (ReferencePlayer, reference, reference_digest),
                                  (ChallengerPlayer, challenger, challenger_digest)):
        if source is None:
            continue
        if sha256(source.read_bytes()).hexdigest() != expected:
            raise RuntimeError("Model changed before worker start")
        cls.model_path = source
        load_model(source)


def run_board(task):
    index, seed, names, practice_only = task
    table, seat, styles = schedule(index, practice_only)
    colors = Game([Player(c) for c in Color], seed=seed).state.colors
    actor = colors[seat]
    rivals = {colors[(seat+i+1) % 4]: style for i, style in enumerate(styles)}
    history = {s: import_module("_league_" + s + ".player").BotPlayer
               for s in styles if s in RELEASES}
    policies = {"v17": V17}
    for name in names:
        if name == "reference":
            policies[name] = ReferencePlayer
            continue
        if name == "challenger":
            policies[name] = ChallengerPlayer
            continue
        module, attr = POLICIES[name]
        policies[name] = getattr(import_module(module), attr)
    winners, times, traces = {}, {}, {}
    for name, cls in policies.items():
        traces[name] = []
        winners[name], times[name] = play(seed, actor, rivals, cls, historical=history,
                                           moves=traces[name])
    # Compare only up to the first divergence. Later decisions use different states.
    changes = {}
    for name in names:
        base = "v17" if name == "v18" else "v18"
        changes[name] = next(([a.action_type.name, b.action_type.name]
                              for a, b in zip(traces[base], traces[name]) if a != b), None)
        if changes[name] is None and (winners[name] != winners[base]
                                      or len(traces[base]) != len(traces[name])):
            raise RuntimeError("Unmatched opponent randomness")
    return dict(seed=seed, table=table, seat=seat, opponents=styles, actor=actor.value,
                winners=winners, first_changes=changes), times


def comparison(rows, base, name):
    paired = [dict(actor=r["actor"], v17_winner=r["winners"][base],
                   v18_winner=r["winners"][name]) for r in rows]
    result = summarize(paired)
    result["baseline_wins"] = result.pop("v17_wins")
    result["candidate_wins"] = result.pop("v18_wins")
    return result


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--start", type=int, required=True)
    ap.add_argument("--boards", type=int, default=48)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--variants", nargs="*", choices=list(POLICIES)[1:], default=["offers", "planning", "opening", "endgame"])
    ap.add_argument("--model", type=Path, default=MODEL)
    ap.add_argument("--reference", type=Path, help="Also seat a second frozen midgame checkpoint")
    ap.add_argument("--challenger", type=Path, help="Test another child on the same boards as the reference")
    ap.add_argument("--practice-only", action="store_true", help="Face three v17 bots, rotating the focal seat")
    args = ap.parse_args()
    if args.boards < 1 or args.boards % 16 or args.workers < 1 or args.start < 0:
        ap.error("Use positive workers, nonnegative start and a positive multiple of 16 boards")
    names = ["v18", *dict.fromkeys(args.variants)]
    reference = args.reference.resolve() if args.reference else None
    reference_digest = None
    if reference:
        names.append("reference")
        reference_digest = sha256(reference.read_bytes()).hexdigest()
    challenger = args.challenger.resolve() if args.challenger else None
    challenger_digest = None
    if challenger:
        names.append("challenger")
        challenger_digest = sha256(challenger.read_bytes()).hexdigest()
    check_block(MODEL.parent, args.start, args.boards)
    digest = sha256(args.model.read_bytes()).hexdigest()
    if {"advanced", "expert", "fast"}.intersection(names):
        from bots.v20_trade import MODELS
        if digest != sha256((MODELS / "fast.json").read_bytes()).hexdigest():
            ap.error("For v20 use --model bots/models/fast.json")
    trade_digest = sha256(TRADE_MODEL.read_bytes()).hexdigest() if {"offers", "negotiator", "combined"}.intersection(names) else None
    rows = []
    timing = {n: Counter() for n in ["v17", *names]}
    with TemporaryDirectory() as home:
        for label in (() if args.practice_only else LINEUPS[-1]):
            export_policy(home, RELEASES[label], "_league_" + label)
        sys.path.insert(0, home)
        try:
            with ProcessPoolExecutor(args.workers, initializer=freeze_model,
                                     initargs=(args.model.resolve(), digest, reference, reference_digest,
                                               challenger, challenger_digest)) as pool:
                tasks = ((i, args.start+i, names, args.practice_only) for i in range(args.boards))
                for row, hist in pool.map(run_board, tasks):
                    rows.append(row)
                    for name, counts in hist.items():
                        timing[name].update(counts)
        finally:
            sys.path.remove(home)
    if sha256(args.model.read_bytes()).hexdigest() != digest:
        raise RuntimeError("Model changed during evaluation")
    if reference and sha256(reference.read_bytes()).hexdigest() != reference_digest:
        raise RuntimeError("Reference changed during evaluation")
    if challenger and sha256(challenger.read_bytes()).hexdigest() != challenger_digest:
        raise RuntimeError("Challenger changed during evaluation")
    if trade_digest and sha256(TRADE_MODEL.read_bytes()).hexdigest() != trade_digest:
        raise RuntimeError("Trade model changed during evaluation")
    results = {}
    for name in names:
        base = "v17" if name == "v18" else "v18"
        results[name] = dict(
            baseline=base, summary=comparison(rows, base, name),
            changed_boards=sum(r["first_changes"][name] is not None for r in rows),
            vs_v17=comparison(rows, "v17", name),
            by_table=[comparison([r for r in rows if r["table"] == t], base, name)
                      for t in range(1 if args.practice_only else len(LINEUPS))],
            by_seat=[comparison([r for r in rows if r["seat"] == s], base, name)
                     for s in range(4)])
        print(name, base, results[name]["changed_boards"], results[name]["summary"])
    report = dict(screening_only=True, practice_only=args.practice_only,
                  trade_sha256=trade_digest, model_sha256=digest,
                  reference_sha256=reference_digest, challenger_sha256=challenger_digest,
                  results=results, boards=rows,
                  latency={n: latency(h) for n, h in timing.items()})
    if reference and challenger:
        report["challenger_vs_reference"] = comparison(rows, "reference", "challenger")
    with (MODEL.parent / f"league-{args.start}.json").open("x") as out:
        json.dump(report, out, indent=2)
    if any(r["summary"]["incomplete_pairs"] for r in results.values()):
        raise SystemExit("Unfinished games")


if __name__ == "__main__":
    if os.environ.get("PYTHONHASHSEED") != "0":
        os.execve(sys.executable, sys.orig_argv, {**os.environ, "PYTHONHASHSEED": "0"})
    main()
