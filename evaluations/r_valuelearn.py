"""Offline only. Estimate four-seat win probabilities from filtered turn-end views."""

import argparse
from collections import Counter
from dataclasses import dataclass
import gzip
import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
from catanatron.models.board import Board
from catanatron.models.enums import RESOURCES

from bots.v22_value import design, weights
from bots.v20_public import WEIGHTS
from .hexbridge.position import DEV, Geometry, color, cube, xyz
from .hexbridge.replay import BUILD_COSTS
from .v20_value_fit import predict

ROOT = Path(__file__).resolve().parents[1] / ".local"
DATA = ROOT / "ladder"
ORDER = ("red", "blue", "white", "orange")
PUBLIC_DEV = {"knightPlayed": "knight", "monopolyPlayed": "monopoly",
              "roadBuildingPlayed": "roadBuilding", "yearOfPlentyPlayed": "yearOfPlenty"}


@dataclass
class GameRows:
    group: str
    domain: str
    split: str
    winner: int
    rows: np.ndarray


class Ledger:
    """Replay public actions and the observer's own cards. Never infer a rival hand."""

    def __init__(self, board, order, observer):
        self.geometry = Geometry(board)
        self.board = Board(self.geometry.map)
        self.order = tuple(order)
        self.hero = observer
        self.sizes = Counter()
        self.dev_sizes = Counter()
        self.hand, self.dev = Counter(), Counter()
        self.knights, self.points = Counter(), Counter()
        self.bank = Counter({r.lower(): 19 for r in RESOURCES})
        self.road = self.army = None
        self.traffic = {name: Counter() for name in order}

    def transfer(self, name, amounts, sign=1, *, bank=False):
        cards = Counter(amounts)
        self.sizes[name] += sign * sum(cards.values())
        for r, count in cards.items():
            if name == self.hero:
                self.hand[r] += sign * count
            if bank:
                self.bank[r] -= sign * count

    def apply(self, event):
        k, c = event["type"], event.get("player")
        board = self.board
        if k in BUILD_COSTS:
            self.transfer(c, BUILD_COSTS[k], -1, bank=True)
        if k in ("setupSettlementPlaced", "settlementBuilt", "cityBuilt"):
            node = self.geometry.nodes[xyz(event["vertex"])]
            if k == "cityBuilt":
                board.build_city(color(c), node)
            else:
                board.build_settlement(color(c), node, k == "setupSettlementPlaced")
            self.points[c] += 1
        elif k in ("setupRoadPlaced", "roadBuilt", "freeRoadPlaced"):
            board.build_road(color(c), self.geometry.edge(event))
        elif k == "longestRoadAwarded":
            self.road = c
        elif k == "largestArmyAwarded":
            self.army = c
        elif k == "devCardBought":
            self.dev_sizes[c] += 1
            if c == self.hero:
                self.dev[event["card"]] += 1
        elif k == "resourceStolen":
            victim = event["target"]
            self.sizes[c] += 1
            self.sizes[victim] -= 1
            if self.hero in (c, victim):
                self.hand[event["resource"]] += 1 if self.hero == c else -1
        elif k == "resourcesProduced":
            for name, cards in event["production"].items():
                self.transfer(name, cards, bank=True)
        elif k in ("setupResourcesGranted", "yearOfPlentyPlayed"):
            self.transfer(c, event["resources"], bank=True)
        elif k == "resourcesDiscarded":
            self.transfer(c, event["resources"], -1, bank=True)
        elif k == "monopolyPlayed":
            for victim, n in event["collected"].items():
                self.transfer(c, {event["resource"]: n})
                self.transfer(victim, {event["resource"]: n}, -1)
        elif k in ("tradeExecuted", "bankTradeExecuted"):
            pay, take = event["offering"], event["requesting"]
            self.transfer(c, pay, -1, bank=k == "bankTradeExecuted")
            self.transfer(c, take, bank=k == "bankTradeExecuted")
            if k == "tradeExecuted":
                other = event["partner"]
                self.transfer(other, take, -1)
                self.transfer(other, pay)
                margin = sum(take.values()) - sum(pay.values())
                for name, gain in ((c, margin), (other, -margin)):
                    self.traffic[name]["deals"] += 1
                    self.traffic[name]["margin"] += gain
        elif k == "playerLeft":
            raise ValueError("Departures unsupported")
        if k in ("knightPlayed", "robberMoved"):
            board.robber_coordinate = cube(event["hex"])
        if k in PUBLIC_DEV:
            self.dev_sizes[c] -= 1
            self.knights[c] += int(k == "knightPlayed")
            if c == self.hero:
                self.dev[PUBLIC_DEV[k]] -= 1

    def snapshot(self):
        """Public rivals have anonymous counts stored in one bucket of each kind."""
        if (min((*self.sizes.values(), *self.dev_sizes.values(), *self.bank.values(),
                 *self.hand.values(), *self.dev.values())) < 0
                or sum(self.sizes.values()) + sum(self.bank.values()) != 95
                or sum(self.hand.values()) != self.sizes[self.hero]
                or sum(self.dev.values()) != self.dev_sizes[self.hero]):
            raise ValueError("Impossible filtered prefix")
        board = self.board
        board.road_color = color(self.road) if self.road else None
        board.road_length = max(board.road_lengths.values(), default=0)
        seats = tuple(map(color, self.order))
        data = {}
        for i, c in enumerate(self.order):
            key = f"P{i}_"
            hand = self.hand if c == self.hero else Counter(wood=self.sizes[c])
            dev = self.dev if c == self.hero else Counter(knight=self.dev_sizes[c])
            for r in RESOURCES:
                data[key + r + "_IN_HAND"] = hand[r.lower()]
            for face, kind in DEV.items():
                data[key + kind + "_IN_HAND"] = dev[face]
            data[key + "VICTORY_POINTS"] = self.points[c] + 2 * ((self.road == c) + (self.army == c))
            data[key + "HAS_ARMY"] = self.army == c
            data[key + "LONGEST_ROAD_LENGTH"] = board.road_lengths[color(c)]
            data[key + "PLAYED_KNIGHT"] = self.knights[c]
        return SimpleNamespace(board=board, colors=seats, color_to_index={c:i for i,c in enumerate(seats)},
                               player_state=data, current_turn_index=(self.order.index(self.hero) + 1) % 4,
                               resource_freqdeck=[self.bank[r.lower()] for r in RESOURCES])

    def check(self, frame):
        """Verify against actual filtered observations before accepting training rows."""
        if Counter(frame["hand"]) != self.hand or Counter(frame["dev"]) != self.dev:
            raise ValueError("Acting seat inventory mismatch")
        if (self.road, self.army) != (frame["road"], frame["army"]):
            raise ValueError("Award mismatch")
        for c in self.order:
            observed = [self.sizes[c], self.dev_sizes[c], self.board.road_lengths[color(c)], self.knights[c]]
            if observed != frame["players"][c]:
                raise ValueError(("Public mismatch", c, observed, frame["players"][c]))
        if "bank" in frame and self.bank != Counter(frame["bank"]):
            raise ValueError("Bank mismatch")


