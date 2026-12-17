"""Re-evaluate archived training decisions against v17 in matched worlds."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json

from catanatron.serialization import action_to_json
from bots.midgame_policy import options
from experiments.midgame_world import branch_wins
from .eval_midgame_corpus import Board, stable_seed
from .eval_midgame_examples import at_move
from .v18_corpus import ARCHIVE, ROOT, split_for_seed

OUT = ROOT / "v18"
OLD = ROOT / "midgame-study"


def label(task):
    row, worlds = task
    board = Board(row["board"], row["seed"], row["source"])
    game = at_move(board, OLD / "cache", row["move"])
    player = game.state.current_player()
    if player.color.name != row["seat"]:
        raise ValueError("Replay seat mismatch")
    baseline = player.decide(game, game.playable_actions)
    choices = options(game, baseline)
    if not choices:
        return None
    moves = [a for a, _ in choices]
    paired = [branch_wins(game, moves, stable_seed("v18", board.seed, row["move"], i))
              for i in range(worlds)]
    return dict(board=board.key, source=board.source, seed=board.seed, move=row["move"],
                samples=worlds, paired=paired, options=[
                    dict(action=action_to_json(a), kind=a.action_type.name,
                         features=list(f), wins=sum(w[i] for w in paired))
                    for i, (a, f) in enumerate(choices)])


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--limit", type=int, default=48)
    ap.add_argument("--worlds", type=int, default=4)
    ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args()
    if min(vars(args).values()) < 1:
        ap.error("Counts must be positive")
    output = OUT / "labels.jsonl"
    done = {}
    if output.exists():
        for line in output.read_text().splitlines():
            r = json.loads(line)
            done[r["board"], r["move"]] = r["samples"]
    rows = (json.loads(line) for line in (OUT / "positions.jsonl").read_text().splitlines())
    selected = [r for r in rows if r["source"] in ARCHIVE
                and split_for_seed(r["seed"]) == "train"][:args.limit]
    tasks = [(r, args.worlds) for r in selected
             if done.get((r["board"], r["move"]), 0) < args.worlds]
    with ProcessPoolExecutor(args.workers) as pool, output.open("a") as stream:
        for result in pool.map(label, tasks):
            if result:
                print(json.dumps(result), file=stream, flush=True)


if __name__ == "__main__":
    main()
