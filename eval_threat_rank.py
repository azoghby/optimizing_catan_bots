"""Rank rivals from an observer's public view, then score predictions against frozen games."""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from importlib import import_module
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import numpy as np
from intelligence import FINISH_WEIGHTS, finish_features, finish_probability
from catanatron import Color, Game
from catanatron.game import TURNS_LIMIT
from catanatron.models.enums import ActionType as T
from versions import export_policy
from threat_routes import forecast_route


def observe(table, board, color):
    order = [s.color for s in table.seats]
    predictions = []
    for s in table.seats:
        if s.color == color:
            continue
        distance = (order.index(s.color) - order.index(color)) % len(order)
        army_target = max([3] + [p.knights + 1 for p in table.seats if p.has_army])
        inputs = finish_features(s, army_target, distance)
        # Record the simplest scoring route supported by the public evidence.
        # This diagnostic can miss purchases, a second build and dev-card effects.
        forecast = s.forecast
        route = "unknown"
        if forecast and forecast.routes:
            cost, points = max(forecast.routes, key=lambda r: r[1] / (1 + forecast.delay(forecast.hand, r[0]) / 6))
            route = "BUILD_ROAD" if points == 2 else "BUILD_CITY" if cost[-1] == 3 else "BUILD_SETTLEMENT"
        if inputs[6] and inputs[4] < .5:
            route = "PLAY_KNIGHT_CARD"
        predictions.append(dict(color=s.color.name, vp=s.points, threat=s.threat, inputs=inputs,
                                route=route, route_forecast=forecast_route(board, s, table), probability=finish_probability(inputs)))
    return predictions


def collect(seed, mixed):
    policy = import_module("incumbent.player")
    others = import_module("opposition.player") if mixed else policy
    game = Game([(policy if not mixed or i % 2 == 0 else others).BotPlayer(c)
                 for i, c in enumerate(Color)], seed=seed)
    snapshots = []
    pending = {}
    # Capture exactly the arguments given to the frozen chooser. Other seats'
    # private state is never used to form a prediction.
    original = policy.choose

    def wrapped(color, hand, board, actions, offered, table):
        action = original(color, hand, board, actions, offered, table)
        if action.action_type == T.END_TURN and max(s.points for s in table.seats if s.color != color) >= 6:
            row = dict(seed=seed, observer=color.name, rivals=observe(table, board, color), winner=None)
            snapshots.append(row)
            pending[color] = row
        return action

    policy.choose = wrapped
    try:
        while not game.winning_color() and game.state.num_turns < TURNS_LIMIT:
            actor = game.state.current_color()
            if any(a.action_type == T.ROLL for a in game.playable_actions):
                pending.pop(actor, None)
            record = game.play_tick()
        if not game.winning_color():
            raise RuntimeError(f"unfinished game {seed}")
        for color, row in pending.items():
            if color != game.winning_color():
                row["winner"] = game.winning_color().name
                row["finish"] = record.action.action_type.name
    finally:
        policy.choose = original
    return snapshots


def report(rows):
    positive = [r for r in rows if r["winner"]]
    print(len(rows), "observer turns;", len(positive), "followed by a rival win")
    per_board = defaultdict(list)
    routes = Counter()
    for r in positive:
        rivals = r["rivals"]
        winner = next(s for s in rivals if s["color"] == r["winner"])
        lower = winner["vp"] < max(s["vp"] for s in rivals)
        scores = []
        for key in ("vp", "threat", "probability"):
            best = max(s[key] for s in rivals)
            scores.append((winner[key] == best) / sum(s[key] == best for s in rivals))
        per_board[r["seed"]].append((*scores, lower))
        routes[r["finish"], "count"] += 1
        for name in ("route", "route_forecast"):
            routes[r["finish"], name] += winner[name] == r["finish"]
    if not per_board:
        return
    sample = np.array([r for group in per_board.values() for r in group])
    for subset in (sample, sample[sample[:, 3] == 1]):
        if len(subset):
            print(len(subset), "winner rankings, visible/v15/model", subset[:,:3].mean(axis=0).round(3))
    totals = np.array([(sum(r[2]-r[1] for r in group), len(group)) for group in per_board.values()])
    rng = np.random.default_rng(2026)
    draws = totals[rng.integers(len(totals), size=(4000, len(totals)))].sum(axis=1)
    print("Ranking gain paired 95% interval", np.quantile(draws[:,0]/draws[:,1], (.025,.975)).round(3))
    for kind in sorted({key for key, _ in routes}):
        print(kind, "old/new route correct of total", routes[kind,"route"], routes[kind,"route_forecast"], routes[kind,"count"])
    for low, high in ((0,.05),(.05,.2),(.2,.5),(.5,1.01)):
        band = [(s["probability"], s["color"] == r["winner"]) for r in rows for s in r["rivals"]
                if low <= s["probability"] < high]
        if band:
            print("mean prediction, observed frequency, seats", np.mean(band, axis=0).round(3), len(band))


def fit(rows):
    x = np.asarray([s["inputs"] for r in rows for s in r["rivals"]])
    y = np.asarray([s["color"] == r["winner"] for r in rows for s in r["rivals"]])
    beta = np.zeros(len(FINISH_WEIGHTS))
    for _ in range(15):
        prob = 1 / (1 + np.exp(-x @ beta))
        hessian = x.T @ (x * (prob*(1-prob))[:, None]) + 3*np.eye(len(beta))
        beta += np.linalg.solve(hessian, x.T @ (y-prob) - 3*beta)
    print("Fitted coefficients", beta.round(3))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--start", type=int, required=True)
    p.add_argument("--boards", type=int, required=True)
    p.add_argument("--workers", type=int, default=4)
    p.add_argument("--output", type=Path, help="optional per-position observations as JSON lines")
    p.add_argument("--fit", action="store_true", help="estimate coefficients on a training seed block")
    p.add_argument("--reference", default="v_15")
    p.add_argument("--opponent", help="alternate two seats with another frozen version")
    args = p.parse_args()
    if min(args.boards, args.workers) < 1:
        p.error("boards and workers must be positive")
    if os.environ.get("PYTHONHASHSEED") != "0":
        os.execve(sys.executable, [sys.executable, *sys.argv], {**os.environ, "PYTHONHASHSEED": "0"})
    with TemporaryDirectory() as tmp:
        export_policy(tmp, args.reference, "incumbent")
        if args.opponent:
            export_policy(tmp, args.opponent, "opposition")
        sys.path.insert(0, tmp)
        with ProcessPoolExecutor(args.workers) as pool:
            rows = [row for game in pool.map(partial(collect, mixed=bool(args.opponent)),
                        range(args.start, args.start+args.boards)) for row in game]
        if args.output:
            with args.output.open("w") as out:
                for row in rows:
                    print(json.dumps(row), file=out)
        if args.fit:
            fit(rows)
        report(rows)
