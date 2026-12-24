"""Run sequential learning rounds offline, with two matched outcomes for each decision."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
import subprocess

import numpy as np
from catanatron.models.enums import ActionType as T

from .goal_auctionv21 import Candidate as Champion
from .r_cycle_digest import digest
from .r_draft_pairs import alternative
from .r_feedback import score, update
from .r_learn import SCHEMA


def snapshot(history, prior):
    keys = sorted(prior["weights"])
    if prior["schema"] != SCHEMA or len({r["seed"] for r in history}) != len(history):
        raise ValueError("Wrong input schema or repeated training boards")
    base = np.array([prior["weights"][k] for k in keys])
    w = update(history, base, keys, 400.) if history else base * (3/16)
    return dict(weights=dict(zip(keys, w.tolist())), train_n=len(history), data=digest(history))


FIELDS = ("normal", "mixed", "transfer", "resistant")
# Full seed blocks reserved for the observational prior and its test, R25–33.
RESERVED = tuple(range(2810000, 3610001, 100000))


def validate(row, seed):
    if (row["seed"] != seed or row["seat"] != seed % 4
            or row["field"] != FIELDS[seed//4 % 4]
            or row["winner_a"] not in (0, 1) or row["winner_b"] not in (0, 1)
            or row["a"] == row["b"]):
        raise ValueError("Mismatched board, field, placement or outcome")


def intervention(seed):
    from .goal_arena import Mixed, Normal
    from .hexbridge.local import run
    from .ranked_field import field_for as resistant
    from .v2field import field_for

    seat = seed % 4
    kind = FIELDS[seed//4 % 4]
    rivals = dict(normal=Normal, mixed=Mixed, transfer=field_for(seed, seat),
                  resistant=resistant(seed, seat))[kind]
    row = dict(seed=seed, seat=seat, field=kind)

    class Choose(Champion):
        switch = False

        def decide(self, game, actions):
            move = super().decide(game, actions)
            s = game.state
            if not s.is_initial_build_phase or move.action_type != T.BUILD_SETTLEMENT:
                return move
            own = [n for n, pair in s.board.buildings.items() if pair[0] == self.color]
            if len(own) != 1:
                return move
            other, data = alternative(s.board.map, own[0], move, actions,
                                      lambda menu: Champion(self.color).decide(game, menu))
            if self.switch:
                if any(row[k] != v for k, v in data.items()):
                    raise ValueError("Opening changed before the intervention")
                return other
            row.update(data)
            return move

    class Second(Choose):
        switch = True

    for key, policy in (("a", Choose), ("b", Second)):
        r = run(seed, "expert", seat, hero_policy=policy, rival_policy=rivals,
                matched=True, action_limit=6000)
        row["winner_"+key] = int(r["hero"] == r["winner"])
        row["max_ms_"+key] = r["hero_max_ms"]
    if "x_b" not in row:
        raise ValueError("Missing legal second pick")
    return row


def assess(batch, model):
    keys = sorted(model["weights"])
    w = np.array([model["weights"][k] for k in keys])
    return dict(**score(batch, keys, w), peak_ms=max(max(r["max_ms_a"], r["max_ms_b"]) for r in batch))


def cycle(folder, start, size, rounds, workers):
    if min(rounds, workers, size) < 1 or size % 16 or start % 16:
        raise ValueError("Require positive rounds and balanced blocks of 16")
    if any(start < base + 2048 and start + size*rounds > base for base in RESERVED):
        raise ValueError("Would reuse an opening prior board")
    folder.mkdir(parents=True, exist_ok=True)
    prior = json.loads(Path(__file__).with_name("r_opening_1.json").read_text())
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    config = dict(revision=revision, start=start, size=size, rounds=rounds, schema=SCHEMA,
                  prior=prior["training_sha256"])
    manifest = folder / "plan.json"
    if manifest.exists() and json.loads(manifest.read_text()) != config:
        raise ValueError("Incompatible previous round or changed revision")
    if not manifest.exists():
        manifest.write_text(json.dumps(config, sort_keys=True))
    history, totals = [], []
    original = snapshot([], prior)
    with ProcessPoolExecutor(workers) as pool:
        for i in range(rounds):
            # Save the exact decision rule before generating the next outcome.
            model = snapshot(history, prior)
            frozen = folder / f"model-{i}.json"
            if frozen.exists() and json.loads(frozen.read_text()) != model:
                raise ValueError("Changed training history")
            if not frozen.exists():
                frozen.write_text(json.dumps(model, sort_keys=True))
            path = folder / f"pairs-{i}.jsonl"
            batch = [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []
            seeds = list(range(start + size*i, start + size*(i+1)))
            if [r["seed"] for r in batch] != seeds[:len(batch)]:
                raise ValueError("Incomplete or duplicated prefix")
            for r in batch:
                validate(r, r["seed"])
            with path.open("a") as f:
                for row in pool.map(intervention, seeds[len(batch):]):
                    validate(row, seeds[len(batch)])
                    print(json.dumps(row), file=f, flush=True)
                    batch.append(row)
            metrics = dict(round=i, train=len(history), learned=assess(batch, model),
                           static=assess(batch, original), batch=digest(batch))
            print(json.dumps(metrics), flush=True)
            totals.append(metrics)
            (folder / "metrics.json").write_text(json.dumps(totals, indent=2))
            history.extend(batch)
    # This final snapshot has seen every round and has no prospective score yet.
    (folder / "next.json").write_text(json.dumps(snapshot(history, prior), sort_keys=True))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("folder", type=Path)
    p.add_argument("--start", type=int, required=True)
    p.add_argument("--size", type=int, default=160)
    p.add_argument("--rounds", type=int, default=4)
    p.add_argument("--workers", type=int, default=3)
    cycle(**vars(p.parse_args()))
