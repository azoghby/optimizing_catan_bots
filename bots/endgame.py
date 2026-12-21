"""Experimental practice decisions based on the public board and the acting seat's hand."""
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


def roll_risk(board, seat, table, distance):
    """Probability mass of rolls funding the attack, including port exchanges."""
    if len(seat.holdings) != 5:
        return 0.
    # Preserve the public hand size when converting fractional card estimates.
    hand = [floor(n) for n in seat.holdings]
    order = sorted(range(5), key=lambda i: hand[i] - seat.holdings[i])
    for i in order[:max(0, seat.hand_size - sum(hand))]:
        hand[i] += 1
    prices = rates(board, seat.color)
    cost = (distance, distance, 0, 0, 0)
    chance = 0
    for roll in range(2, 13):
        if roll == 7 and seat.hand_size > table.discard_limit:
            continue
        paid = yield_resources(board, table.bank, roll)[0] if roll != 7 else {}
        after = tuple(h + n for h, n in zip(hand, paid.get(seat.color, (0,)*5)))
        bank = tuple(n - sum(cards[i] for cards in paid.values()) for i, n in enumerate(table.bank))
        if fund(cost, after, bank, prices, (0,)*5):
            chance += 6 - abs(7-roll)
    return chance / 36


def protect_road(color, hand, board, actions, table):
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
    for seat in table.seats:
        if seat.color == color or seat.points < table.target_points - 4:
            continue
        chance = road_finish_chance(seat, table)
        if chance < .08:
            continue
        distance = capture_distance(board, seat.color, 3)
        if distance and chance * roll_risk(board, seat, table, distance) >= threshold:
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


class EndgamePolicy:
    """Opt-in until paired games justify promotion."""
    endgame_checks = True

    def select_move(self, color, hand, board, actions, offered, table):
        move = super().select_move(color, hand, board, actions, offered, table)
        if move.action_type == T.END_TURN and board.road_color == color:
            from .v20_5 import PlanningBoard
            return protect_road(color, hand, PlanningBoard.snapshot(board), actions, table) or move
        return move
