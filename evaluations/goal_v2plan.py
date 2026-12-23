"""Rank Auction's profitable bids by their contribution to complete routes to ten."""
from functools import lru_cache
from itertools import combinations
from math import comb

import numpy as np
from catanatron.state_functions import (
    get_actual_victory_points, get_dev_cards_in_hand, get_largest_army,
    get_played_dev_cards, get_player_freqdeck, get_visible_victory_points, player_can_play_dev,
)

from bots.endgame import rates
from bots.intelligence import production_rates
from bots.player import unseen_development
from bots.v20_5 import PlanningBoard
from bots.v23 import cached_distance, exchange
from .goal_auction import Candidate as Auction


@lru_cache(maxsize=4096)
def finishes(pool, draws, gap, knights):
    """Disjoint probabilities of winning via VPs alone or also needing Army.

    The unseen pool includes other seats' unknown cards. Only our draws are
    sampled, without replacement. A VP and a Knight cannot be the same card.
    """
    if gap <= 0:
        return 1., 0.
    soldiers, points, *rest = pool
    total = comb(sum(pool), draws)
    direct = army = 0
    for vp in range(min(draws, points) + 1):
        if vp >= gap:
            direct += comb(points, vp) * comb(sum(pool) - points, draws - vp)
        elif knights is not None and vp + 2 >= gap:
            army += comb(points, vp) * sum(comb(soldiers, k) * comb(sum(rest), draws - vp - k)
                                          for k in range(knights, min(draws - vp, soldiers) + 1))
    return direct / total, army / total


def corridors(board, hero):
    """Yield (houses, paid roads, new Road VP) using compatible corridors."""
    direct = set(board.buildable_node_ids(hero))
    spare = 15 - sum(c == hero for c in board.roads.values()) // 2
    options = {(0, 0)}
    if direct:
        options.add((1, 0))
    if any(b not in board.buildable_subgraph[a] for a, b in combinations(direct, 2)):
        options.add((2, 0))
    if spare > 0:
        beyond = {n for edge in board.buildable_edges(hero)
                  for n in edge if n in board.board_buildable_ids} - direct
        if beyond and not direct:
            options.add((1, 1))
        if (2, 0) not in options and any(b not in board.buildable_subgraph[a]
                                        for a in direct for b in beyond):
            options.add((2, 1))
    capture = None
    if board.road_color != hero and spare:
        capture = cached_distance(PlanningBoard.snapshot(board), hero, 3)
    for houses, roads in sorted(options):
        yield houses, roads, 0
        # Never assume a road that opens land also captures the award.
        if capture and not roads:
            yield houses, capture, 2


def plans(state, hero, gap):
    """Reprice the remaining points after every build, trade or award change."""
    board = state.board
    own = [kind for c, kind in board.buildings.values() if c == hero]
    houses, cities = own.count("SETTLEMENT"), own.count("CITY")
    owner, record = get_largest_army(state)
    knights = None
    wait = 0
    if owner != hero:
        plays = max(3, (record or 0) + 1) - get_played_dev_cards(state, hero, "KNIGHT")
        knights = max(0, plays - get_dev_cards_in_hand(state, hero, "KNIGHT"))
        wait = max(0, plays - int(player_can_play_dev(state, hero, "KNIGHT")))
    pool = unseen_development(state, hero)
    deck = min(5, len(state.development_listdeck), sum(pool))
    for added, roads, award in corridors(board, hero):
        # A city releases a house. A new settlement can be upgraded too.
        for upgrades in range(max(0, houses + added - 5), min(4 - cities, houses + added) + 1):
            left = gap - award - added - upgrades
            for draws in range(deck + 1):
                direct, army = finishes(pool, draws, left, knights)
                if direct + army > 0:
                    cost = (roads + added, roads + added, added + draws,
                            added + 2 * upgrades + draws, 3 * upgrades + draws)
                    yield cost, direct, army, wait
                if direct == 1.:
                    break
            if left <= 0:
                break


def prospects(state, hero, hands, menu):
    """Value complete bundles now and after one, three or six production cycles."""
    costs, direct, army, waits = map(np.asarray, zip(*menu))
    prices = np.asarray(rates(state.board, hero))
    income = np.asarray(production_rates(state.board, state.colors)[hero]) * 4
    balance = np.asarray(hands)[:, None, :] - costs
    urgent = max(get_visible_victory_points(state, c) for c in state.colors if c != hero) >= 8
    score = np.zeros(len(hands))
    weights = (.7, .24, .05, .01) if urgent else (.35, .3, .23, .12)
    for horizon, weight in zip((0, 1, 3, 6), weights):
        margin = balance + horizon * income
        surplus = np.maximum(0, margin)
        needs = np.maximum(0, -margin)
        if horizon:
            # Expected continuous production. Up to one spare card per cycle
            # may instead go to a domestic partner at a discounted rate.
            bank = (surplus / prices).sum(axis=-1)
            liquid = np.minimum(horizon, surplus.sum(axis=-1))
            missing = np.maximum(0., needs.sum(axis=-1) - bank - .25 * liquid)
            ready = 1 / (1 + missing)
        else:
            # Exact integer bank lots and available stock for this turn.
            ready = ((needs.sum(axis=-1) <= (surplus // prices).sum(axis=-1))
                     & (needs <= state.resource_freqdeck).all(axis=-1))
        chance = direct + army * (waits <= horizon)
        score += weight * (ready * chance).max(axis=-1)
    return score


def rank(state, hero, choices):
    """Keep Auction's price incentive, especially for bids far from a finish."""
    gap = 10 - get_actual_victory_points(state, hero)
    if not 1 <= gap <= 6 or len(choices) < 2:
        return max(choices)[1]
    menu = list(plans(state, hero, gap))
    if not menu:
        return max(choices)[1]
    hand = tuple(get_player_freqdeck(state, hero))
    hands = [exchange(hand, terms[:5], terms[5:]) for _, terms in choices]
    scores = prospects(state, hero, hands, menu)
    return max((value + 1.6 * score, terms) for (value, terms), score in zip(choices, scores))[1]


class Candidate(Auction):
    LABEL = "Auction route bids"

    def decide(self, game, playable_actions):
        self.rank = rank if game.vps_to_win == 10 and len(game.state.colors) == 4 else None
        return super().decide(game, playable_actions)
