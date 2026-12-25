"""Learn one offer-versus-purchase contrast using local paired reference games."""

import argparse
from collections import Counter, defaultdict
from copy import deepcopy
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
from time import perf_counter
from unittest.mock import patch

import numpy as np

from .goal_ractionlearn import FEATURES, Rproof, contrast, predict
from .goal_arena import Mixed
from .v2stress import BASE, ROOT, read_trace

CACHE = ROOT.parent / "ractionlearn.jsonl"


@dataclass
class Decision:
    index: int
    prompt: int
    board: dict
    view: dict
    hero: str
    events: list
    moves: tuple
    logit: float
    inputs: tuple


def find(index):
    """At most one root per board. Never read the original game's winner."""
    from .hexbridge import local as ref
    from .hexbridge.agent import amounts
    board, frames, _ = read_trace(ROOT / f"{BASE+index}.jsonl.gz")
    prefix = []
    paired = []

    class Spend(Rproof):
        def decide(self, game, actions):
            move = super().decide(game, actions)
            alt = contrast(game, actions, move)
            if not alt:
                return move
            offer = dict(type="proposeTrade", offering=amounts(move.value[:5]),
                         requesting=amounts(move.value[5:10]))
            paired.append((offer, alt[1], alt[2]))
            return alt[0]

    seat = ref.Seat(board, "expert")
    seat.policy = Spend
    for j, frame in enumerate(frames):
        prefix.extend(frame["delta"])
        d, hero = frame["state"], frame["hero"]
        if (d["currentPlayer"] != hero or d["trades"] or d["pendingAction"] or d["isSetupPhase"]
                or d["tradesProposedThisTurn"] or frame["results"]["sites"]["move"]["type"] != "proposeTrade"):
            continue
        alt = seat.decide(d, hero, prefix)
        if paired:
            original, base, x = paired[0]
            if original != frame["results"]["sites"]["move"]:
                raise ValueError("Original price did not reproduce")
            return Decision(index, j, board, d, hero, prefix, (original, alt), base, x)


def pair(root, world, *, policy=None, seed_base=91000000):
    """Only entry action differs. An explicit continuation policy plays all later hero moves."""
    from bots.practice import Normal
    from .hexbridge import local as ref
    from .r_convert_audit import restore

    seed = seed_base + root.index*100 + world
    state, hidden = restore(root.board, root.view, root.events, seed, simulator_history=True)
    field = (Normal, Mixed)[world % 2]
    seat = root.view["turnOrder"].index(root.hero)
    first_turn = root.view["turnNumber"]

    def play(move):
        prefixes = {c.value: [ref.filter_event_for_player(e, c.value) for e in hidden]
                    for c in state.turn_order}
        if prefixes[root.hero] != root.events:
            raise ValueError("Resampling changed the observer's prefix")
        first = True

        class Replay(ref.Seat):
            def decide(self, current, name, history, **kw):
                nonlocal first
                if name in prefixes:
                    history[:0] = prefixes.pop(name)
                if first:
                    if current != root.view or name != root.hero:
                        raise ValueError("Branch opened at the wrong decision")
                    first = False
                    return move
                if name == root.hero:
                    self.policy = policy or (Rproof if current["turnNumber"] == first_turn else Normal)
                return super().decide(current, name, history, **kw)

        with patch.object(ref, "Seat", Replay):
            row = ref.run(seed, "expert", seat, initial=deepcopy(state), matched=True,
                          hero_policy=Normal, rival_policy=field, action_limit=6000)
        if first or row["hero"] != root.hero:
            raise ValueError("Branch never executed")
        return dict(won=int(row["hero"] == row["winner"]), actions=row["actions"],
                    turns=row["turns"], winner=row["winner"])

    return dict(index=root.index, prompt=root.prompt, turn=first_turn, world=world, seed=seed,
                hero=root.hero, field=field.__name__, moves=root.moves, logit=root.logit,
                inputs=root.inputs, result=[play(move) for move in root.moves])


def read(path):
    if not path.exists():
        return {}
    rows = {}
    for line in path.read_text().splitlines():
        row = json.loads(line)
        key = (row["index"], row["world"])
        if key in rows:
            raise ValueError("Duplicate pair")
        rows[key] = row
    return rows


