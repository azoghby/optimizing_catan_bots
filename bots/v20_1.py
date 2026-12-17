"""V20.1 opening experiment. Reweight close calls using archived self-play."""
from collections import Counter

from catanatron.models.enums import ActionType as T, RESOURCES

from .land_strategy import LandPlan
from .trade_policy import PublicSeat, TradeTable
from .v20 import Fast


def economy(terrain, first, second):
    pips, starting, numbers = Counter(), Counter(), set()
    for node in (first, second):
        for tile in terrain.adjacent_tiles[node]:
            if tile.resource:
                pips[tile.resource] += 6 - abs(7 - tile.number)
                numbers.add(tile.number)
                if node == second:
                    starting[tile.resource] += 1
    ports = {r for r, nodes in terrain.port_nodes.items() if first in nodes or second in nodes}
    return [pips[r] for r in RESOURCES] + [int(pips[r] > 0) for r in RESOURCES] + [
        starting[r] for r in RESOURCES] + [sum(6 - abs(7 - n) for n in numbers), int(None in ports),
        sum(max(pips[r] - 3, 0) for r in ports if r)]


class Fast21(Fast):
    LABEL = "v20.1 opening"
    # Conditional winner logits, one stratum per training board. Seat terms
    # cancel within a decision. See fit_opening for the reproducible fit.
    weights = (.0930, .1263, .1147, .1195, .1117, .0629, .0612, -.0042, .0455,
               .0704, .0446, .0131, .0349, .0805, .0236, -.0268, -.0671, -.0367)
    blend = .14

    def decide(self, game, playable_actions):
        state = game.state
        if (not state.is_initial_build_phase or len(state.colors) != 4 or game.vps_to_win != 10
                or playable_actions[0].action_type != T.BUILD_SETTLEMENT):
            return super().decide(game, playable_actions)
        board = state.board
        own = [n for n, (c, _) in board.buildings.items() if c == self.color]
        seats = tuple(PublicSeat(c, 0, 0) for c in state.colors)
        table = TradeTable(seats, self.color, initial=True)
        income = Counter(board.map.node_production[own[0]]) if own else Counter()
        land = LandPlan(self.color, (0,)*5, board, table, income)
        draft = {a: land.opening_site(a.value) for a in playable_actions}
        shortlist = sorted(draft, key=draft.get, reverse=True)[:5]

        def prediction(first, second):
            features = economy(board.map, first, second)
            return sum(x*w for x, w in zip(features, self.weights, strict=True))

        def score(a):
            if own:
                return draft[a] + self.blend * prediction(own[0], a.value)
            # Average over the draft's projected return picks.
            picks = land.draft.return_options(a.value)
            if not picks:
                return draft[a]
            return draft[a] + self.blend * sum(prediction(a.value, p) for p, _ in picks) / len(picks)

        return max(shortlist, key=score)


def fit_opening(cache):
    """Refit a ridge-regularized conditional logit on archived simulator boards."""
    import gzip
    import json
    import numpy as np
    from catanatron import Color, Game
    from evaluations.v18_corpus import ARCHIVE, split_for_seed

    designs, winners = [], []
    for path in sorted(cache.glob("*.json.gz")):
        key = path.name.removesuffix(".json.gz")
        source, _, seed = key.rpartition("-")
        if source not in ARCHIVE or split_for_seed(int(seed)) != "train":
            continue
        with gzip.open(path.with_name(key + ".v2.choices.gz")) as stream:
            winner = json.load(stream)["winner"]
        if not winner:
            continue
        with gzip.open(path) as stream:
            picks = [record[0] for record in json.load(stream)["records"][:16:2]]
        game = Game([Fast(c) for c in Color], seed=int(seed))
        design = []
        for seat, color in enumerate(game.state.colors):
            first, second = picks[seat], picks[7 - seat]
            if any(pick[:2] != [color.name, "BUILD_SETTLEMENT"] for pick in (first, second)):
                raise ValueError(f"Invalid snake order for {key}")
            features = economy(game.state.board.map, first[2], second[2])
            design.append(features + [int(seat == j) for j in range(4)])
        designs.append(design)
        winners.append([pick[0] == winner for pick in picks[:4]])

    if not designs:
        raise ValueError("Missing archived simulator games")
    x = np.asarray(designs, dtype=float)
    x -= x.mean(axis=1, keepdims=True)
    y = np.asarray(winners)
    weights = np.zeros(x.shape[-1])
    # Newton updates for within-board winner likelihood. Conditioning removes
    # shared board effects. The four seat intercepts are training controls.
    ridge = 160.
    flat = x.reshape(-1, len(weights))
    for _ in range(6):
        p = np.exp(x @ weights)
        p /= p.sum(axis=1, keepdims=True)
        expected = (p[:, :, None] * x).sum(axis=1)
        curvature = (p.ravel()[:, None] * flat).T @ flat - expected.T @ expected
        gradient = ((y-p)[:, :, None] * x).sum(axis=(0, 1))
        weights += np.linalg.solve(curvature + ridge*np.eye(len(weights)), gradient - ridge*weights)
    return len(designs), tuple(weights[:-4].round(4).tolist())


if __name__ == "__main__":
    from pathlib import Path
    print(fit_opening(Path(".local/midgame-study/cache")))
