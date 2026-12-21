"""Experimental practice decisions based on the public board and the acting seat's hand."""
from collections import Counter
from dataclasses import replace
from functools import lru_cache
from math import comb, floor

from catanatron.apply_action import yield_resources
from catanatron.models.enums import ActionType as T, RESOURCES

from .turn_search import fund
from .land_strategy import ROAD


def road_finish_chance(seat, table):
    """Chance of sufficient hidden points or one Knight alongside PAID roads.

    The holder keeps ties. A Knight and Road Building cannot both be played.
    """
    if seat.has_road:
        return 0.
    gap = table.target_points - seat.points - 2
    if gap <= 0:
        return 1.
    if not seat.dev_count or not table.unseen_development:
        return 0.
    target = max([3] + [s.knights + 1 for s in table.seats if s.has_army])
    army = not seat.has_army and seat.knights + 1 >= target
    knights, vp, *rest = table.unseen_development
    other = sum(rest)
    held = min(seat.dev_count, knights + vp + other)
    eligible = table.playable_hidden if table.turn_color == seat.color else None
    win = total = 0.
    for points in range(min(held, vp, gap + 1) + 1):
        left = held - points
        no_knight = comb(other, left)
        with_knight = (comb(other + knights, left) - no_knight) * seat.knight_odds
        ways = comb(vp, points)
        total += ways * (no_knight + with_knight)
        if points >= gap:
            win += ways * (no_knight + with_knight)
        elif army and points + 2 >= gap:
            if eligible is None or eligible >= held:
                win += ways * with_knight
            elif eligible:
                # Cards bought this turn may be VP, but cannot supply a Knight.
                for k in range(1, min(knights, left)+1):
                    count = comb(knights, k) * comb(other, left-k)
                    usable = 1 - comb(held-eligible, k) / comb(held, k)
                    win += ways * count * usable * seat.knight_odds
    return win / total if total else 0.


def capture_distance(board, color, limit):
    """Bounded search for extensions and joins, respecting blocked intersections."""
    used = sum(c == color for c in board.roads.values()) // 2
    limit = min(limit, 15 - used)
    target = max(5, board.road_length + 1)
    if used + limit < target:
        return None
    remaining = 240
    for depth in range(max(1, target - used), limit + 1):
        seen = set()

        def extend(pos, path):
            nonlocal remaining
            children = []
            for edge in sorted(pos.buildable_edges(color)):
                edges = path | {edge}
                if edges in seen:
                    continue
                if not remaining:
                    return False
                remaining -= 1
                seen.add(edges)
                trial = pos.copy()
                trial.build_road(color, edge)
                if trial.road_color == color:
                    return True
                if len(edges) < depth:
                    children.append((trial, edges))
            children.sort(key=lambda pair: pair[0].road_lengths[color], reverse=True)
            return any(extend(*child) for child in children)
        if extend(board, frozenset()):
            return depth
    return None


def rates(board, color):
    ports = board.get_player_port_resources(color)
    return tuple(2 if r in ports else 3 if None in ports else 4 for r in RESOURCES)


def plausible_hands(seat):
    if seat.hand_worlds:
        return Counter(seat.hand_worlds)
    if len(seat.holdings) != 5:
        return {}
    # Preserve the public hand size when converting fractional card estimates.
    hand = [floor(n) for n in seat.holdings]
    order = sorted(range(5), key=lambda i: hand[i] - seat.holdings[i])
    for i in order[:max(0, seat.hand_size - sum(hand))]:
        hand[i] += 1
    return {tuple(hand): 1}


def roll_risk(board, seat, table, distance, *, extra_bank=None):
    """Mass of funded attacks. With a defense, count only attacks it can stop."""
    hands = plausible_hands(seat)
    if not hands:
        return 0.
    prices = rates(board, seat.color)
    cost = (distance, distance, 0, 0, 0)
    extra = (distance + 1, distance + 1, 0, 0, 0)
    spare = 15 - sum(c == seat.color for c in board.roads.values()) // 2
    chance = 0

    def production(bank, roll):
        paid = yield_resources(board, bank, roll)[0] if roll != 7 else {}
        stock = tuple(n - sum(cards[i] for cards in paid.values()) for i, n in enumerate(bank))
        return paid.get(seat.color, (0,)*5), stock

    for roll in range(2, 13):
        if roll == 7 and seat.hand_size > table.discard_limit:
            continue
        income, bank = production(table.bank, roll)
        if extra_bank is not None and spare > distance:
            defended, stock = production(extra_bank, roll)
        for hand, weight in hands.items():
            after = tuple(h + n for h, n in zip(hand, income))
            if not fund(cost, after, bank, prices, (0,)*5):
                continue
            if extra_bank is not None and spare > distance:
                # Conservatively assume there is room to build one more road.
                more = tuple(h + n for h, n in zip(hand, defended))
                if fund(extra, more, stock, prices, (0,)*5):
                    continue
            chance += weight * (6 - abs(7-roll))
    return chance / (36 * sum(hands.values()))


