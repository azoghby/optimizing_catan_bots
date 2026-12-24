"""Train a frozen opening preference from whole games. No training in live seats."""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
from unittest.mock import patch

import numpy as np
from catanatron.models.enums import RESOURCES

from .hexbridge.position import xyz

ROOT = Path(".local/ladder")
SCHEMA = 1


def features(board_map, first, second):
    """No player identity, realized rolls, other hands, later picks or outcomes."""
    tiles = [[t for t in board_map.adjacent_tiles[n] if t.resource] for n in (first, second)]
    amounts = Counter()
    for tile in tiles[0] + tiles[1]:
        amounts[tile.resource] += 6 - abs(7 - tile.number)
    ports = {r for r, nodes in board_map.port_nodes.items() if nodes.intersection((first, second))}
    w, b, s, g, o = (amounts[r] for r in RESOURCES)
    startup = {t.resource for t in tiles[1]}
    return dict(pips=sum(amounts.values()), wood=w, brick=b, sheep=s, wheat=g, ore=o,
                city=min(o/3, g/2), road=min(w,b), settlement=min(w,b,g,s),
                dev=min(o,g,s), diversity=len(amounts), high=max(amounts.values(), default=0),
                numbers=len({t.number for t in tiles[0] + tiles[1]}),
                shared=sum(6-abs(7-t.number) for t in tiles[1] if t in tiles[0]),
                general=int(None in ports), specialty=max((amounts[r] for r in ports if r), default=0),
                start=len(tiles[1]), start_road=int({"WOOD","BRICK"} <= startup),
                start_dev=int({"WHEAT","SHEEP","ORE"} <= startup))


def reconstruct(row):
    """Recover the exact deterministic draft from the archived arena assignment."""
    from .goal_arena import play
    from .hexbridge import local

    class Complete(Exception):
        pass

    picks = defaultdict(list)
    x = {}

    class Trace(local.Seat):
        def decide(self, d, hero, events, **kwargs):
            if len(x) == 4:
                raise Complete
            move = super().decide(d, hero, events, **kwargs)
            if move["type"] == "placeInitialSettlement":
                picks[hero].append(self.geometry.nodes[xyz(move["vertex"])])
                if len(picks[hero]) == 2:
                    x[hero] = features(self.geometry.map, *picks[hero])
            return move

    with patch.object(local, "Seat", Trace):
        try:
            play((row["candidate"], row["seed"], row["seat"], row["field"], True))
        except Complete:
            order = list(picks)
            if len(x) != 4 or order[row["seat"]] != row["hero"] or not row["matched"]:
                raise ValueError("Draft assignment mismatch")
            return dict(id=str(row["seed"]), x=[x[c] for c in order], winner=order.index(row["winner"]),
                        seat=row["seat"], field=row["field"], revision=row["revision"])
    raise ValueError("Missing draft")


def collect(files, output, workers):
    rows = {}
    for path in files:
        for line in path.read_text().splitlines():
            row = json.loads(line)
            if row["candidate"] not in ("auctionv2", "v2sites"):
                raise ValueError("Only frozen Sites controls are supported")
            if row["seed"] in rows:
                raise ValueError("Duplicate source board")
            rows[row["seed"]] = row
    with output.open("x") as f, ProcessPoolExecutor(workers) as pool:
        for row in pool.map(reconstruct, rows.values(), chunksize=4):
            print(json.dumps(row), file=f, flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("files", nargs="+", type=Path)
    p.add_argument("--output", required=True, type=Path)
    p.add_argument("--workers", type=int, default=1)
    collect(**vars(p.parse_args()))
