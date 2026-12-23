"""Predict acceptance and direct execution of original public OpenHex offers.

All inference features use the proposer's own hand, the public bank, visible
scores, rival hand sizes and a proposed price. Training reads completed games
only. No replay, numerical library or network access is needed for inference.
"""
from collections import Counter
from functools import lru_cache
import json
from math import comb, exp, log1p, prod
from pathlib import Path

from catanatron.state_functions import (
    get_player_freqdeck, get_visible_victory_points, player_num_resource_cards,
)

MODEL = Path(__file__).with_suffix(".json")
NAMES = ("wood", "brick", "sheep", "wheat", "ore")


def _availability(stock, ask, size):
    """Chance a random size-card hand contains the entire requested bundle."""
    need = [(stock[i], n) for i, n in enumerate(ask) if n]
    if size < sum(ask) or any(q < n for q, n in need):
        return 0.
    total = sum(stock)
    other = total - sum(q for q, _ in need)

    def ways(i, slots):
        if i == len(need):
            return comb(other, slots)
        q, n = need[i]
        return sum(comb(q, j) * ways(i+1, slots-j) for j in range(n, min(slots, q)+1))

    return ways(0, size) / comb(total, size)


def features(hand, bank, points, rivals, terms):
    """Public feature vector, or None if the offer cannot possibly clear."""
    give, ask = terms[:5], terms[5:]
    if len(terms) != 10 or min(terms) < 0 or not sum(give) or not sum(ask):
        raise ValueError("Expected two nonempty five-resource bundles")
    if any(g > h for g, h in zip(give, hand)):
        return None
    stock = tuple(19 - b - h for b, h in zip(bank, hand))
    if not rivals or min(stock) < 0 or sum(stock) != sum(size for _, size in rivals):
        return None
    availability = [_availability(stock, ask, size) for _, size in rivals]
    if not any(availability):
        return None
    paid, want = sum(give), sum(ask)
    best = max(p for p, _ in rivals)
    ask_surplus = min(s - n for s, n in zip(stock, ask) if n)
    gift_supply = sum(s * n for s, n in zip(stock, give)) / paid
    # The product below is only a proxy. Finite hands are dependent.
    return (
        min(3, paid), min(3, want), int(paid > want), int(want > paid),
        sum(n > 0 for n in give), sum(n > 0 for n in ask),
        *(n / paid for n in give), *(n / want for n in ask),
        min(5, ask_surplus), log1p(gift_supply), max(availability), sum(availability),
        1 - prod(1 - p for p in availability), sum(p > 0 for p in availability),
        points, points - best, int(points >= 7), int(points >= 8),
        sum(hand), sum(hand) > 7, max(size for _, size in rivals),
        sum(size for _, size in rivals),
    )


@lru_cache(maxsize=1)
def _load():
    return json.loads(MODEL.read_text())["models"]


def _predict(models, x, outcome):
    if outcome not in ("accepted", "executed"):
        raise ValueError("Unknown trade outcome")
    if x is None:
        return 0.
    chance = 1.
    for model in ("accepted", "confirmed"):
        bias, *weights = models[model]
        value = bias + sum(a * b for a, b in zip(x, weights, strict=True))
        chance /= 1 + exp(max(-40., min(40., -value)))
        if outcome == "accepted":
            break
    return chance


def score(state, hero, terms, *, outcome="executed"):
    """Probability of at least one acceptance, or a direct deal at this price.

    Supply the acting player's original ten-number give + ask vector in
    RESOURCES order. A successful counter is a different price and is excluded.
    """
    rivals = [(get_visible_victory_points(state, c), player_num_resource_cards(state, c))
              for c in state.colors if c != hero]
    x = features(get_player_freqdeck(state, hero), state.resource_freqdeck,
                 get_visible_victory_points(state, hero), rivals, terms)
    return _predict(_load(), x, outcome)


def _bundle(cards):
    return tuple(cards.get(r, 0) for r in NAMES)


def examples(game):
    """Reconstruct seat-visible offer snapshots, then attach future outcome labels."""
    from .hexbridge.replay import BUILD_COSTS

    names = {p["color"]: p["name"] for p in game["players"]}
    hands = {c: Counter() for c in names}
    stock = Counter()
    points = Counter()
    awards = {}
    bids = {}
    accepted, executed = set(), set()

    def credit(c, gain=(), pay=()):
        hands[c].update(gain)
        hands[c].subtract(pay)
        if any(v < 0 for v in hands[c].values()):
            raise ValueError(f"Invalid hand history in {game['gameId']}")
        stock.update(gain)
        stock.subtract(pay)

    for e in game["events"]:
        k, c = e["type"], e.get("player")
        if k in ("setupSettlementPlaced", "settlementBuilt", "cityBuilt"):
            points[c] += 1
        if k in ("longestRoadAwarded", "largestArmyAwarded"):
            if awards.get(k):
                points[awards[k]] -= 2
            awards[k] = c
            if c:
                points[c] += 2
        if k in BUILD_COSTS:
            credit(c, pay=BUILD_COSTS[k])
        elif k in ("setupResourcesGranted", "yearOfPlentyPlayed"):
            credit(c, gain=e["resources"])
        elif k == "resourcesProduced":
            for color, cards in e["production"].items():
                credit(color, gain=cards)
        elif k == "resourcesDiscarded":
            credit(c, pay=e["resources"])
        elif k == "resourceStolen":
            credit(e["target"], pay=[e["resource"]])
            credit(c, gain=[e["resource"]])
        elif k == "monopolyPlayed":
            for victim, n in e["collected"].items():
                credit(victim, pay=[e["resource"]] * n)
                credit(c, gain=[e["resource"]] * n)
        elif k == "tradeProposed" and e.get("counterTo") is None:
            terms = _bundle(e["offering"]) + _bundle(e["requesting"])
            rivals = [(points[rival], sum(hands[rival].values())) for rival in hands if rival != c]
            bank = tuple(19 - stock[r] for r in NAMES)
            x = features(_bundle(hands[c]), bank, points[c], rivals, terms)
            bids[e["tradeId"]] = (names[c], x)
        elif k == "tradeAccepted":
            accepted.add(e["tradeId"])
        elif k in ("tradeExecuted", "bankTradeExecuted"):
            credit(c, gain=e["requesting"], pay=e["offering"])
            if k == "tradeExecuted":
                executed.add(e["tradeId"])
                credit(e["partner"], gain=e["offering"], pay=e["requesting"])
    for tid, (name, x) in bids.items():
        if (tid in executed and tid not in accepted) or (tid in accepted and x is None):
            raise ValueError(f"Inconsistent outcome for {game['gameId']} trade {tid}")
        yield name, x, int(tid in accepted), int(tid in executed)


