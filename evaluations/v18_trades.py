"""Estimate a responder's reject, counter and accept probabilities before an offer."""
import argparse
from collections import Counter, defaultdict
import gzip
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from .v18_corpus import ARCHIVE, ROOT, split_for_seed

RESPONSES = ("REJECT_TRADE", "COUNTER_TRADE", "ACCEPT_TRADE")
RESOURCES = ("wood", "brick", "sheep", "wheat", "ore")
BASE = [f"{side}_{r}" for side in ("give", "ask") for r in RESOURCES] + [
    "given", "requested", "rolls", "offerer_builds", "responder_builds"]
PERSONAL = ["responses", "accept_rate", "counter_rate", "pair_responses",
            "pair_accept_rate", "pair_counter_rate", "recently_offered_ask",
            "recently_requested_give", "repeated_terms"]


def rates(counts):
    total = sum(counts)
    return [total, counts[2] / max(1, total), counts[1] / max(1, total)]


class _History:
    def __init__(self):
        self.history = defaultdict(lambda: [0, 0, 0])
        self.pairs = defaultdict(lambda: [0, 0, 0])
        self.offers, self.repeated, self.builds = {}, Counter(), Counter()
        self.rolls = 0
        self.proposer = None

    def features(self, seat):
        if self.proposer is None or seat == self.proposer or seat in self.seen:
            raise ValueError("Response does not match an open offer")
        proposer, terms = self.proposer, self.terms
        last, prior = self.offers.get(seat, (-100, []))
        overlap = [0, 0]
        if self.rolls - last <= 4:
            overlap = [sum(min(x, y) for x, y in zip(a, b)) for a, b in
                       ((prior[:5], terms[5:]), (prior[5:], terms[:5]))]
        return (list(terms) + [sum(terms[:5]), sum(terms[5:]), self.rolls, self.builds[proposer],
                              self.builds[seat]] + rates(self.history[seat])
                + rates(self.pairs[proposer, seat]) + overlap + [self.repeated[proposer, seat, terms]])

    def observe(self, seat, action, value):
        if action == "OFFER_TRADE":
            if (not isinstance(value, (list, tuple)) or len(value) != 10
                    or any(type(n) is not int or not 0 <= n <= 19 for n in value)
                    or not sum(value[:5]) or not sum(value[5:])):
                raise ValueError("Invalid public trade terms")
            self.proposer, self.terms = seat, tuple(value)
            self.offers[seat] = (self.rolls, self.terms)
            self.seen = set()
        elif action in RESPONSES:
            if self.proposer is None or seat == self.proposer or seat in self.seen:
                raise ValueError("Response does not match an open offer")
            self.seen.add(seat)
            y = RESPONSES.index(action)
            self.history[seat][y] += 1
            self.pairs[self.proposer, seat][y] += 1
            self.repeated[self.proposer, seat, self.terms] += 1
        else:
            self.proposer = None
            if action == "ROLL":
                self.rolls += 1
            elif action in ("BUILD_SETTLEMENT", "BUILD_CITY"):
                self.builds[seat] += 1


def examples(moves):
    """A row per response, with all features frozen at offer time."""
    state = _History()
    for seat, action, value in moves:
        if action in RESPONSES:
            yield seat, state.features(seat), RESPONSES.index(action)
        state.observe(seat, action, value)


def offer_features(moves, proposer, terms, responders):
    """Score-ready rows ordered by responder for a hypothetical public offer."""
    state = _History()
    for move in moves:
        state.observe(*move)
    state.observe(proposer, "OFFER_TRADE", terms)
    return [state.features(seat) for seat in responders]


def simulator(cache):
    seeds = set()
    for path in sorted(cache.glob("*.json.gz")):
        source, _, number = path.name.removesuffix(".json.gz").rpartition("-")
        if source not in ARCHIVE or not number.isdecimal():
            continue
        seed = int(number)
        split = split_for_seed(seed)
        if split == "test":
            continue
        if seed in seeds:
            raise ValueError("Duplicate simulator seed")
        seeds.add(seed)
        with gzip.open(path) as stream:
            doc = json.load(stream)
        if doc["matched"] is not True:
            raise ValueError("Unmatched simulator game")
        # Discard all engine results and non-offer arguments before extraction.
        moves = ((s, a, v if a == "OFFER_TRADE" else None)
                 for (s, a, v), _ in doc["records"])
        yield split, list(examples(moves))


def human_games(paths):
    """Only unassisted Red responses from deliberately supplied, distinct exports."""
    seen = set()
    for path in paths:
        doc = json.loads(path.read_text())
        if doc.get("format") != "practice-public-moves-v1" or not doc.get("winner"):
            raise ValueError("Expected a completed public game export")
        if doc.get("red_assisted") != "no":
            continue
        digest = sha256(json.dumps(doc["moves"], sort_keys=True).encode()).digest()
        if digest in seen:
            continue
        seen.add(digest)
        yield [row for row in examples(doc["moves"]) if row[0] == "RED"]


def arrays(games):
    # Each game with responses contributes the same total weight.
    blocks = [np.asarray([x + [y, 1 / len(rows)] for _, x, y in rows], dtype=np.float32)
              for rows in games if rows]
    if not blocks:
        raise ValueError("No trade responses")
    data = np.concatenate(blocks)
    x, y, w = data[:, :-2], data[:, -2].astype(int), data[:, -1]
    return x, y, w / w.mean()


def score(games, models):
    report = dict(games=len(games), games_with_responses=sum(bool(g) for g in games),
                  responses=sum(map(len, games)))
    if not report["responses"]:
        return report
    x, y, weights = arrays(games)
    report["counts"] = dict(zip(RESPONSES, np.bincount(y, minlength=3).tolist()))
    for key, model in models.items():
        width = len(BASE) if key == "table" else len(BASE + PERSONAL)
        p = model.predict_proba(x[:, :width])
        loss = -np.log(np.maximum(1e-15, p[np.arange(len(y)), y]))
        error = (p[:, 2] - (y == 2)) ** 2
        report[key] = dict(log_loss=float(np.average(loss, weights=weights)),
                           acceptance_brier=float(np.average(error, weights=weights)))
    return report


def main():
    from catboost import CatBoostClassifier, Pool

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, default=ROOT / "midgame-study/cache")
    parser.add_argument("--output", type=Path, default=ROOT / "v18/trades")
    parser.add_argument("--human", type=Path, nargs="+", help="Only score exports against saved models")
    args = parser.parse_args()
    models = {}
    if args.human:
        for key in ("table", "personal"):
            models[key] = CatBoostClassifier().load_model(str(args.output / f"{key}.cbm"))
        report = dict(human_red=score(list(human_games(args.human)), models))
        name = "human.json"
    else:
        data = {"train": [], "validation": []}
        for split, game in simulator(args.cache):
            data[split].append(game)
        x, y, w = arrays(data["train"])
        if set(y) != {0, 1, 2}:
            raise ValueError("Need all three responses in training")
        args.output.mkdir(parents=True, exist_ok=True)
        for key, names in (("table", BASE), ("personal", BASE + PERSONAL)):
            model = CatBoostClassifier(iterations=80, depth=5, random_seed=18, thread_count=3,
                                       verbose=False, allow_writing_files=False, loss_function="MultiClass")
            model.fit(Pool(x[:, :len(names)], y, weight=w, feature_names=names))
            model.save_model(str(args.output / f"{key}.cbm"))
            models[key] = model
        report = dict(training_games=len(data["train"]), training_responses=len(y),
                      simulator_validation=score(data["validation"], models))
        name = "simulator.json"
    (args.output / name).write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
