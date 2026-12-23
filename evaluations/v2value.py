"""Auction-only value estimate from a player's current information set."""

import json
from functools import lru_cache
from math import exp
from pathlib import Path

from bots.v22_value import design

MODEL = Path(__file__).with_suffix(".json")


@lru_cache(maxsize=1)
def weights():
    return tuple(json.loads(MODEL.read_text())["weights"])


def probability(game, hero):
    if game.vps_to_win != 10:
        raise ValueError("Auction V2 requires the ten-point ruleset")
    rows = design(game.state, hero)
    w = weights()
    scores = [sum(v * a for v, a in zip(row, w, strict=True)) for row in rows]
    top = max(scores)
    return exp(scores[game.state.colors.index(hero)] - top) / sum(
        exp(s - top) for s in scores
    )


def leaf(game, hero):
    # bots.v20.simulate uses 10 for a win and -10 for a loss.
    return 20 * probability(game, hero) - 10