def run(path, start, stop, worlds, seconds):
    begin = perf_counter()
    prior = read(path)
    counts = Counter()
    with path.open("a") as stream:
        for i in range(start, stop):
            marker = prior.get((i,-1))
            if marker and (marker["prompt"] is None or all((i,j) in prior for j in range(worlds))):
                continue
            root = find(i)
            counts["examined"] += 1
            expected = dict(index=i, world=-1, prompt=root.prompt if root else None)
            if marker and expected != marker:
                raise ValueError("Eligibility changed during resume")
            if not marker:
                print(json.dumps(expected), file=stream, flush=True)
            if root:
                counts["eligible"] += 1
                for j in range(worlds):
                    if (i,j) in prior:
                        continue
                    if perf_counter()-begin > seconds:
                        return
                    row = pair(root, j)
                    print(json.dumps(row, separators=(",", ":")), file=stream, flush=True)
                    counts["pairs"] += 1
            if i % 5 == 4:
                print(i+1, counts, round(perf_counter()-begin,1), flush=True)


def split(index):
    return "train" if index < 120 else "validation" if index < 160 else "test"


def grouped(rows, worlds, test_worlds=None):
    """Each board has one decision and a fixed number of paired completions."""
    by_board = defaultdict(list)
    for (i, world), row in sorted(rows.items()):
        if world == -1:
            continue
        if not 0 <= i < 200 or not 0 <= world < 100:
            raise ValueError("Unexpected archive index")
        if world < world_count(i, worlds, test_worlds):
            by_board[i].append(row)
    result = []
    for i, samples in by_board.items():
        expected = world_count(i, worlds, test_worlds)
        if len(samples) != expected:
            raise ValueError(("Incomplete paired decision", i))
        first = samples[0]
        for row in samples:
            if any(row[k] != first[k] for k in ("prompt", "moves", "inputs", "logit", "hero")):
                raise ValueError("Hidden assignment changed a feature or candidate move")
        outcomes = np.array([[a["won"] for a in row["result"]] for row in samples])
        if outcomes.shape != (expected,2) or not np.isin(outcomes, (0,1)).all():
            raise ValueError("Each pair requires both legal outcomes")
        result.append((i, first["logit"], first["inputs"], outcomes.mean(axis=0)))
    return result


def fit(rows, ridge, *, constant=False):
    """A shared baseline with symmetric action effects measured on each board."""
    _, prior, inputs, outcomes = zip(*rows)
    x, y = np.array(inputs), np.array(outcomes).reshape(-1)
    mean = x.mean(axis=0)
    std = np.maximum(x.std(axis=0), 1e-6)
    z = (x-mean)/std if not constant else np.zeros_like(x)
    t = np.tile([-.5, .5], len(rows))
    design = np.column_stack((np.ones(len(y)), np.repeat(prior, 2), t,
                              t[:,None] * np.repeat(z, 2, axis=0)))
    beta = np.zeros(design.shape[1])
    penalty = np.array([.1, .1, .1] + [ridge] * len(FEATURES))
    for _ in range(20):
        p = 1 / (1 + np.exp(-np.clip(design@beta, -30, 30)))
        h = design.T @ (design*(p*(1-p))[:,None]) + np.diag(penalty)
        delta = np.linalg.solve(h, design.T @ (y-p) - penalty * beta)
        beta += delta
        if np.max(abs(delta)) < 1e-9:
            break
    beta[3:] /= std
    beta[2] -= beta[3:] @ mean
    return dict(weights=beta.tolist(), ridge=ridge, constant=constant)


def performance(rows, model, threshold=.02):
    p = np.array([predict(logit, x, model) for _,logit,x,y in rows])
    y = np.array([r[3] for r in rows])
    take = (p[:,1]-p[:,0] >= threshold).astype(int)
    selected = y[np.arange(len(y)),take]
    realized = selected - y[:,0]
    rng = np.random.default_rng(814029)
    draws = rng.choice(realized, (10000,len(rows))).mean(1)
    bins = np.minimum((10*p).astype(int), 9)
    calibration_error = sum(abs((y-p)[bins == b].sum()) for b in range(10)) / y.size
    return dict(boards=len(rows), predicted_offer=p[:,0].mean(), predicted_spend=p[:,1].mean(),
                ece=calibration_error, zero_contrast_mse=np.mean((y[:,1]-y[:,0])**2),
                offer=y[:,0].mean(), spend=y[:,1].mean(), chosen=selected.mean(),
                switches=int(sum(take)), gain=realized.mean(),
                low=np.quantile(draws, .025), high=np.quantile(draws, .975),
                brier=(p*p - 2*y*p + y).mean(),
                loss=-(y*np.log(p)+(1-y)*np.log(1-p)).mean(),
                contrast_mse=np.mean(((p[:,1]-p[:,0]) - (y[:,1]-y[:,0]))**2))