def collect(board, order, observer, events, checks=None):
    """A snapshot follows the observer's turn, before any opponent roll."""
    ledger = Ledger(board, order, observer)
    rows = []
    for index, event in enumerate(events):
        if event["type"] == "turnEnded" and event.get("player") == observer:
            if checks is not None:
                ledger.check(checks[index])
            state = ledger.snapshot()
            public = design(state, color(observer))
            if 4 <= max(row[0] for row in public) <= 8:
                activity = [[ledger.traffic[c]["deals"], ledger.traffic[c]["margin"]] for c in order]
                rows.append(np.column_stack((public, activity)))
        else:
            ledger.apply(event)
    return rows


def stress(i):
    from .v2stress import BASE, read_trace
    board, frames, result = read_trace(DATA / f"v2stress/{BASE + i}.jsonl.gz")
    hero = result["hero"]
    events, checks = [], {}
    for f in frames:
        events.extend(f["delta"])
        if f["results"]["sites"]["move"]["type"] != "endTurn":
            continue
        view = f["state"]
        seats = {p["color"]:p for p in view["players"]}
        me = seats[hero]
        sizes = {c: [p.get("handSize", sum(p["hand"].values())),
                     p.get("devCardCount", sum(p["devCards"].values())),
                     p["longestRoadLength"], p["playedDevCards"].get("knight", 0)]
                 for c,p in seats.items()}
        checks[len(events)] = dict(hand=me["hand"], dev=me["devCards"], players=sizes,
                                   road=view["longestRoadPlayer"], army=view["largestArmyPlayer"],
                                   bank=view["bank"])
    if len(events) in checks:
        events.append({"type":"turnEnded", "player":hero})
    rows = collect(board, ORDER, hero, events, checks)
    split = "train" if i < 120 else "validation" if i < 160 else "test"
    return GameRows(str(BASE + i), "stress", split, ORDER.index(result["winner"]), np.array(rows))


