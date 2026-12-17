"""Estimate and test winner probabilities on disjoint simulator games."""
import argparse
import gzip
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
from bots.v20_public import design as public_design
from catanatron.serialization import action_record_from_json
from catanatron.models.enums import ActionType as T
from bots.v20_value import design
from bots.v20 import evaluate
from .eval_midgame_corpus import Board, read_trace, start_game
from .v18_corpus import ARCHIVE, split_for_seed

CACHE = Path(".local/midgame-study/cache")


def extract(task):
    key, public = task
    source, _, number = key.rpartition("-")
    seed = int(number)
    b = Board(key, seed, source)
    doc = read_trace(b, CACHE)
    game = start_game(b, doc)
    rows = []
    for payload in doc['records']:
        record = action_record_from_json(payload)
        game.execute(record.action, action_record=record, validate_action=False)
        if record.action.action_type == T.END_TURN and game.state.num_turns % 4 == seed % 4:
            x = (public_design if public else design)(game.state)
            if 4 <= max(v[0] for v in x) < 10:
                rows.append((x, [evaluate(game, c) for c in game.state.colors]))
    winner = game.winning_color()
    if not winner or not rows:
        return None
    return split_for_seed(seed), game.state.colors.index(winner), rows


if __name__ == "__main__":
    keys = sorted(p.name[:-8] for p in CACHE.glob("*.json.gz") if p.name[:-8].rpartition("-")[0] in ARCHIVE)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--public", action="store_true")
    public = parser.parse_args().public
    with ProcessPoolExecutor(5) as pool:
        games = [r for r in pool.map(extract, ((k, public) for k in keys), chunksize=8) if r]
    print(len(games))
    Path(".local/v20").mkdir(parents=True, exist_ok=True)
    with gzip.open(".local/v20/public.gz" if public else ".local/v20/values.gz", "wt") as f:
        json.dump(games, f)
