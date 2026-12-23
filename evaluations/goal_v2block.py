"""Auction challenger. Compare leaving the robber in place with legal relocations."""
from math import exp
from types import SimpleNamespace

import numpy as np
from catanatron import state_functions as sf
from catanatron.models.actions import robber_possibilities
from catanatron.models.enums import ActionType as T, RESOURCES

from bots.endgame import rates
from bots.intelligence import production_rates
from bots.knight_inference import knight_chance
from bots.land_strategy import CITY, DEVELOPMENT, ROAD, ROAD_SETTLEMENT, SETTLEMENT
from bots.player import unseen_development
from bots.v20_5 import PlanningBoard
from bots.v23 import routes
from .goal_auction import Candidate as Auction

WORLDS = 72
DICE = np.repeat(np.arange(2, 13), (1, 2, 3, 4, 5, 6, 5, 4, 3, 2, 1))
CREDIT = np.array([1., .49, .23, .10, .04, .01, 0.])


def profile(state, color, pool, memory):
    """Prioritize scoring potential and future income, including early positions."""
    visible = sf.get_visible_victory_points(state, color)
    count = sf.get_dev_cards_in_hand(state, color)
    odds = memory.knights.odds[color]
    usable = knight_chance(pool[0], sum(pool), count, odds) if count and sum(pool) else 0.
    holder, record = sf.get_largest_army(state)
    army = holder != color and sf.get_played_dev_cards(state, color, "KNIGHT") >= max(2, record or 0)
    points = count * pool[1] / max(1, sum(pool))
    # A reserved Knight can both retake the robber and put Army in reach.
    return visible + points + 1.25 * army * usable, usable


def projects(board, state, color):
    """Give a productive upgrade or third site credit before an award is close."""
    seat = SimpleNamespace(color=color, has_road=board.road_color == color,
                           points=sf.get_visible_victory_points(state, color))
    for cost, _, points, _ in routes(board, seat, bool(state.development_listdeck), 10, cached=True):
        if cost == CITY:
            pips = max(sum(board.map.node_production[n].values()) for n, piece in board.buildings.items()
                       if piece == (color, "SETTLEMENT"))
            yield cost, 1. + 1.25 * pips
        elif cost in (SETTLEMENT, ROAD_SETTLEMENT):
            yield cost, 1.26
        elif cost == DEVELOPMENT:
            yield cost, .72
        elif cost == ROAD:
            yield cost, .28
        else:
            yield cost, float(points)