def paired(i, arm):
    from .hexbridge import local
    seed = 98530000 + i
    path = DATA / f"valueaudit/{seed}-{arm}.json.gz"
    with gzip.open(path, "rt") as handle:
        doc = json.load(handle)
    result = doc["result"]
    game = local.GameState.new_game(local.GameConfig(), local.generate_standard_board(seed),
                                   list(local.PlayerColor))
    board = local.convert_state_field_names(local.to_json(game))["board"]
    checks = {f["at"]:f for f in doc["frames"] if f["move"]["type"] == "endTurn"}
    rows = collect(board, ORDER, result["hero"], doc["events"], checks)
    split = "train" if i < 64 else "validation" if i < 80 else "test"
    return GameRows(str(seed), "paired", split, ORDER.index(result["winner"]), np.array(rows))


def public_game(path):
    from .hexbridge import local
    doc = json.loads(path.read_text())
    order = tuple(doc["turnOrder"])
    if (doc["status"] != "completed" or len(order) != 4 or doc["config"]["victoryPoints"] != 10
            or any(e["type"] == "playerLeft" for e in doc["events"])):
        return None
    board = local.convert_state_field_names({"board":doc["board"]})["board"]
    rows = []
    for hero in order:
        events = [local.convert_event_field_names(local.filter_event_for_player(e, hero))
                  for e in doc["events"] if e["type"] != "gameWon"]
        rows.extend(collect(board, order, hero, events))
    winner = next(e["player"] for e in doc["events"] if e["type"] == "gameWon")
    return GameRows(path.stem, "public", "external", order.index(winner), np.array(rows))


def games():
    """Do not include the outcome-stratified old pairs in the learning sample."""
    for i in range(200):
        yield stress(i)
    for i in range(96):
        for arm in ("auction", "v2sites"):
            yield paired(i, arm)
    for path in sorted((ROOT / "openhex/competition").glob("????????????????.json")):
        result = public_game(path)
        if result is not None:
            yield result


def save_cache(path, records):
    part = path.with_suffix(".partial")
    with gzip.open(part, "wt") as stream:
        for i, game in enumerate(records):
            if game.rows.shape[1:] != (4, 84) or not len(game.rows):
                raise ValueError(("Unexpected matrix", game.group, game.rows.shape))
            row = (game.group, game.domain, game.split, game.winner, game.rows.tolist())
            stream.write(json.dumps(row, separators=(",", ":")) + "\n")
            if i % 40 == 39:
                print("processed", i+1, flush=True)
    part.replace(path)


def read_cache(path):
    with gzip.open(path, "rt") as stream:
        for line in stream:
            key, domain, split, winner, rows = json.loads(line)
            yield GameRows(key, domain, split, winner, np.asarray(rows, dtype=float))


def validate_groups(records):
    splits = {}
    for g in records:
        if g.split != splits.setdefault(g.group, g.split):
            raise ValueError("Game group appears in multiple folds")
        if g.rows.shape[1:] != (4, 84) or not len(g.rows) or not np.isfinite(g.rows).all():
            raise ValueError("Unexpected feature shape")
        if not 0 <= g.winner < 4:
            raise ValueError("Winner is not seated")


@dataclass
class Batch:
    x: np.ndarray
    y: np.ndarray
    w: np.ndarray
    group: np.ndarray

    def mean(self, per_row):
        return np.average(per_row, weights=self.w)

    def by_game(self, per_row):
        return np.bincount(self.group, weights=per_row * self.w)


def batch(records, splits):
    selected = [g for g in records if g.split in splits]
    arms = Counter(g.group for g in selected)
    groups = {g:i for i,g in enumerate(sorted(arms))}
    if not groups:
        raise ValueError("Requested empty split")
    counts = [len(g.rows) for g in selected]
    return Batch(np.concatenate([g.rows for g in selected]), np.repeat(np.eye(4)[[g.winner for g in selected]],
                                                                        counts, axis=0),
                 np.repeat([1 / (len(g.rows) * arms[g.group]) for g in selected], counts),
                 np.repeat([groups[g.group] for g in selected], counts))


