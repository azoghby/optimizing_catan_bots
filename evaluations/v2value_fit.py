"""Fit the Auction leaf using local self-play traces and public replay prefixes."""

import argparse
import gzip
import json
from collections import Counter
from hashlib import sha256

import numpy as np
from catanatron import Game
from catanatron.state_functions import player_key

from bots.v20_public import WEIGHTS
from bots.v22_value import design, weights as v22_weights
from browser.engine import Normal
from .hexbridge.position import Geometry, color, cube, xyz
from .hexbridge.replay import BUILD_COSTS
from .v18_corpus import split_for_seed
from .v20_value_fit import fit, predict
from .v22_value import DATA, ROOT
from .v2value import MODEL

COMPETITION = ROOT / ".local/openhex/competition"


def public_snapshots(doc):
    """Rebuild only public quantities. Never ingest a stolen card or hidden draw."""
    verts = [{"hex": t["location"], **t} for t in doc["board"]["tiles"]]
    ports = [{"edge": p["vertices"], **p} for p in doc["board"]["ports"]]
    geo = Geometry({"tiles": verts, "ports": ports})
    order = list(map(color, doc["turnOrder"]))
    s = Game([Normal(c) for c in order], seed=73, catan_map=geo.map).state
    s.colors = tuple(order)
    s.color_to_index = {c: i for i, c in enumerate(order)}
    board = s.board
    board.robber_coordinate = cube(doc["board"]["robber"])
    hands, devs, knights, points = Counter(), Counter(), Counter(), Counter()
    army = None
    for e in doc["events"]:
        kind = e["type"]
        name = e.get("player")
        hands[name] -= len(BUILD_COSTS.get(kind, ()))
        if kind in ("setupSettlementPlaced", "settlementBuilt", "cityBuilt"):
            node = geo.nodes[xyz(e["vertex"])]
            if kind == "cityBuilt":
                board.build_city(color(name), node)
            else:
                board.build_settlement(color(name), node, kind == "setupSettlementPlaced")
            points[name] += 1
        elif kind in ("setupRoadPlaced", "roadBuilt", "freeRoadPlaced"):
            board.build_road(color(name), geo.edge({"edge": e["vertices"]}))
        elif kind in ("robberMoved", "knightPlayed"):
            board.robber_coordinate = cube(e["location"])
            if kind == "knightPlayed":
                devs[name] -= 1
                knights[name] += 1
        elif kind == "largestArmyAwarded":
            army = name
        elif kind == "longestRoadAwarded":
            board.road_color = color(name) if name else None
            board.road_length = max(board.road_lengths.values())
        elif kind == "setupResourcesGranted":
            hands[name] += sum(e["resources"].values())
        elif kind == "resourcesProduced":
            for owner, cards in e["production"].items():
                hands[owner] += sum(cards.values())
        elif kind == "resourcesDiscarded":
            hands[name] -= sum(e["resources"].values())
        elif kind == "resourceStolen":
            hands[name] += 1
            hands[e["target"]] -= 1
        elif kind in ("bankTradeExecuted", "tradeExecuted"):
            change = sum(e["requesting"].values()) - sum(e["offering"].values())
            hands[name] += change
            if kind == "tradeExecuted":
                hands[e["partner"]] -= change
        elif kind == "devCardBought":
            devs[name] += 1
        elif kind == "yearOfPlentyPlayed":
            devs[name] -= 1
            hands[name] += len(e["resources"])
        elif kind == "roadBuildingPlayed":
            devs[name] -= 1
        elif kind == "monopolyPlayed":
            devs[name] -= 1
            for owner, n in e.get("collected", {}).items():
                hands[owner] -= n
                hands[name] += n
        elif kind == "turnEnded":
            s.current_turn_index = (order.index(color(name)) + 1) % 4
            for owner in doc["turnOrder"]:
                c = color(owner)
                key = player_key(s, c) + "_"
                if min(hands[owner], devs[owner]) < 0:
                    raise ValueError("Impossible public hand size")
                # Dummy identities carry only hand sizes through V22. Drop
                # its entire private block before returning any training row.
                s.player_state[key + "WOOD_IN_HAND"] = hands[owner]
                s.player_state[key + "KNIGHT_IN_HAND"] = devs[owner]
                s.player_state[key + "PLAYED_KNIGHT"] = knights[owner]
                s.player_state[key + "HAS_ARMY"] = owner == army
                s.player_state[key + "LONGEST_ROAD_LENGTH"] = board.road_lengths[c]
                s.player_state[key + "VICTORY_POINTS"] = (
                    points[owner] + 2 * (owner == army) + 2 * (board.road_color == c)
                )
            rows = design(s, order[0])
            if 4 <= max(x[0] for x in rows) < 10:
                for x in rows:
                    x[48:58] = x[72:82] = [0] * 10
                yield rows