def protect_road(color, hand, board, actions, table, samples=None, reserve=None):
    if board.road_color != color or not table.bank or table.free_roads:
        return None
    payment = fund(ROAD, hand, table.bank, rates(board, color), (0,)*5)
    if not payment or sum(c == color for c in board.roads.values()) >= 30:
        return None
    # A port-funded defense can consume an entire next build. Demand more
    # evidence for that sacrifice when we still need several points ourselves.
    extra_cards = sum(hand) - sum(payment[0]) - 2
    threshold = .04 + .04 * extra_cards * max(0, table.target_points - table.own_points - 1)
    threats = []
    opportunity = None
    for seat in table.seats:
        if seat.color == color or seat.points < table.target_points - 4:
            continue
        chance = road_finish_chance(seat, table)
        if chance < .08:
            continue
        distance = capture_distance(board, seat.color, 3)
        if not distance:
            continue
        if samples and not seat.hand_worlds:
            seat = replace(seat, hand_worlds=samples().get(seat.color, ()))
        danger = chance * roll_risk(board, seat, table, distance, extra_bank=payment[1])
        if danger < threshold:
            continue
        if reserve and opportunity is None:
            opportunity = reserve(color, hand, board, table, payment)
        if danger >= (opportunity or 0.):
            threats.append((seat, distance))
    if not threats:
        return None
    # Verify a legal extension exists before spending on a port conversion.
    for edge in sorted(board.buildable_edges(color)):
        trial = board.copy()
        trial.build_road(color, edge)
        if trial.road_length <= board.road_length:
            continue
        if not any(capture_distance(trial, s.color, n) is None for s, n in threats):
            continue
        kind, value = (T.MARITIME_TRADE, payment[2]) if payment[2] else (T.BUILD_ROAD, edge)
        return next((a for a in actions if a.action_type == kind and a.value == value), None)
    return None


def monopoly_loss(board, table, receive, pay, after, value):
    """Discount a windfall if a playable Monopoly could take the payment back."""
    pool = table.unseen_development
    if not table.playable_hidden or not pool or not pool[3] or not table.bank:
        return 0.
    i = max(range(5), key=receive.__getitem__)
    if receive[i] < 3 or not all(table.bank[j] >= n for j,n in enumerate(pay)):
        return 0.
    rate = rates(board, table.turn_color)[i]
    # Near-bank prices from a specialized port also warrant some caution.
    if receive[i] < rate * sum(pay) and not (rate == 2 and receive[i] > sum(pay)):
        return 0.
    total = sum(pool)
    held = min(total, table.playable_hidden)
    prior = 1 - comb(total - pool[3], held) / comb(total, held)
    # Heuristic odds multiplier, not a fitted posterior. The trap is more
    # attractive when supply is concentrated outside the bank.
    crowd = max(0, 19 - table.bank[i] - receive[i])
    odds = 1 + min(5, crowd / 2) * (receive[i] / rate)
    risk = prior * odds / (1 - prior + prior * odds)
    stripped = after[:i] + (0,) + after[i+1:]
    return risk * max(0., value(after) - value(stripped))


class RoadGuard:
    """Only reconsider a pass. Never replace an active build or a winning move."""

    def select_move(self, color, hand, board, actions, offered, table):
        self._road_context = (hand, table)
        return super().select_move(color, hand, board, actions, offered, table)

    def decide(self, game, playable_actions):
        # Planners can replace a provisional pass with a stronger build.
        # Wait for their final decision before spending anything.
        self._road_context = None
        move = super().decide(game, playable_actions)
        context, self._road_context = self._road_context, None
        board, color = game.state.board, self.color
        if context and move.action_type == T.END_TURN and board.road_color == color:
            from .v20_5 import PlanningBoard
            hand, table = context

            @lru_cache(maxsize=1)
            def samples():
                memory = getattr(self, "_hand_memory", None)
                sizes = {s.color: s.hand_size for s in table.seats}
                return memory.posterior(hand, sizes, True)[2] if memory else {}

            return protect_road(color, hand, PlanningBoard.snapshot(board),
                                playable_actions, table, samples, getattr(self, "reserve", None)) or move
        return move


class EndgamePolicy(RoadGuard):
    """Broader trade, Monopoly and robber trials remain separate."""
    endgame_checks = True