def prior(x):
    return x[..., :82] @ np.array(weights())


def features(x, market):
    """Economy, immediate scoring options and public transfer history only."""
    v = np.moveaxis(x, -1, 0)
    phase = np.clip((v[0].max(axis=-1, keepdims=True) - 4) / 4, 0, 1)
    income = sum(v[1:6])
    potential = np.minimum(v[2], v[1]) + np.minimum(v[4] / 2, v[5] / 3)
    # Overlapping groups share pressure for the same resources.
    spread = np.count_nonzero(v[1:6], axis=0)
    production = (income, v[6], potential, spread, v[37], v[34], v[39])
    threat = (v[0], v[7], v[9], v[11], v[12] + .5*v[13], v[14], v[41], v[42])
    private = (v[49], v[51], v[52], np.maximum(v[53], v[54]), v[55])
    inputs = [*production, *threat, *private, phase * income, phase * v[14], phase * v[0]]
    if market:
        inputs.extend((np.log1p(v[82]), v[83] / np.sqrt(1 + v[82])))
    return np.stack(inputs, axis=-1)


def temperature(scores, data):
    from .v20_value_fit import fit
    return float(fit(scores[..., None], data.y, data.w, ridge=.01)[0])


def fit_correction(data, market, ridge):
    """Newton updates around a temperature-adjusted pretrained public/own prior."""
    base = prior(data.x)
    scale = temperature(base, data)
    x = features(data.x, market)
    x = x - x.mean(axis=1, keepdims=True)
    std = np.maximum(1e-5, np.sqrt(np.average((x**2).mean(1), axis=0, weights=data.w)))
    x /= std
    theta = np.zeros(x.shape[-1])
    flat = x.reshape(-1, len(theta))
    for _ in range(15):
        p = predict(scale * base + x @ theta)
        average = (x * p[..., None]).sum(axis=1)
        hessian = flat.T @ (flat * (p * data.w[:, None]).reshape(-1,1))
        hessian -= average.T @ (average * data.w[:, None])
        gradient = flat.T @ ((data.y - p)*data.w[:, None]).ravel() - ridge * theta
        step = np.linalg.solve(hessian + ridge * np.eye(len(theta)), gradient)
        theta += step
        if np.max(abs(step)) < 1e-9:
            break
    return dict(market=market, ridge=ridge, scale=scale, coef=(theta/std).tolist())


def score(x, model):
    return model["scale"] * prior(x) + features(x, model["market"]) @ model["coef"]


def loss(data, logits):
    centered = logits - logits.max(axis=1, keepdims=True)
    return np.log(np.exp(centered).sum(axis=1)) - (centered * data.y).sum(axis=1)


def metrics(data, logits):
    p = predict(logits)
    bins = np.minimum((p * 10).astype(int), 9).ravel()
    error = np.bincount(bins, weights=((p-data.y)*data.w[:, None]).ravel())
    top = (p == p.max(axis=1, keepdims=True))
    accuracy = (top*data.y).sum(axis=1)/top.sum(axis=1)
    return dict(loss=data.mean(loss(data, logits)), brier=data.mean(((p-data.y)**2).sum(axis=1)),
                top=data.mean(accuracy), ece=abs(error).sum() / (4*sum(data.w)),
                slope=temperature(logits, data))


def comparison(data, base, new):
    gaps = data.by_game(loss(data, base) - loss(data, new))
    rng = np.random.default_rng(82771)
    estimates = rng.choice(gaps, size=(10000, len(gaps))).mean(axis=1)
    return [round(float(v), 6) for v in (gaps.mean(), *np.quantile(estimates, [.025, .975]))]


def select(records):
    train, validation = batch(records, {"train"}), batch(records, {"validation"})
    results = []
    for market in (False, True):
        for ridge in (16., 64., 256., 1024., 4096.):
            model = fit_correction(train, market, ridge)
            value = validation.mean(loss(validation, score(validation.x, model)))
            results.append((value, market, ridge))
    return sorted(results)


