"""Accumulate paired counterfactuals, learn a policy, and challenge the local champion."""
import argparse
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
import fcntl
from importlib import import_module
import json
from pathlib import Path
from random import Random
import sys
from tempfile import TemporaryDirectory

import numpy as np
from catanatron import Color, Game
from catanatron.game import TURNS_LIMIT
from catanatron.models.player import Player
from .eval_midgame_corpus import stable_seed
from .eval_midgame_gate import evaluate, report as report_gate, TABLES
from .eval_self_review import paired_p
from experiments.midgame_world import branch_wins
from bots.replay_learning import BASE, STORE, decision_pair, learned_seat
from versions import export_policy



def sample_board(task):
    seed, rules, worlds = task
    base = import_module("frozen_v_17.player").BotPlayer
    learner = learned_seat(base, rules)
    game = Game([learner(c) for c in Color], seed=seed)
    rng = Random(stable_seed("learning-sample", seed))
    picks, counts = {}, defaultdict(int)
    while not game.winning_color():
        seat = game.state.current_player()
        # Obtain the frozen proposal once. Apply the learning policy exactly as at the table.
        action = base.decide(seat, game, game.playable_actions)
        pair = decision_pair(game, action, game.playable_actions)
        if pair:
            key, alternative = pair
            counts[key] += 1
            if rng.randrange(counts[key]) == 0:
                picks[key] = game.copy(), action, alternative
            if key in rules:
                action = alternative
        game.execute(action)
        if game.state.num_turns >= TURNS_LIMIT and not game.winning_color():
            raise RuntimeError(f"Unfinished training game {seed}")
    rows = []
    for key, (pos, proposed, alternative) in picks.items():
        pos.state.players = [Player(c) for c in pos.state.colors]
        gained = lost = 0
        for i in range(worlds):
            old, new = branch_wins(pos, [proposed, alternative], stable_seed("learn-world", seed, key, i),
                                   policy_cls=learner)
            gained += int(new > old)
            lost += int(old > new)
        rows.append(dict(board=seed, move=len(pos.state.action_records)+1, key=key,
                         worlds=worlds, gained=gained, lost=lost))
    return rows


