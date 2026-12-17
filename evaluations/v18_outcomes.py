"""Historical outcome prediction diagnostic. Never used to choose moves."""
from collections import Counter
import csv
import json

import numpy as np
from bots.midgame_policy import KINDS
from .v18_corpus import ARCHIVE, ROOT, parse


def features(row):
    available = {a[1] for a in row["available_representatives"]}
    return [row["points"], row["move"],
            *(int(k.name in available) for k in KINDS),
            *(int(k.name == row["recorded_action"][1]) for k in KINDS)]


def main():
    from catboost import CatBoostClassifier

    out = ROOT / "v18"
    out.mkdir(exist_ok=True)
    data = {"train": [], "validation": []}
    with (ROOT / "midgame-study/decisions.csv").open(newline="") as stream:
        for raw in csv.DictReader(stream):
            if raw["source"] not in ARCHIVE:
                continue
            row = parse(raw)
            if row["split"] in data and row["observed_actor_win"] is not None:
                data[row["split"]].append((row["seed"], row["observed_actor_win"], features(row)))

    def arrays(rows):
        seeds, y, x = zip(*rows)
        counts = Counter(seeds)
        w = np.array([1 / counts[s] for s in seeds])
        return np.array(x), np.array(y), w / w.mean()

    x, y, w = arrays(data["train"])
    val, actual, weight = arrays(data["validation"])
    report = {k: len(v) for k, v in data.items()}
    for name, width in (("points", 1), ("context", x.shape[1])):
        model = CatBoostClassifier(iterations=100, depth=5, thread_count=4, random_seed=18,
                                   verbose=False, allow_writing_files=False)
        model.fit(x[:, :width], y, sample_weight=w)
        p = model.predict_proba(val[:, :width])[:, 1]
        report[name] = dict(brier=float(np.average((p - actual)**2, weights=weight)),
                            log_loss=float(-np.average(np.log(np.where(actual, p, 1-p)), weights=weight)))
        model.save_model(str(out / f"{name}.cbm"))
    (out / "outcomes.json").write_text(json.dumps(report, indent=2) + "\n")
    print(report)


if __name__ == "__main__":
    main()