def world_count(index, worlds, test_worlds):
    return test_worlds if test_worlds and split(index) == "test" else worlds


def validate_records(records, worlds, test_worlds=None):
    """Require all root checks and a complete paired outcome for each selected world."""
    if any((i,-1) not in records for i in range(200)):
        raise ValueError("Evaluate all 200 board eligibility checks before reporting")
    needed = set()
    for i in range(200):
        mark = records[i,-1]
        if mark["prompt"] is not None:
            if not isinstance(mark["prompt"], int) or mark["prompt"] < 0:
                raise ValueError("Invalid prompt index")
            needed.update((i,j) for j in range(world_count(i, worlds, test_worlds)))
    available = {k for k in records if k[1] != -1 and k[1] < world_count(k[0], worlds, test_worlds)}
    if available != needed:
        raise ValueError("Missing or extra paired decisions")
    colors = {"red", "blue", "white", "orange"}
    for i,j in sorted(needed):
        row = records[i,j]
        if (row["index"] != i or row["world"] != j or row["seed"] != 91000000 + i*100 + j
                or row["field"] != ("Normal", "Mixed")[j%2]
                or row["prompt"] != records[i,-1]["prompt"] or row["hero"] not in colors):
            raise ValueError("Decision key or role mismatch")
        if (len(row["inputs"]) != len(FEATURES)
                or not np.isfinite([row["logit"], *row["inputs"]]).all()):
            raise ValueError("Invalid action features")
        if (len(row["moves"]) != 2 or row["moves"][0]["type"] != "proposeTrade"
                or row["moves"][1]["type"] not in {"buildCity", "buildSettlement", "buildRoad", "buyDevCard"}):
            raise ValueError("Expected an offer and an affordable purchase")
        if len(row["result"]) != 2:
            raise ValueError("Missing a counterfactual arm")
        for result in row["result"]:
            if (result["winner"] not in colors or result["won"] != int(result["winner"] == row["hero"])
                    or result["turns"] < row["turn"] or result["actions"] < 1):
                raise ValueError("Incomplete or inconsistent game outcome")


def freeze(model, records, worlds, training):
    payload = [records[k] for k in sorted(records) if k[0] in training and 0 <= k[1] < worlds]
    digest = sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    return dict(model, schema="r-action-v1", features=FEATURES, minimum=.02,
                training_boards=len(training), training_pairs=len(payload), training_sha256=digest)


def arm_counts(records, boards, count, model):
    """Counts describe the paired worlds. Bootstrap intervals use decisions instead."""
    stats = defaultdict(Counter)
    for i, logit, inputs, _ in boards:
        p_offer, p_spend = predict(logit,inputs,model)
        take = int(p_spend-p_offer >= .02)
        for j in range(count):
            row = records[i,j]
            offer, spend = (a["won"] for a in row["result"])
            chosen = spend if take else offer
            for group in ("all",row["field"],row["moves"][1]["type"]):
                stats[group].update(pairs=1,offer=offer,spend=spend,selected=chosen,
                                    spend_gains=int(spend>offer),spend_losses=int(spend<offer),
                                    selected_gains=int(chosen>offer),selected_losses=int(chosen<offer))
    return stats