def fit(rows):
    """One sampled decision per board and context. Each board has equal weight."""
    groups = defaultdict(dict)
    # A repeated review can sample the same board again. Select a representative
    # without consulting its outcomes, and never count that board twice per rule.
    for row in sorted(rows, key=lambda r: (stable_seed(r["board"], r["move"]), r["worlds"])):
        groups[row["key"]][row["board"]] = (row["gained"] - row["lost"]) / row["worlds"]
    rules = []
    estimates = {}
    for key, boards in sorted(groups.items()):
        values = list(boards.values())
        mean = float(np.mean(values))
        rng = np.random.default_rng(stable_seed("fit", key))
        # Cap temporary allocations as the archive grows over many rounds.
        chunk = max(1, min(4000, 250_000 // len(values)))
        means = [rng.choice(values, (min(chunk, 4000-i), len(values))).mean(axis=1)
                 for i in range(0, 4000, chunk)]
        low = float(np.quantile(np.concatenate(means), .025))
        estimates[key] = dict(boards=len(values), gain=mean, lower=low)
        if len(values) >= 8 and low > 0:
            rules.append(key)
    return rules, estimates


def write_json(path, data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2) + "\n")
    tmp.replace(path)


def export_seat(directory, name, rules):
    folder = Path(directory, "frozen_" + name)
    folder.mkdir()
    (folder / "__init__.py").touch()
    (folder / "player.py").write_text("from frozen_v_17.player import BotPlayer as Base\n"
                                      "from bots.replay_learning import learned_seat\n"
                                      f"BotPlayer = learned_seat(Base, {rules!r})\n")


def run_round(store, history, games, worlds, gate_boards, workers):
    index = len(history) + 1
    folder = store / f"round-{index:05d}"
    folder.mkdir(exist_ok=True)
    previous = history[-1]["candidate"] if history else []
    champion = history[-1]["champion"] if history else []
    # Blocks have distinct ranges even if the user changes batch sizes between rounds.
    start = 10_000_000 + index * 100_000
    path = folder / "training.json"
    with TemporaryDirectory() as directory:
        export_policy(directory, BASE, "frozen_v_17")
        sys.path.insert(0, directory)
        try:
            if path.exists():
                batch = json.loads(path.read_text())
                if (games, worlds, gate_boards) != tuple(batch["settings"]):
                    raise ValueError(f"Resume unfinished round with settings {batch['settings']}")
            else:
                with ProcessPoolExecutor(workers) as pool:
                    groups = pool.map(sample_board, ((s, previous, worlds) for s in range(start, start + games)))
                    rows = [row for group in groups for row in group]
                review_rows = [row for path in sorted((store / "reviews").glob("*.json"))
                               for row in json.loads(path.read_text())]
                batch = dict(settings=[games, worlds, gate_boards], rows=rows, reviews=review_rows)
                write_json(path, batch)
            rows = []
            for prior in range(1, index):
                rows.extend(json.loads((store / f"round-{prior:05d}" / "training.json").read_text())["rows"])
            rows.extend(batch["rows"])
            rows.extend(batch.get("reviews", []))
            candidate, estimates = fit(rows)
            print(f"Round {index}: {len(batch['rows'])} new paired positions, {len(rows)} cumulative. "
                  f"Learned purchase rules: {candidate}", flush=True)
            evaluation = None
            if candidate != champion:
                for name in {n for table in TABLES for n, _ in table} - {"upstream_weighted_random", "v_17"}:
                    export_policy(directory, name, "frozen_" + name)
                export_seat(directory, "champion", champion)
                export_seat(directory, "candidate", candidate)
                refs = ("v_17", "champion")
                with ProcessPoolExecutor(workers) as pool:
                    matches = list(pool.map(evaluate, ((i, start+50000+i, "candidate", refs, "player")
                                                       for i in range(gate_boards))))
                passed = report_gate(matches, refs)
                wins = [m[2] for m in matches]
                gained = sum(w == 1 and c == 0 for _, c, w in wins)
                lost = sum(w == 0 and c == 1 for _, c, w in wins)
                alpha = .05 / (index * (index + 1))
                promoted = passed and paired_p(gained, lost) <= alpha
                evaluation = dict(first_seed=start+50000, wins=wins, gained=gained, lost=lost,
                                  alpha=alpha, promoted=promoted)
                if promoted:
                    champion = candidate
            result = dict(round=index, base=BASE, training_policy=previous, candidate=candidate,
                          champion=champion, estimates=estimates, evaluation=evaluation)
            write_json(folder / "result.json", result)
            print("Live champion rules:", champion, flush=True)
            return result
        finally:
            sys.path.remove(directory)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--review-report", type=Path, action="append", default=[],
                   help="also learn from an existing v_17 self-play JSON report")
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--rounds", type=int, default=1)
    mode.add_argument("--continuous", action="store_true", help="start new rounds until interrupted")
    p.add_argument("--games", type=int, default=48)
    p.add_argument("--worlds", type=int, default=6)
    p.add_argument("--gate-boards", type=int, default=360)
    p.add_argument("--workers", type=int, default=5)
    args = p.parse_args()
    if min(args.rounds, args.games, args.worlds, args.workers) < 1 or args.games > 50000:
        p.error("positive counts required, with at most 50000 source games per round")
    if not 360 <= args.gate_boards <= 50000 or args.gate_boards % 12:
        p.error("use 360–50000 gate boards in multiples of 12 for balanced seats and tables")
    STORE.mkdir(parents=True, exist_ok=True)
    with (STORE / "lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            p.exit(1, "Another replay learner is using the same history.\n")
        from bots.replay_labels import save_review_labels
        for path in args.review_report:
            save_review_labels(json.loads(path.read_text()), STORE)
        history = [json.loads(p.read_text()) for p in sorted(STORE.glob("round-*/result.json"))]
        stop = len(history) + args.rounds
        while args.continuous or len(history) < stop:
            history.append(run_round(STORE, history, args.games, args.worlds, args.gate_boards, args.workers))


if __name__ == "__main__":
    main()
