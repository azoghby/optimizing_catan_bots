"""One matched intervention per archived OpenHex board. Run without credentials."""
import argparse
from math import comb
import json
from pathlib import Path

from catanatron.models.enums import ActionType as T

from .goal_v2sites import Candidate as Sites
from .hexbridge.position import Geometry, xyz
from .r_learn import features
from .v2stress import BASE, ROOT, assignment, read_trace

SELECTOR = "sites_runner_up_v1"
DEFAULT = Path(".local/ladder/relite-audit/draft-pairs.jsonl")


def fold(seed):
    """Keep complete 20-board seat-by-field blocks in one split."""
    i = seed - BASE
    if not 0 <= i < 200:
        raise ValueError("Unknown source")
    return "train" if i < 120 else "validation" if i < 160 else "test"


def alternative(board_map, first, selected, actions, decide):
    """Re-evaluate the normal return menu without the baseline's preferred site."""
    if (len(actions) < 2 or any(a.action_type != T.BUILD_SETTLEMENT for a in actions)
            or selected not in actions or len({a.value for a in actions}) != len(actions)):
        raise ValueError("Invalid return menu")
    remaining = [a for a in actions if a != selected]
    other = decide(remaining)
    if other not in remaining or other.color != selected.color:
        raise ValueError("Alternative outside return menu")
    return other, dict(first=first, a=selected.value, b=other.value,
                       x_a=features(board_map, first, selected.value),
                       x_b=features(board_map, first, other.value), legal=len(actions))


def pair(folder, seed, *, confirm=False):
    from .hexbridge.local import run

    job = assignment(seed-BASE)
    board, frames, archived = read_trace(folder / f"{seed}.jsonl.gz")
    geo = Geometry(board)
    if archived["seed"] != seed:
        raise ValueError("Mismatched archive")
    prior = []
    events = []
    for frame in frames:
        events.extend(frame["delta"])
        move = frame["results"]["sites"]["move"]
        if move["type"] == "placeInitialSettlement":
            prior.append(geo.nodes[xyz(move["vertex"])])
            if len(prior) == 2:
                break
    if len(prior) != 2:
        raise ValueError("Missing second settlement")
    prompt = geo.project(frame["state"], frame["hero"], events).state
    record = {}

    class Intervene(Sites):
        def decide(self, game, playable_actions):
            choice = super().decide(game, playable_actions)
            state = game.state
            if not state.is_initial_build_phase or choice.action_type != T.BUILD_SETTLEMENT:
                return choice
            own = [n for n, (owner, _) in state.board.buildings.items() if owner == self.color]
            if not own:
                if prior[0] != choice.value:
                    raise ValueError("First pick mismatch")
                return choice
            if (record or own != prior[:1] or prior[1] != choice.value
                    or state.action_records != prompt.action_records
                    or state.board.buildings != prompt.board.buildings
                    or state.board.roads != prompt.board.roads):
                raise ValueError("Pre-intervention prefix mismatch")
            other, data = alternative(state.board.map, own[0], choice, playable_actions,
                                      lambda menu: Sites(self.color).decide(game, menu))
            record.update(data)
            return other

    def play(policy):
        return run(seed, "expert", job.seat, hero_policy=policy, rival_policy=job.rivals(),
                   action_limit=6000, matched=True)

    if confirm:
        baseline = play(Sites)
        for key in ("winner", "hero", "actions", "turns", "hero_moves"):
            if baseline[key] != archived[key]:
                raise ValueError(("Control did not reproduce", seed, key))
    trial = play(Intervene)
    if not record or trial["hero"] != archived["hero"]:
        raise ValueError("Missing or mismatched alternate")
    winner_a = int(archived["hero"] == archived["winner"])
    winner_b = int(trial["hero"] == trial["winner"])
    return dict(id=str(seed), seed=seed, fold=fold(seed), field=job.field, seat=job.seat,
                hero=trial["hero"], selector=SELECTOR, **record, winner_a=winner_a,
                winner_b=winner_b, delta=winner_b-winner_a, confirmed=confirm,
                source_revision=archived["revision"], turns_a=archived["turns"],
                turns_b=trial["turns"], hero_max_ms_b=trial["hero_max_ms"])


def validate(row, seed):
    job = assignment(seed-BASE)
    if (row["id"] != str(seed) or row["seed"] != seed or row["fold"] != fold(seed)
            or row["field"] != job.field or row["seat"] != job.seat or row["selector"] != SELECTOR
            or len({row["first"], row["a"], row["b"]}) != 3 or row["legal"] < 2
            or set(row["x_a"]) != set(row["x_b"]) or len(row["x_a"]) != 19
            or any(row[k] not in (0, 1) for k in ("winner_a", "winner_b"))
            or row["delta"] != row["winner_b"] - row["winner_a"]):
        raise ValueError("Invalid pair record")


def collect(folder, output, stop):
    if not 1 <= stop <= 200:
        raise ValueError("Expected a cumulative sample size of 1 to 200")
    output.parent.mkdir(exist_ok=True, parents=True)
    prior = output.read_text().splitlines() if output.exists() else []
    for i, line in enumerate(prior):
        validate(json.loads(line), BASE+i)
    with output.open("a") as stream:
        for i in range(len(prior), stop):
            row = pair(folder, BASE+i, confirm=i < 5)
            validate(row, BASE+i)
            print(json.dumps(row), file=stream, flush=True)
            print(i+1, row["fold"], row["field"], flush=True)


def preference(rows, weights):
    """Score the frozen model's preference between these two sites only."""
    if not rows or len({r["seed"] for r in rows}) != len(rows):
        raise ValueError("Expected distinct boards")
    if len({r["fold"] for r in rows}) != 1:
        raise ValueError("Evaluate one fold at a time")

    def switch(row):
        return sum((row["x_b"][k] - row["x_a"][k])*w for k, w in weights.items()) > 0

    changes = [r for r in rows if switch(r)]
    gains = sum(r["delta"] == 1 for r in changes)
    losses = sum(r["delta"] == -1 for r in changes)
    flips = gains + losses
    tail = sum(comb(flips, i) for i in range(min(gains, losses)+1))
    baseline = sum(r["winner_a"] for r in rows)
    return dict(n=len(rows), sites=baseline, runner_up=sum(r["winner_b"] for r in rows),
                switches=len(changes), wins=baseline+gains-losses, gains=gains, losses=losses,
                delta_pp=100*(gains-losses)/len(rows), paired_p=min(1., 2*tail/2**flips))


def summarize(path, group):
    """Keep the last 40 labels out of all exploratory reporting."""
    if group not in ("train", "validation"):
        raise ValueError("Reserved test fold")
    expected = 120 if group == "train" else 40
    rows = []
    with path.open() as stream:
        for i, line in enumerate(stream):
            if fold(BASE+i) != group:
                continue
            row = json.loads(line)
            validate(row, BASE+i)
            rows.append(row)
            if len(rows) == expected:
                break
    if len(rows) != expected:
        raise ValueError("Incomplete fold")
    from .goal_rlearn import weights
    return preference(rows, weights())


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--folder", type=Path, default=ROOT)
    p.add_argument("--output", type=Path, default=DEFAULT)
    p.add_argument("--stop", type=int, default=200)
    p.add_argument("--summary", choices=("train", "validation"))
    args = p.parse_args()
    if args.summary:
        print(json.dumps(summarize(args.output, args.summary)))
    else:
        collect(args.folder, args.output, args.stop)
