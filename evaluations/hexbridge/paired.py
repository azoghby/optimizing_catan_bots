"""Run matched local trials for the two Expert tactics, leaving Normal fixed."""

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from unittest.mock import patch

from bots.practice import Expert
from .local import run


def trial(input_pair):
    seed, seat = input_pair
    result = {"seed": seed, "seat": seat}
    for label, blocks, roads in (
        ("baseline", False, False),
        ("both", True, True),
        ("blocks", True, False),
        ("roads", False, True),
    ):
        with patch.object(Expert, "plan_blocks", blocks), patch.object(
            Expert, "plan_road_card", roads
        ):
            game = run(seed, "expert", seat)
        result[label] = game["hero"] == game["winner"]
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=8800)
    parser.add_argument("--games", type=int, default=100)
    parser.add_argument("--workers", type=int, default=1)
    args = parser.parse_args()
    with ProcessPoolExecutor(args.workers) as pool:
        for result in pool.map(trial, ((args.seed + i, i % 4) for i in range(args.games))):
            print(json.dumps(result), flush=True)