def audit(records, frozen):
    """Check the selected arm via the real filtered decision path, without reading outcomes."""
    from . import goal_ractionlearn as action_model
    from .hexbridge import local as ref

    policy = action_model.trained_candidate(frozen)
    switch = 0
    costs = []
    totals = []
    score_ms = []
    seen = set()
    for (i, world), record in sorted(records.items()):
        if world != 0:
            continue
        board, frames, _ = read_trace(ROOT / f"{BASE+i}.jsonl.gz")
        prompt = record["prompt"]
        view, hero = frames[prompt]["state"], frames[prompt]["hero"]
        events = [e for frame in frames[:prompt+1] for e in frame["delta"]]
        board_id = sha256(json.dumps(board,sort_keys=True).encode()).hexdigest()
        if board_id in seen:
            raise ValueError("A training board was repeated")
        seen.add(board_id)
        actor = ref.Seat(board, "expert")
        actor.policy = policy
        before = len(costs)

        def measured(game, actions, move):
            start = perf_counter()
            pair = contrast(game, actions, move)
            costs.append(1000 * (perf_counter() - start))
            if not pair or tuple(record["inputs"]) != pair[2] or pair[1] != record["logit"]:
                raise ValueError("Live and training features differ")
            return pair

        with patch.object(action_model,"contrast",measured):
            start = perf_counter()
            move = actor.decide(view,hero,events)
            totals.append(1000 * (perf_counter() - start))
        start = perf_counter()
        offer, spend = predict(record["logit"],record["inputs"],frozen)
        score_ms.append(1000 * (perf_counter() - start))
        arm = int(spend-offer >= policy.minimum)
        if len(costs) != before + 1 or move != record["moves"][arm]:
            raise ValueError("Inference selected a different move")
        switch += arm
    return dict(decisions=len(costs), switches=switch,
                quantiles=["p50", "p95", "max"], **{
                    k:np.quantile(v,[.5,.95,1.]).tolist() for k,v in
                    (("actor_ms",totals),("contrast_ms",costs),("score_ms",score_ms))})


def report(path, worlds, final, output=None, test_worlds=None):
    records = read(path)
    validate_records(records, worlds, test_worlds)
    rows = grouped(records, worlds, test_worlds)
    train = [r for r in rows if split(r[0]) == "train"]
    valid = [r for r in rows if split(r[0]) == "validation"]
    test = [r for r in rows if split(r[0]) == "test"]
    choices = []
    for ridge in (8., 32., 128., 512., 2048.):
        scores = performance(valid, fit(train, ridge))
        choices.append((float(scores["contrast_mse"]),ridge))
    print("validation treatment error", sorted(choices))
    if final:
        train = train + valid
    _, ridge = min(choices)
    for constant in (True, False):
        model = fit(train, ridge, constant=constant)
        print("test" if final else "validation", "constant" if constant else "adaptive",
              json.dumps(performance(test if final else valid, model),sort_keys=True))
        print("fit",json.dumps(model))
    frozen = freeze(model, records, worlds, {r[0] for r in train})
    print("training digest", frozen["training_sha256"])
    if final:
        print("held-out pairs",json.dumps(arm_counts(records,test,test_worlds or worlds,model),sort_keys=True))
    if output:
        with output.open("x") as stream:
            json.dump(frozen, stream, sort_keys=True, indent=2)
            stream.write("\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, default=CACHE)
    parser.add_argument("--worlds", type=int, default=4)
    parser.add_argument("--test-worlds", type=int, help="Score additional balanced blocks on the test split only")
    parser.add_argument("--start", type=int, default=0)
    parser.add_argument("--stop", type=int, default=200)
    parser.add_argument("--seconds", type=float, default=1e9)
    parser.add_argument("--run", action="store_true")
    parser.add_argument("--final", action="store_true")
    parser.add_argument("--audit", type=Path, help="Replay decisions with a stored model")
    parser.add_argument("--output", type=Path, help="Export the fitted model to a new file")
    args = parser.parse_args()
    if not (1 <= args.worlds <= 100 and 0 <= args.start < args.stop <= 200):
        parser.error("Use 1–100 worlds and a subset of 200 reference boards")
    if args.test_worlds is not None and (args.run or args.test_worlds % 2 or not args.worlds <= args.test_worlds <= 100):
        parser.error("For scoring, use an even test-world count between the training count and 100")
    if args.audit:
        records = read(args.cache)
        validate_records(records, args.worlds, args.test_worlds)
        print(json.dumps(audit(records, json.loads(args.audit.read_text()))))
    elif args.run:
        run(args.cache, args.start, args.stop, args.worlds, args.seconds)
    else:
        report(args.cache, args.worlds, args.final, args.output, args.test_worlds)
