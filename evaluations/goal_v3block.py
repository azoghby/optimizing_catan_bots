"""Keep V2.2's victim. Estimate the marginal production option after the steal."""
from collections import Counter
from functools import lru_cache

import numpy as np
from catanatron import state_functions as sf
from catanatron.models.enums import ActionType as T

from bots.endgame import rates
from bots.player import unseen_development
from bots.v23 import shortage
from .goal_auctionv22 import Candidate as Champion
from .goal_v2block import payouts, production
from .goal_v2threat import posterior
from .goal_v3trade import projects


def theft(samples):
    """Exact physical-card theft distribution in each public posterior world."""
    hands = Counter()
    for cards, frequency in Counter(map(tuple, samples)).items():
        size = sum(cards)
        if not size:
            hands[cards] += frequency
            continue
        for i, n in enumerate(cards):
            if n:
                left = cards[:i] + (n - 1,) + cards[i+1:]
                hands[left] += frequency * n / size
    return hands


def scores(game, original, actions, memory):
    """One-roll paired production, preserving V2.2's theft and finish priorities."""
    s, hero = game.state, original.color
    victim = original.value[1]
    if victim is None:
        return {}
    choices = [a for a in actions if a.action_type == T.MOVE_ROBBER and a.value[1] == victim]
    if len(choices) < 2:
        return {}
    worlds = posterior(game, hero, memory)
    if not all(worlds.get(c) for c in s.colors if c != hero):
        return {}
    pool = unseen_development(s, hero)
    stock = np.array(s.resource_freqdeck)
    claims, units = production(s.board, s.colors)
    mine = s.colors.index(hero)
    values = {}

    @lru_cache(None)
    def profile(c):
        options = tuple(projects(s, c, pool))
        ratios = rates(s.board, c)
        counts = (theft(worlds[c]) if c == victim else Counter(map(tuple, worlds[c])))
        return options, ratios, counts

    @lru_cache(None)
    def value(c, cards, bank):
        options, ratios, _ = profile(c)
        return max((p.weight / (1 + shortage(cards, p.cost, ratios, bank)) ** 2
                    for p in options), default=0.) + .08 * sum(cards)

    for action in choices:
        number, removed = units[action.value[0]]
        if not number or removed[mine].any():
            continue
        gross = payouts(claims[number], stock)
        actual = payouts(claims[number] - removed, stock)
        full_bank = tuple((stock - gross.sum(axis=0)).tolist())
        reduced_bank = tuple((stock - actual.sum(axis=0)).tolist())
        score = 0.
        for i, c in enumerate(s.colors):
            if i == mine or np.array_equal(gross[i], actual[i]):
                continue
            _, _, counts = profile(c)
            before, after = gross[i].tolist(), actual[i].tolist()
            change = 0.
            for hand, freq in counts.items():
                unblocked = tuple(h + y for h, y in zip(hand, before))
                blocked = tuple(h + y for h, y in zip(hand, after))
                change += freq * (value(c, unblocked, full_bank) - value(c, blocked, reduced_bank))
            # The victim was selected by the parent. Give a smaller credit
            # to incidental denial against another player on the same hex.
            score += (1. if c == victim else .5) * change / sum(counts.values())
        values[action] = score * (6 - abs(7 - number)) / 36
    return values


def wait_for_roll(s, hero):
    """Avoid crossing the seven-card threshold before rolling with an idle Knight."""
    if sf.player_num_resource_cards(s, hero) != 7:
        return False
    tile = s.board.map.land_tiles[s.board.robber_coordinate]
    if any(s.board.buildings.get(n, (None,))[0] == hero for n in tile.nodes.values()):
        return False
    # Preserve any immediate Army take or protection against an upcoming tie-break.
    knights = {c: sf.get_played_dev_cards(s, c, 'KNIGHT') for c in s.colors}
    highest = max(knights[c] for c in s.colors if c != hero)
    if knights[hero] >= max(2, highest):
        return False
    return any(sf.player_num_resource_cards(s, c) for c in s.colors if c != hero)


class Candidate(Champion):
    LABEL = 'Auction V3 same-victim denial'

    def decide(self, game, playable_actions):
        original = super().decide(game, playable_actions)
        return self.adjust(game, playable_actions, original)

    def adjust(self, game, playable_actions, original):
        s = game.state
        if (original.action_type not in (T.MOVE_ROBBER, T.PLAY_KNIGHT_CARD)
                or len(s.colors) != 4 or game.vps_to_win != 10
                or sf.get_actual_victory_points(s, self.color) >= 8
                or any(sf.get_visible_victory_points(s, c) >= 7 for c in s.colors if c != self.color)):
            return original
        if original.action_type == T.PLAY_KNIGHT_CARD:
            roll = next((a for a in playable_actions if a.action_type == T.ROLL), None)
            if roll and wait_for_roll(s, self.color):
                return roll
            return original
        options = scores(game, original, playable_actions, getattr(self, '_hand_memory', None))
        if original in options:
            best = max(options, key=options.get)
            if options[best] > options[original] + .015:
                return best
        return original