def elite_games(path=COMPETITION):
    manifest = json.loads((path / "manifest25.json").read_text())
    ids = sorted({i for leader in manifest["leaders"]
                  for i in manifest["games"][leader["bot_id"]]})
    for game_id in ids:
        doc = json.loads((path / (game_id + ".json")).read_text())
        if doc["status"] != "completed" or any(e["type"] == "playerLeft" for e in doc["events"]):
            continue
        if doc["config"]["victoryPoints"] != 10 or len(doc["turnOrder"]) != 4:
            raise ValueError("Unexpected rules")
        # Keep duplicate boards together regardless of which bot was seated.
        key = sha256(json.dumps(doc["board"], sort_keys=True).encode()).hexdigest()
        split = ("test", "validation", "train", "train", "train")[int(key, 16) % 5]
        rows = list(public_snapshots(doc))
        winner = next(p["color"] for p in doc["players"] if p["botId"] == doc["winnerBotId"])
        yield game_id, split, doc["turnOrder"].index(winner), rows


def dataset():
    with gzip.open(DATA, "rt") as f:
        for line in f:
            seed, winner, rows = json.loads(line)
            yield "sim", seed, split_for_seed(seed), winner, rows
    for record in elite_games():
        yield "elite", *record


def arrays(games):
    sizes = [len(rows) for *_, rows in games]
    data = np.asarray([x for *_, rows in games for x in rows])
    labels = np.eye(4)[np.repeat([winner for *_, winner, rows in games], sizes)]
    return data, labels, np.array(sizes)


def report(games, w):
    x, y, sizes = arrays(games)
    summary = {"games": len(sizes), "positions": len(x)}
    losses = []
    for name, coef in [("public", WEIGHTS), ("v22", v22_weights()), ("v2", w)]:
        p = predict(x[:, :, :len(coef)] @ coef)
        loss = -np.log((p * y).sum(axis=1))
        index = np.cumsum([0, *sizes[:-1]])
        losses.append(np.add.reduceat(loss, index) / sizes)
        summary[name] = {
            "log_loss": round(losses[-1].mean(), 6),
            "top_one": round(np.average(p.argmax(axis=1) == y.argmax(axis=1),
                                       weights=np.repeat(1 / sizes, sizes)), 5),
        }
    samples = np.random.default_rng(1609).choice(losses[1] - losses[2], (5000, len(sizes)))
    summary["log_loss_gain_vs_v22"] = np.quantile(samples.mean(axis=1), [.025, .975]).round(6).tolist()
    return summary


def run(test=False):
    games = list(dataset())
    train = [g for g in games if g[2] == "train"]
    x, y, sizes = arrays(train)
    # Modest domain upweighting. Limit elite influence to about 5% of
    # total mass despite many more adjacent snapshots per game there.
    mass = np.repeat([2 if g[0] == "elite" else 1 for g in train], sizes) / np.repeat(sizes, sizes)
    w = fit(x, y, mass, ridge=10).round(8)
    print("training", Counter(g[0] for g in train), len(x), flush=True)
    for split in (["validation", "test"] if test else ["validation"]):
        for source in ("sim", "elite"):
            subset = [g for g in games if g[0] == source and g[2] == split]
            print(split, source, report(subset, w), flush=True)
    if test:
        digest = sha256(json.dumps(sorted((src, key) for src, key, *_ in train)).encode())
        model = {"training_ids_sha256": digest.hexdigest(), "weights": w.tolist()}
        MODEL.write_text(json.dumps(model, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--test", action="store_true", help="Evaluate held-out games and write model")
    run(parser.parse_args().test)
