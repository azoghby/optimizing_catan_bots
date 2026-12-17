"""Produce matched training labels from games played by a frozen challenger."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
import os
from pathlib import Path
from random import Random
import sys

from catanatron import Game, Color
from catanatron.game import TURNS_LIMIT
from catanatron.models.enums import ActionType as T
from catanatron.serialization import action_to_json
from catanatron.state_functions import get_actual_victory_points

from bots.midgame_policy import options
from bots.v18 import BotPlayer, Champion, MODEL
from experiments.midgame_world import branch_wins
from .eval_midgame_corpus import stable_seed
from .v18_corpus import split_for_seed
from .v18_gate import check_block
from .v18_league import freeze_model


def training_seeds(start, games):
    seeds = []
    for seed in range(start, 20_000_000):
        if split_for_seed(seed) == "train":
            seeds.append(seed)
            if len(seeds) == games:
                return seeds
    raise ValueError("Not enough training seeds in the self-play range")


def replace_sample(rng, sampling, count, disagreements, changed):
    """Keep a uniform reservoir, switching to overrides when one first occurs."""
    if sampling == "disagreement" and disagreements:
        return changed and rng.randrange(disagreements) == 0
    return rng.randrange(count) == 0


def selfplay(task):
    seed, worlds, digest, sampling = task
    if split_for_seed(seed) != "train":
        raise ValueError("Self-play requires a training seed")
    rng = Random(stable_seed("reservoir", seed))
    game = Game([BotPlayer(c) for c in Color], seed=seed)
    count = disagreements = 0
    while game.winning_color() is None and game.state.num_turns < TURNS_LIMIT:
        player = game.state.current_player()
        action = player.decide(game, game.playable_actions)
        if (3 <= get_actual_victory_points(game.state, player.color) <= 7
                and any(a.action_type == T.END_TURN for a in game.playable_actions)):
            # Anchor choices to the champion just as in normal v18 inference.
            base = Champion(player.color).decide(game, game.playable_actions)
            choices = options(game, base)
            if choices:
                count += 1
                changed = action != base
                disagreements += int(changed)
                if replace_sample(rng, sampling, count, disagreements, changed):
                    chosen = game.copy(), choices, action, len(game.state.action_records)+1
        game.execute(action)
    if game.winning_color() is None or not count:
        raise ValueError(f"No complete eligible game for seed {seed}")
    # Selection uses only the two decisions, never the game outcome.
    position, choices, action, move = chosen
    moves = [a for a, _ in choices]
    paired = [branch_wins(position, moves, stable_seed("selfplay", seed, move, i),
                          policy_cls=BotPlayer) for i in range(worlds)]
    return dict(source="v18_selfplay", board=f"v18-{seed}", seed=seed, move=move,
                parent_sha256=digest, eligible=count, played=action_to_json(action),
                sampling=sampling, disagreements=disagreements,
                paired=paired, samples=worlds, options=[
                    dict(action=action_to_json(a), kind=a.action_type.name,
                         features=list(f), wins=sum(w[i] for w in paired))
                    for i, (a, f) in enumerate(choices)])


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--start", type=int, required=True)
    ap.add_argument("--games", type=int, default=32)
    ap.add_argument("--worlds", type=int, default=4)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--model", type=Path, default=MODEL)
    ap.add_argument("--sampling", choices=("uniform", "disagreement"), default="uniform",
                    help="Prefer moves where the parent changed v17's action")
    args = ap.parse_args()
    if not 19_000_000 <= args.start < 20_000_000 or min(args.games, args.workers, args.worlds) < 1:
        ap.error("Use a start in [19000000, 20000000) and positive counts")
    seeds = training_seeds(args.start, args.games)
    digest = sha256(args.model.read_bytes()).hexdigest()
    path = MODEL.parent / f"selfplay-{args.start}.jsonl"
    completed = []
    if path.exists():
        for line in path.read_text().splitlines():
            row = json.loads(line)
            if row.get("sampling", "uniform") != args.sampling:
                ap.error("Choose another block for a different sampling strategy")
            if row["parent_sha256"] != digest or row["samples"] != args.worlds:
                ap.error("This block already uses a different parent or sample count")
            completed.append(row["seed"])
    if completed != seeds[:len(completed)]:
        ap.error("Existing file does not match requested prefix")
    if len(completed) < len(seeds):
        check_block(MODEL.parent, seeds[len(completed)], seeds[-1] - seeds[len(completed)] + 1)
        tasks = [(s, args.worlds, digest, args.sampling) for s in seeds[len(completed):]]
        with ProcessPoolExecutor(args.workers, initializer=freeze_model,
                                 initargs=(args.model.resolve(), digest)) as pool, path.open("a") as out:
            for row in pool.map(selfplay, tasks):
                print(json.dumps(row), file=out, flush=True)
    print(path, len(seeds), digest)


if __name__ == "__main__":
    if os.environ.get("PYTHONHASHSEED") != "0":
        os.execve(sys.executable, sys.orig_argv, {**os.environ, "PYTHONHASHSEED": "0"})
    main()