def report(records, final=False):
    validate_groups(records)
    results = select(records)
    print("validation search", [(round(float(v), 6), m, r) for v,m,r in results])
    fitted = batch(records, {"train", "validation"} if final else {"train"})
    chosen = {}
    for m in (False, True):
        _, _, ridge = min(row for row in results if row[1] == m)
        chosen[m] = fit_correction(fitted, m, ridge)
    scale = temperature(prior(fitted.x), fitted)
    points = temperature(fitted.x[...,0], fitted)
    for name in (("test", "external") if final else ("validation",)):
        d = batch(records, {name})
        baseline = prior(d.x)
        print(name, round(sum(d.w)), "boards", len(d.x), "positions")
        scores = dict(points=points*d.x[...,0], public=d.x[...,:34]@WEIGHTS,
                      original=baseline, calibrated=scale*baseline,
                      economy=score(d.x, chosen[False]), market=score(d.x, chosen[True]))
        for k, v in scores.items():
            print(k, {a: round(float(b), 6) for a,b in metrics(d, v).items()})
        selected = scores["market" if results[0][1] else "economy"]
        for k in ("original", "calibrated", "points"):
            print("loss gain vs", k, comparison(d, scores[k], selected))
    print("selected", json.dumps(chosen[results[0][1]], sort_keys=True))


# Selected by observing differences in the returned action only. No action
# below was selected because of the eventual result of the historical game.
FORKS = ((3, 258), (86, 334), (100, 167), (104, 124), (116, 357),
         (138, 96), (160, 223), (167, 167), (186, 189))


def branch(index, prompt, seed):
    """Isolate one changed action, restoring Rproof for the rest of each game."""
    from copy import deepcopy
    from unittest.mock import patch

    from .goal_rproof import Candidate as Rproof
    from .goal_rvaluelearn import Candidate as Crosscheck
    from .hexbridge import local
    from .r_convert_audit import restore
    from .v2stress import BASE, assignment, read_trace

    board, frames, _ = read_trace(DATA / f"v2stress/{BASE + index}.jsonl.gz")
    job = assignment(index)
    view = frames[prompt]["state"]
    hero = frames[prompt]["hero"]
    if view["currentPlayer"] != hero or view["trades"] or view["pendingAction"]:
        raise ValueError("Expected an on-turn spending decision")
    events = [e for frame in frames[:prompt+1] for e in frame["delta"]]
    simulator, hidden = restore(board, view, events, seed, simulator_history=True)

    def choice(policy):
        actor = local.Seat(board, "expert")
        actor.policy = policy
        return actor.decide(view, hero, events)

    moves = [choice(p) for p in (Rproof, Crosscheck)]
    if moves[0] == moves[1]:
        raise ValueError("The original action difference did not reproduce")

    def rollout(move):
        prefixes = {
            c.value: [local.filter_event_for_player(e, c.value) for e in hidden]
            for c in simulator.turn_order
        }
        if prefixes[hero] != events:
            raise ValueError("Changed the hero's historical observations")
        forced = False

        class Resume(local.Seat):
            def decide(self, current, name, history, **options):
                nonlocal forced
                if name in prefixes:
                    history[:0] = prefixes.pop(name)
                if not forced:
                    if name != hero or current != view:
                        raise ValueError("First action is not at the requested fork")
                    forced = True
                    return move
                return super().decide(current, name, history, **options)

        with patch.object(local, "Seat", Resume):
            row = local.run(seed, "expert", job.seat, initial=deepcopy(simulator), matched=True,
                            hero_policy=Rproof, rival_policy=job.rivals(), action_limit=6000)
        if not forced or row["hero"] != hero:
            raise ValueError("The fork was not applied")
        return row["winner"] == hero

    return moves, [rollout(move) for move in moves]


def forks(worlds):
    for index, prompt in FORKS:
        totals = Counter()
        for i in range(worlds):
            seed = 90950000 + 100*index + i
            moves, wins = branch(index, prompt, seed)
            totals[tuple(wins)] += 1
        print(index, prompt, moves, totals, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, default=DATA / "rvaluelearn.jsonl.gz")
    parser.add_argument("--extract", action="store_true")
    parser.add_argument("--final", action="store_true")
    parser.add_argument("--fork-worlds", type=int, choices=range(1, 101), metavar="N",
                        help="Replay the nine selected single-action disagreements, 1–100 worlds each")
    opts = parser.parse_args()
    if opts.fork_worlds:
        forks(opts.fork_worlds)
        raise SystemExit
    if opts.extract:
        save_cache(opts.cache, games())
    report(list(read_cache(opts.cache)), final=opts.final)
