"""Auction challenger. Price a transfer by the finishes it makes possible."""
from collections import Counter
from functools import lru_cache
from math import comb
from types import SimpleNamespace

from catanatron import state_functions as sf
from catanatron.models.enums import ActionType as T, RESOURCES

from bots.endgame import rates
from bots.land_strategy import SETTLEMENT
from bots.player import unseen_development
from bots.v20_5 import PlanningBoard
from bots.v23 import exchange, routes, shortage
from .goal_auction import Candidate as Auction
from .goal_opposition import close

ZERO = (0,) * 5


@lru_cache(4096)
def deals(pool, held, playable, gap, knight_odds):
    """Joint old-card capabilities and total hidden points, without replacement.

    Unplayable cards may still score. Count each hand once even if more than
    one development play could win. Only an unplayed Knight is downweighted.
    """
    knights, points, roads, monopoly, plenty = pool
    fresh = held - playable
    total = sum(pool)
    outcomes = Counter()
    for vp in range(min(playable, points, gap - 1) + 1):
        for k in range(min(knights, playable - vp) + 1):
            for r in range(min(roads, playable - vp - k) + 1):
                rest = playable - vp - k - r
                for y in range(max(0, rest - monopoly), min(plenty, rest) + 1):
                    ways = (comb(points, vp) * comb(knights, k) * comb(roads, r)
                            * comb(plenty, y) * comb(monopoly, rest - y))
                    if k:
                        ways *= knight_odds
                    for extra in range(min(fresh, points - vp, gap - vp - 1) + 1):
                        weight = ways * comb(points - vp, extra) * comb(
                            total - playable - points + vp, fresh - extra)
                        if weight:
                            outcomes[vp + extra, bool(k), bool(r), bool(y)] += weight
    mass = sum(outcomes.values())
    return tuple((*key, weight / mass) for key, weight in outcomes.items())


def playable_count(state, color, held):
    if color != state.colors[state.current_turn_index]:
        return held
    if state.player_state[sf.player_key(state, color) + "_HAS_PLAYED_DEVELOPMENT_CARD_IN_TURN"]:
        return 0
    for record in reversed(state.action_records):
        action = record.action
        if action.action_type == T.END_TURN:
            break
        if action.color == color and action.action_type == T.BUY_DEVELOPMENT_CARD:
            held -= 1
    return max(0, held)


def army_possible(state, color):
    def knights(c):
        return sf.get_played_dev_cards(state, c, "KNIGHT")

    if state.player_state[sf.player_key(state, color) + "_HAS_ARMY"]:
        return False
    return knights(color) >= max(2, max(knights(c) for c in state.colors if c != color))


def plans(board, color, limit):
    """Include a Road capture followed by an already reachable settlement."""
    seat = SimpleNamespace(color=color, has_road=board.road_color == color, points=limit)
    yield ZERO, 0, 0
    for cost, _, points, award in routes(board, seat, False, limit, cached=True):
        if not points:
            continue
        # A combined city costs neither wood nor brick. For the one-road
        # settlement extension, only one pair can be replaced by a free road.
        roads = cost[0] if award else max(0, cost[0] - 1)
        yield cost, points, roads
        if award and points == 2 and board.buildable_node_ids(color):
            houses = sum(pair == (color, "SETTLEMENT") for pair in board.buildings.values())
            if houses < 5:
                yield tuple(a + b for a, b in zip(cost, SETTLEMENT)), 3, roads