def fit(data):
    """Two logistic regressions with fixed ridge penalty and unpenalized intercept."""
    import numpy as np

    def logistic(rows, label):
        x = np.asarray([r[1] for r in rows], dtype=float)
        y = np.asarray([r[label] for r in rows], dtype=float)
        mu, sd = x.mean(axis=0), np.maximum(x.std(axis=0), .1)
        X = np.column_stack([np.ones(len(y)), (x - mu) / sd])
        w = np.zeros(X.shape[1])
        ridge = np.diag([0.] + [20.] * len(mu))
        for _ in range(30):
            p = 1. / (1. + np.exp(-np.clip(X @ w, -40, 40)))
            H = X.T @ ((p * (1 - p))[:, None] * X) + ridge
            delta = np.linalg.solve(H, X.T @ (y - p) - ridge @ w)
            w += delta
            if np.max(np.abs(delta)) < 1e-8:
                break
        coef = w[1:] / sd
        return [float(w[0] - mu @ coef), *coef.tolist()]

    feasible = [r for r in data if r[1] is not None]
    return {"accepted": logistic(feasible, 2),
            "confirmed": logistic([r for r in feasible if r[2]], 3)}


def partition(archive, test):
    """Hold every bot ID from the final test out of fitting, including responders."""
    test_bots = {p["botId"] for g in test for p in g["players"]}
    ids = {g["gameId"] for g in test}
    if len(ids) != len(test):
        raise ValueError("Duplicate test games")
    train, validation = [], []
    for g in archive:
        if g["gameId"] in ids or g["status"] != "completed" or any(
                e["type"] == "playerLeft" for e in g["events"]):
            continue
        ids.add(g["gameId"])
        overlap = any(p["botId"] in test_bots for p in g["players"])
        (validation if overlap else train).append(g)
    return train, validation, test


def report(name, rows, models, train):
    from math import log
    from statistics import mean

    print(name, len(rows), "possible", sum(r[1] is not None for r in rows))
    for idx, label in enumerate(("accepted", "executed"), start=2):
        constant = mean(r[idx] for r in train)
        base = mean(r[idx] for r in train if r[1] is not None)
        labels = [r[idx] for r in rows]
        predictions = [_predict(models, r[1], label) for r in rows]

        def loss(pred):
            return -mean(log(max(1e-12, p if y else 1-p)) for p, y in zip(pred, labels))

        print(label, sum(labels), "rate / predicted", round(mean(labels), 4),
              round(mean(predictions), 4), "log loss flat / possible / learned",
              *(round(loss(ps), 5) for ps in ([constant]*len(rows),
                [base if r[1] is not None else 0. for r in rows], predictions)))


def uncertainty(test, train, models):
    """Bootstrap by whole game, preserving correlated prices and outcomes."""
    import numpy as np

    for idx, label in enumerate(("accepted", "executed"), start=2):
        base = np.mean([r[idx] for r in train])
        sums = []
        for game in test:
            rows = list(examples(game))
            prob = np.array([_predict(models, r[1], label) for r in rows])
            yes = np.array([r[idx] for r in rows])
            ratio = np.where(yes, prob/base, (1-prob)/(1-base))
            sums.append((np.log(ratio).sum(), len(rows)))
        indexes = np.random.default_rng(381).integers(len(test), size=(5000, len(test)))
        delta, sizes = np.asarray(sums)[indexes].sum(axis=1).T
        print(label, "ranked loss reduction 95%", np.quantile(delta / sizes, [.025, .975]))


def main():
    cache = Path(".local/openhex/competition")
    from .goal_sample import GAMES
    archive = [json.loads(path.read_text()) for path in sorted(cache.glob("????????????????.json"))]
    test = [json.loads((cache.parent/(gid + ".json")).read_text()) for gid in GAMES]
    train, validation, test = partition(archive, test)
    if len(train) != 44 or len(validation) != 56:
        raise ValueError("Use the pinned 100-game competition sample and 17 ranked games")
    datasets = [[r for g in games for r in examples(g)] for games in (train, validation, test)]
    models = fit(datasets[0])
    for label, data in zip(("train", "validation", "ranked"), datasets):
        report(label, data, models, datasets[0])
    report("Expert", [r for r in datasets[2] if r[0] == "CatanOfflineExpert"], models, datasets[0])
    for label, data in zip(("validation", "ranked"), datasets[1:]):
        report(label + " without theoryv1 as proposer", [r for r in data if r[0] != "theoryv1"],
               models, datasets[0])
    uncertainty(test, datasets[0], models)
    MODEL.write_text(json.dumps(dict(train=[g["gameId"] for g in train], models=models),
                                indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
