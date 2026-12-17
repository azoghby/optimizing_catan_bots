"""Float-only symmetric tree inference without the training runtime."""
from functools import lru_cache
import json
from pathlib import Path
import numpy as np

MODELS = Path(__file__).with_name("models")


@lru_cache(maxsize=1)
def weights():
    return json.loads((MODELS / "responses.json").read_text())


def probabilities(rows, model=None):
    model = model or weights()
    x = np.asarray(rows, dtype=np.float32)
    scores = np.zeros((len(rows), 3))
    for splits, leaves in model["trees"]:
        index = np.zeros(len(rows), dtype=int)
        for depth, (col, border) in enumerate(splits):
            index |= (x[:, col] > np.float32(border)).astype(int) << depth
        scores += np.asarray(leaves).reshape(-1, 3)[index]
    scale, bias = model["scale_bias"]
    scores = scores * scale + bias
    exp = np.exp(scores - scores.max(axis=1, keepdims=True))
    return exp / exp.sum(axis=1, keepdims=True)