def finish_model(game, hero, rival, memory):
    """Return a decision-local function mapping resource hands to win mass."""
    s = game.state
    gap = game.vps_to_win - sf.get_visible_victory_points(s, rival)
    held = sf.get_dev_cards_in_hand(s, rival)
    if gap <= 0 or gap > 6 or (gap > 4 and not held):
        return None
    pool = unseen_development(s, hero)
    eligible = playable_count(s, rival, held)
    odds = memory.knights.odds[rival]
    hands = deals(pool, held, eligible, gap, odds)
    army = army_possible(s, rival)
    board = PlanningBoard.snapshot(s.board)
    prices = rates(board, rival)
    bank = tuple(s.resource_freqdeck)
    draws = min(2, len(s.development_listdeck), sum(pool) - held)
    projects = []
    for cost, points, roads in plans(board, rival, game.vps_to_win):
        for n in range(draws + 1):
            if points + min(pool[1], held + n) + 2 * (army and eligible > 0) < gap:
                continue
            paid = cost[:2] + tuple(x + n for x in cost[2:])
            free = min(roads, 2) if eligible and pool[2] else 0
            reduced = (paid[0] - free, paid[1] - free) + paid[2:]
            projects.append((paid, reduced, points, n))
    if not projects:
        return None

    @lru_cache(None)
    def chance(cards):
        # Best score for each draw count and each single development play.
        regular = [-10] * (draws + 1)
        building = regular.copy()
        plenty = regular.copy()
        for paid, reduced, score, n in projects:
            miss = shortage(cards, paid, prices, bank)
            if not miss:
                regular[n] = max(regular[n], score)
            else:
                if reduced != paid and not shortage(cards, reduced, prices, bank):
                    building[n] = max(building[n], score)
                # Require enough bank stock for direct imports. Ignore
                # speculative Monopoly proceeds and additional port crossings.
                if (miss <= 2 and eligible and pool[4] and sum(bank) >= 2
                        and all(x <= h + b for h, x, b in zip(cards, paid, bank))):
                    plenty[n] = max(plenty[n], score)
        mass = 0.
        for vp, knight, road, year, weight in hands:
            best = 0.
            for n, score in enumerate(regular):
                attainable = score + 2 * (army and knight)
                if road:
                    attainable = max(attainable, building[n])
                if year:
                    attainable = max(attainable, plenty[n])
                need = gap - vp - attainable
                if need <= 0:
                    best = 1.
                    break
                if need <= n:
                    unseen = sum(pool) - held
                    left = pool[1] - vp
                    best = max(best, sum(comb(left, i) * comb(unseen - left, n - i)
                                         for i in range(need, n + 1)) / comb(unseen, n))
            mass += weight * best
        return mass
    return chance


def posterior(game, hero, memory):
    if not memory or not memory.matches(game) or not memory.worlds:
        return {}
    s = game.state
    if memory.index != len(s.action_records):
        return {}
    sizes = {c: sf.player_num_resource_cards(s, c) for c in s.colors}
    return memory.posterior(sf.get_player_freqdeck(s, hero), sizes, True)[2]


def repeated_request(state, move):
    """Distinct prices for the same input suggest an active project."""
    if move.action_type == T.CONFIRM_TRADE:
        return False
    rival = state.colors[state.current_turn_index]
    prices = set()
    for record in reversed(state.action_records):
        action = record.action
        if action.action_type == T.END_TURN:
            break
        if action.action_type == T.OFFER_TRADE and action.color == rival:
            if any(a and b for a, b in zip(action.value[5:10], move.value[5:10])):
                prices.add(tuple(action.value[:5]))
    return len(prices) >= 2


def added_risk(game, move, memory):
    s, hero = game.state, move.color
    confirming = move.action_type == T.CONFIRM_TRADE
    rival = move.value[-1] if confirming else s.colors[s.current_turn_index]
    pay, take = move.value[:5], move.value[5:10]
    if confirming:
        pay, take = take, pay
    worlds = posterior(game, hero, memory).get(rival)
    if not worlds:
        return 0.
    chance = finish_model(game, hero, rival, memory)
    if chance is None:
        return 0.
    total = 0
    risk = 0.
    for cards, weight in Counter(worlds).items():
        if any(h < p for h, p in zip(cards, pay)):
            continue
        after = exchange(cards, pay, take)
        risk += weight * max(0., chance(after) - chance(cards))
        total += weight
    return risk / total if total else 0.


def wins_now(game, move):
    s, hero = game.state, move.color
    gap = game.vps_to_win - sf.get_actual_victory_points(s, hero)
    if gap > 5:
        return False
    cards = exchange(sf.get_player_freqdeck(s, hero), move.value[:5], move.value[5:10])
    prices = rates(s.board, hero)
    army = army_possible(s, hero) and sf.player_can_play_dev(s, hero, "KNIGHT")
    free = sf.player_can_play_dev(s, hero, "ROAD_BUILDING")
    plenty = sf.player_can_play_dev(s, hero, "YEAR_OF_PLENTY")
    monopoly = sf.player_can_play_dev(s, hero, "MONOPOLY")
    bank = s.resource_freqdeck
    for cost, points, roads in plans(PlanningBoard.snapshot(s.board), hero, game.vps_to_win):
        if points + 2 * army >= gap and not shortage(cards, cost, prices, bank):
            return True
        if points < gap:
            continue
        if free and roads:
            n = min(roads, 2)
            reduced = (cost[0] - n, cost[1] - n) + cost[2:]
            if not shortage(cards, reduced, prices, bank):
                return True
        if (plenty and sum(bank) >= 2 and shortage(cards, cost, prices, bank) <= 2
                and all(h + b >= need for h, b, need in zip(cards, bank, cost))):
            return True
        if monopoly:
            # Total cards outside the bank are public.
            for i, stock in enumerate(bank):
                after = cards[:i] + (19 - stock,) + cards[i + 1:]
                if not shortage(after, cost, prices, bank):
                    return True
    return False


