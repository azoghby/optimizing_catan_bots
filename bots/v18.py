"""Offline challenger only. No training dependencies at decision time."""
from functools import lru_cache
import json
from pathlib import Path

from catanatron.state_functions import get_actual_victory_points
from .midgame_policy import FEATURES, options
from .player import BotPlayer as Champion

MODEL = Path(__file__).resolve().parents[1] / ".local/v18/model.json"


@lru_cache(maxsize=4)
def load_model(path=MODEL):
    model = json.loads(path.read_text())
    if model["features"] != list(FEATURES) or not model["weights"]:
        raise ValueError("Incompatible v18 model")
    return model


def choose_index(features, model):
    """Keep v17 unless most board resamples support the same improvement."""
    best, margin = 0, model["margin"]
    for i, x in enumerate(features[1:], 1):
        delta = [a-b for a, b in zip(x, features[0], strict=True)]
        gains = [sum(a*b for a, b in zip(delta, w, strict=True)) for w in model["weights"]]
        mean = sum(gains) / len(gains)
        if mean > margin and sum(g > 0 for g in gains) >= .75 * len(gains):
            best, margin = i, mean
    return best


class BotPlayer(Champion):
    LABEL = "v18 experimental"
    model_path = MODEL

    def decide(self, game, playable_actions):
        baseline = super().decide(game, playable_actions)
        if get_actual_victory_points(game.state, self.color) >= game.vps_to_win - 2:
            return baseline
        choices = options(game, baseline)
        if not choices:
            return baseline
        index = choose_index([f for _, f in choices], load_model(self.model_path))
        return choices[index][0]
