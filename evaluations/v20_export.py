"""Package only simulator-trained coefficients for offline inference."""
from pathlib import Path
import json
from tempfile import TemporaryDirectory

from bots.v18 import MODEL
from bots.v18_offers import TRADE_MODEL


def main():
    from catboost import CatBoostClassifier
    import numpy as np
    from .v18_trades import BASE, PERSONAL
    from bots.v20_trade import probabilities

    dest = Path(__file__).resolve().parents[1] / "bots/models"
    dest.mkdir(exist_ok=True)
    model = CatBoostClassifier().load_model(str(TRADE_MODEL))
    assert model.feature_names_ == BASE + PERSONAL and list(model.classes_) == [0, 1, 2]
    with TemporaryDirectory() as folder:
        path = Path(folder) / "model.json"
        model.save_model(str(path), format="json")
        raw = json.loads(path.read_text())
    trees = []
    for tree in raw["oblivious_trees"]:
        splits = [(s["float_feature_index"], s["border"]) for s in tree["splits"]]
        trees.append((splits, tree["leaf_values"]))
    packed = dict(trees=trees, scale_bias=raw["scale_and_bias"])
    rows = np.random.default_rng(20).random((1000, len(BASE + PERSONAL)))
    rows[:, :15] = np.floor(rows[:, :15] * 4)
    np.testing.assert_allclose(probabilities(rows, packed), model.predict_proba(rows), atol=1e-12, rtol=0)
    (dest / "responses.json").write_text(json.dumps(packed, separators=(",", ":"))+"\n")
    (dest / "fast.json").write_bytes((MODEL.parent / "prefix-512/model.json").read_bytes())


if __name__ == "__main__":
    main()