def disrupt(game, actions, original, memory):
    """Compare expected finish mass removed by theft and a blocked next roll."""
    s, hero = game.state, original.color
    worlds = posterior(game, hero, memory)
    benefits = Counter()
    for rival, samples in worlds.items():
        chance = finish_model(game, hero, rival, memory)
        if not chance or not samples:
            continue
        distance = (s.colors.index(rival) - s.colors.index(hero)) % len(s.colors)
        weights = Counter(samples)
        stolen = Counter()
        for cards, weight in weights.items():
            for i, n in enumerate(cards):
                if n:
                    after = list(cards)
                    after[i] -= 1
                    stolen[tuple(after)] += weight * n / sum(cards)
        if not stolen:
            stolen = weights
        before = sum(chance(cards) * weight for cards, weight in weights.items())
        after = sum(chance(cards) * weight for cards, weight in stolen.items())
        for move in actions:
            coord, victim = move.value
            tile = s.board.map.land_tiles[coord]
            gain = before - after if victim == rival else 0.
            units = sum(1 + (kind == "CITY") for node in tile.nodes.values()
                        for owner, kind in [s.board.buildings.get(node, (None, None))]
                        if owner == rival)
            if units and tile.resource:
                i = RESOURCES.index(tile.resource)
                if s.resource_freqdeck[i] >= units:
                    for cards, weight in (stolen if victim == rival else weights).items():
                        paid = list(cards)
                        paid[i] += units
                        gain += weight * (chance(tuple(paid)) - chance(cards)) * (6 - abs(7 - tile.number)) / 36
            benefits[move] += gain / len(samples) / (1 + .35 * (distance - 1))
    # Do not mask our own engine unless that was Auction's original choice.
    for move in actions:
        tile = s.board.map.land_tiles[move.value[0]]
        if move != original and any(s.board.buildings.get(n, (None,))[0] == hero
                                    for n in tile.nodes.values()):
            benefits[move] = -1.
    best = max(actions, key=lambda a: benefits[a])
    return best if benefits[best] > benefits[original] + .12 else original


class Candidate(Auction):
    def decide(self, game, playable_actions):
        move = super().decide(game, playable_actions)
        if game.vps_to_win != 10 or len(game.state.colors) != 4:
            return move
        memory = getattr(self, "_hand_memory", None)
        if move.action_type == T.MOVE_ROBBER:
            return disrupt(game, playable_actions, move, memory)
        if move.action_type not in (T.ACCEPT_TRADE, T.COUNTER_TRADE, T.CONFIRM_TRADE):
            return move
        confirming = move.action_type == T.CONFIRM_TRADE
        threshold = .16 if confirming else .08
        if game.state.board.road_color == self.color:
            threshold *= .5
        if repeated_request(game.state, move):
            threshold *= .75
        if added_risk(game, move, memory) < threshold or (confirming and wins_now(game, move)):
            return move
        if confirming:
            safe = [a for a in playable_actions if a.action_type == T.CONFIRM_TRADE
                    and a != move and (wins_now(game, a) or added_risk(game, a, memory) < threshold)]
            if getattr(self, "reprice", False):
                from .goal_v2margin import best_exchange
                safe.extend(a for a in playable_actions if a.action_type == T.CANCEL_TRADE)
                alternative = best_exchange(game, self.color, safe, memory, True)
            else:
                alternative = close(game.state, self.color, safe, True)
            if alternative:
                return alternative
        fallback = T.CANCEL_TRADE if confirming else T.REJECT_TRADE
        return next((a for a in playable_actions if a.action_type == fallback), move)