def potential(cards, bank, ratios, menu):
    """Replan for each payment. Reserve the cost before counting port lots."""
    score = np.zeros(cards.shape[:-1])
    for cost, value in menu:
        balance = cards - cost
        imports = np.minimum(np.maximum(-balance, 0), bank).sum(axis=-1)
        lots = (np.maximum(balance, 0) // ratios).sum(axis=-1)
        gap = np.maximum(-balance, 0).sum(axis=-1) - np.minimum(imports, lots)
        score = np.maximum(score, value * CREDIT[np.minimum(gap, len(CREDIT) - 1)])
    return score + .08 * cards.sum(axis=-1)


def payouts(claims, stock):
    """OpenHex pays a sole claimant up to remaining stock on a shortage."""
    demand = claims.sum(axis=-2)
    single = (claims > 0).sum(axis=-2) == 1
    return np.minimum(claims, np.where(single | (demand <= stock), stock, 0)[..., None, :])


def production(board, colors):
    totals = np.zeros((13, len(colors), 5), dtype=np.int16)
    blocks = {}
    for coord, tile in board.map.land_tiles.items():
        amounts = np.zeros_like(totals[0])
        if tile.resource:
            for node in tile.nodes.values():
                if node in board.buildings:
                    owner, kind = board.buildings[node]
                    amounts[colors.index(owner), RESOURCES.index(tile.resource)] += 1 + (kind == "CITY")
            totals[tile.number] += amounts
        blocks[coord] = (tile.number or 0, amounts)
    return totals, blocks


def evaluate(game, hero, actions, memory):
    """Compare each action and no movement on common resource and roll samples."""
    state = game.state
    if (not memory or not memory.worlds or not memory.matches(game)
            or memory.index != len(state.action_records)):
        return {}
    colors = state.colors
    own = colors.index(hero)
    hand = tuple(sf.get_player_freqdeck(state, hero))
    sizes = {c: sf.player_num_resource_cards(state, c) for c in colors}
    worlds = memory.posterior(hand, sizes, True)[2]
    if any(not worlds.get(c) for c in colors if c != hero):
        return {}
    pool = unseen_development(state, hero)
    board = PlanningBoard.snapshot(state.board)
    income = production_rates(board, colors)
    threats, relief = {}, {}
    for c in colors:
        if c == hero:
            continue
        danger, relief[c] = profile(state, c, pool, memory)
        threats[c] = danger + 1.55 * sum(income[c]) + .08 * min(7, sizes[c])
    leader = max(threats.values())
    weights = {c: .27 + .73 * exp(.85 * (danger - leader)) for c, danger in threats.items()}
    weights[hero] = -1.10
    options = [None, *actions]
    coords = [a.value[0] if a else board.robber_coordinate for a in options]
    totals, blocks = production(board, colors)
    numbers = np.array([blocks[x][0] for x in coords])
    loss = np.stack([blocks[x][1] for x in coords])
    rng = np.random.default_rng(37629)
    # Use the same resource-world index for all seats. Each theft is sampled
    # from the victim's physical copies, and credited to us in that same world.
    shared = rng.permutation((np.arange(WORLDS) + .5) / WORLDS)
    hands = np.empty((len(options), WORLDS, 4, 5), dtype=np.int16)
    hands[:, :, own] = hand
    for i, c in enumerate(colors):
        if c == hero:
            continue
        samples = np.asarray(worlds[c], dtype=np.int16)
        cards = samples[(shared * len(samples)).astype(int)]
        hands[:, :, i] = cards
        if sizes[c]:
            picks = rng.permutation((np.arange(WORLDS) + .5) / WORLDS) * sizes[c]
            indices = (np.cumsum(cards, axis=1) <= picks[:, None]).sum(axis=1)
            stolen = np.eye(5, dtype=np.int16)[indices]
            for j, move in enumerate(options[1:], 1):
                if move.value[1] == c:
                    hands[j, :, i] -= stolen
                    hands[j, :, own] += stolen

    bank = np.broadcast_to(np.array(state.resource_freqdeck, dtype=np.int16),
                           (len(options), WORLDS, 5)).copy()
    alive = np.ones(WORLDS, dtype=bool)
    scores = np.zeros(len(options))
    pre = int(not sf.player_has_rolled(state, hero))
    # Price each player at its next build phase. A lightweight material
    # estimate extends beyond it, so self-blocks still matter after rolling.
    for step in range(4 + pre):
        if step:
            rolls = rng.permutation(np.tile(DICE, WORLDS // len(DICE)))
            alive &= rolls != 7
            blocked = numbers[:, None] == rolls
            claims = totals[rolls] - loss[:, None] * blocked[:, :, None, None]
            paid = payouts(claims * alive[None, :, None, None], bank)
            hands += paid
            bank -= paid.sum(axis=2)
        if step < pre:
            continue
        i = (own + step - pre) % 4
        c = colors[i]
        value = potential(hands[:, :, i], bank, np.asarray(rates(board, c)),
                          tuple(projects(board, state, c)))
        scores += weights[c] * (value[0] - value).mean(axis=1)
        persistence = (1 - .65 * relief.get(c, 0.))
        pips = np.maximum(0, 6 - np.abs(7 - numbers))
        scores += weights[c] * .15 * persistence * loss[:, i].sum(axis=1) * pips / 9
    # Extra caution on voluntary self-blocks. Only exceptional immediate
    # gains can outweigh giving up production after our build window.
    scores -= .24 * (loss[:, own].sum(axis=1) > 0)
    return {a: float(score - scores[0]) for a, score in zip(options, scores)}


def can_hold(state, hero):
    """Do not defer a critical award play or an unblock of our own."""
    tile = state.board.map.land_tiles[state.board.robber_coordinate]
    if not tile.resource:
        return False
    owners = {state.board.buildings[n][0] for n in tile.nodes.values() if n in state.board.buildings}
    if not owners or hero in owners:
        return False
    holder, record = sf.get_largest_army(state)
    played = sf.get_played_dev_cards(state, hero, "KNIGHT")
    if holder != hero and played >= max(2, record or 0):
        return False
    if holder == hero and any(sf.get_played_dev_cards(state, c, "KNIGHT") >= played
                              and sf.get_dev_cards_in_hand(state, c) for c in state.colors if c != hero):
        return False
    return True


def reserve(state, hero, scores):
    """Keep a valuable existing blockade instead of a low-return Knight."""
    if not scores or not can_hold(state, hero):
        return False
    holder, record = sf.get_largest_army(state)
    played = sf.get_played_dev_cards(state, hero, "KNIGHT")
    margin = .02 if holder != hero and played + 1 >= max(2, record or 0) else .10
    return max(value for a, value in scores.items() if a is not None) < margin


class Candidate(Auction):
    def decide(self, game, playable_actions):
        base = super().decide(game, playable_actions)
        if base.action_type not in (T.MOVE_ROBBER, T.PLAY_KNIGHT_CARD):
            return base
        s, hero = game.state, self.color
        if (len(s.colors) != 4 or game.vps_to_win != 10 or sf.get_actual_victory_points(s, hero) >= 8
                or any(sf.get_visible_victory_points(s, c) >= 7 for c in s.colors if c != hero)):
            return base
        memory = getattr(self, "_hand_memory", None)
        if base.action_type == T.PLAY_KNIGHT_CARD:
            if not can_hold(s, hero):
                return base
            scores = evaluate(game, hero, robber_possibilities(s, hero), memory)
            if reserve(s, hero, scores):
                alternatives = [a for a in playable_actions if a != base]
                if alternatives:
                    return super().decide(game, alternatives)
            return base
        scores = evaluate(game, hero, playable_actions, memory)
        if not scores:
            return base
        best = max(playable_actions, key=scores.get)
        margin = .025 if best.value[1] == base.value[1] else .08
        return best if scores[best] > scores[base] + margin else base
