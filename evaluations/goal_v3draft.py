"""Return-site experiment. Hold the historical first settlement and free road fixed."""

import numpy as np
from catanatron.models.enums import ActionType as T, RESOURCES

from .goal_v3open import Frozen, draft_scores

# Independent of the archive, game RNG, and the incumbent's 28 trajectories.
DICE = np.random.default_rng(817311).integers(1, 7, (96, 16, 2)).sum(axis=-1)
DICE.setflags(write=False)
CITY = (0, 0, 0, 2, 3)
EXPANSION = (2, 2, 1, 1, 0)
DEV = (0, 0, 1, 1, 1)


def board_data(board, hero):
    payouts = np.zeros((13, 1 + max(board.map.land_nodes), 5), dtype=np.int16)
    supply = np.zeros(5)
    for tile in board.map.land_tiles.values():
        if tile.resource:
            i = RESOURCES.index(tile.resource)
            supply[i] += 6 - abs(7 - tile.number)
            for node in tile.nodes.values():
                payouts[tile.number, node, i] += 1
    rates = np.full(payouts.shape[1:], 4, dtype=np.int16)
    for resource, nodes in board.map.port_nodes.items():
        if resource:
            rates[list(nodes), RESOURCES.index(resource)] = 2
        else:
            rates[list(nodes)] = 3
    rivals = {}
    pips = np.maximum(0, 6 - abs(np.arange(13) - 7))
    for node, (seat, _) in board.buildings.items():
        if seat != hero:
            rivals[seat] = rivals.get(seat, 0) + pips @ payouts[:, node]
    # Reserve four pips per type for each rival. A zero-production rival
    # competes for that resource. Higher rates suggest possible exports.
    rivals = np.array(list(rivals.values()))
    scarcity = np.clip((supply.mean() + 2) / (supply + 2), .7, 1.5)
    scarcity *= (1 + .15 * (rivals == 0).sum(axis=0)) / (1 + .15 * (rivals > 4).sum(axis=0))
    return payouts, rates, scarcity


def hands(payouts, first, nodes, seat, dice):
    # Coharvest complementary resources on identical rolls, never independently.
    income = payouts[:, nodes] + payouts[:, first:first+1]
    turns = np.cumsum(income[dice], axis=1, dtype=np.int16)[:, seat::4]
    return turns + payouts[:, nodes].sum(axis=0, dtype=np.int16)


def funding(hand, rates, cost):
    balance = hand - np.asarray(cost, dtype=np.int16)
    gaps = np.maximum(-balance, 0)
    exports = (np.maximum(balance, 0) // rates).sum(axis=-1)
    need = gaps.sum(axis=-1)
    return need == 0, need <= exports, gaps


def utility(hand, rates, scarcity):
    best = 0.
    for cost, value in ((CITY, 1.), (EXPANSION, .9), (DEV, .38)):
        direct, ready, gaps = funding(hand, rates, cost)
        # Missing resources compete for the same bank exports. Value the
        # direct route separately so a bank-financed build still counts.
        difficulty = (gaps * scarcity).sum(axis=-1)
        score = np.where(ready, .82 + .18 * direct, .45 / (1 + difficulty))
        best = np.maximum(best, value * score)
    return np.average(best.mean(axis=0), axis=0, weights=(.15, .33, .32, .20))


def options(state, hero, actions, *, ablate=False):
    first, = [n for n, (c, _) in state.board.buildings.items() if c == hero]
    nodes = [a.value for a in actions]
    payouts, rates, scarcity = board_data(state.board, hero)
    crops = hands(payouts, first, nodes, state.colors.index(hero), DICE)
    prices = np.minimum(rates[first], rates[nodes])
    model = utility(crops, prices, scarcity)
    plain = utility(crops, prices, np.ones(5)) if ablate else None
    return [(action, base, base + .25 * model[i], base - exposure,
             base + .25 * plain[i] if ablate else None)
            for i, (action, base, exposure) in enumerate(draft_scores(state, hero, actions))]


class Candidate(Frozen):
    LABEL = 'V3 draft market'

    def decide(self, game, playable_actions):
        s = game.state
        if (s.is_initial_build_phase and len(s.colors) == 4 and game.vps_to_win == 10
                and playable_actions[0].action_type == T.BUILD_SETTLEMENT
                and 4 <= len(s.board.buildings) < 8
                and sum(c == self.color for c, _ in s.board.buildings.values()) == 1):
            self.last_search = None
            return max(options(s, self.color, playable_actions), key=lambda row: row[2])[0]
        return super().decide(game, playable_actions)
