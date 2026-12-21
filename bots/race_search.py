"""Compare robber destinations by the finish they allow before our next turn."""
import numpy as np
from catanatron.models.enums import RESOURCES

WORLDS = 64


def sample_hand(rng, expected, size):
    """Round estimated counts jointly; every sampled hand has the public size."""
    if size == 0:
        return np.zeros((WORLDS, 5), dtype=int)
    weights = np.maximum(0., expected)
    if not weights.sum():
        weights = np.ones(5)
    boundaries = np.cumsum(weights * (size / weights.sum()))
    rounded = np.floor(boundaries + rng.random((WORLDS, 1))).astype(int)
    return np.diff(rounded, axis=1, prepend=0)


def discard_excess(cards, seven, limit, routes):
    """Simulated rivals protect the closest scoring recipe when a seven hits."""
    sizes = cards.sum(axis=1)
    rows = np.flatnonzero(seven & (sizes > limit))
    if not len(rows):
        return
    held = cards[rows].copy()
    recipes = np.asarray([cost for cost, _ in routes])
    gaps = np.maximum(recipes[None, :, :] - held[:, None, :], 0).sum(axis=2)
    preferred = recipes[gaps.argmin(axis=1)]
    owed = sizes[rows] // 2
    for n in range(int(owed.max())):
        active = np.flatnonzero(owed > n)
        surplus = np.where(held[active] > 0, held[active] - preferred[active], -100)
        give = surplus.argmax(axis=1)
        held[active, give] -= 1
    cards[rows] = held


def scoring_routes(board, seat):
    """Augment one-build routes with legal two-point finishes."""
    routes = list(seat.forecast.routes)
    houses = sum(owner == seat.color and kind == "SETTLEMENT"
                 for owner, kind in board.buildings.values())
    cities = sum(owner == seat.color and kind == "CITY"
                 for owner, kind in board.buildings.values())
    if houses >= 2 and cities <= 2:
        routes.append(((0, 0, 0, 4, 6), 2))
    sites = board.buildable_node_ids(seat.color)
    if not sites and houses < 5:
        used = sum(owner == seat.color for owner in board.roads.values()) // 2
        if used < 15 and any(n in board.board_buildable_ids
                              for edge in board.buildable_edges(seat.color) for n in edge):
            routes.append(((2, 2, 1, 1, 0), 1))
    if sites and cities < 4:
        # If all five houses are deployed, upgrade first to free a piece;
        # otherwise the newly placed settlement can itself be upgraded.
        routes.append(((1, 1, 1, 3, 3), 2))
    if houses <= 3 and len(sites) >= 2 and any(
        b not in board.buildable_subgraph[a] for a in sites for b in sites if a != b
    ):
        routes.append(((2, 2, 2, 2, 0), 2))
    return routes


def hidden_deals(rng, table, observer):
    """Sample rival cards and the next purchase jointly from the unseen pool."""
    pool = table.unseen_development or (14, 5, 2, 2, 2)
    deck = np.repeat(np.arange(len(pool)), pool)
    deals = rng.permuted(np.tile(deck, (WORLDS, 1)), axis=1)
    held = {}
    valid = np.ones(WORLDS, dtype=bool)
    offset = 0
    for seat in table.seats:
        if seat.color == observer:
            continue
        cards = deals[:, offset:offset + seat.dev_count]
        hidden = (cards == 1).sum(axis=1)
        valid &= seat.points + hidden < table.target_points
        held[seat.color] = hidden, (cards == 0).any(axis=1)
        offset += seat.dev_count
    top_point = deals[:, offset] == 1 if offset < len(deck) else np.zeros(WORLDS, dtype=bool)
    return held, valid, top_point


def finish_risk(board, color, table, moves):
    """For each move estimate the chance that any rival can finish before we act again.

    Compare every block/steal against the same dice, estimated cards and hidden
    VP/knight draws. A later seven ends the block; future robber destinations,
    domestic trades and draws after the first development purchase are omitted.
    """
    ordered = [s.color for s in table.seats]
    rivals = [s for s in table.seats if s.color != color and s.forecast
              and s.points + s.dev_count + 2 >= table.target_points]
    if not rivals or color not in ordered:
        return {}
    # This RNG belongs to the evaluator. Candidate comparisons must not advance
    # the game's random stream or depend on its seed.
    rng = np.random.default_rng(78607)
    rolls = rng.integers(1, 7, (WORLDS, len(ordered), 2)).sum(axis=2)
    losses = {move: np.zeros(WORLDS, dtype=bool) for move in moves}
    held, valid, top_point = hidden_deals(rng, table, color)
    if not valid.any():
        return {}
    army_target = max([3] + [s.knights + 1 for s in table.seats if s.has_army])
    for seat in rivals:
        distance = (ordered.index(seat.color) - ordered.index(color)) % len(ordered)
        dice = rolls[:, :distance]
        active = np.cumsum(dice == 7, axis=1) == 0
        if seat.hand_worlds:
            worlds = np.asarray(seat.hand_worlds)
            hand = worlds[rng.integers(len(worlds), size=WORLDS)]
        else:
            hand = sample_hand(rng, seat.holdings, seat.hand_size)
        steal = np.zeros_like(hand)
        if seat.hand_size:
            pick = rng.integers(0, seat.hand_size, WORLDS)
            indexes = (np.cumsum(hand, axis=1) <= pick[:, None]).sum(axis=1)
            steal[np.arange(WORLDS), indexes] = 1

        hidden_points, has_knight = held[seat.color]
        army = (not seat.has_army and seat.knights + 1 >= army_target) & has_knight
        needed = table.target_points - seat.points - hidden_points - 2 * army

        payouts = np.zeros((13, 5), dtype=int)
        blocked = {}
        for coord, tile in board.map.land_tiles.items():
            if not tile.resource:
                continue
            units = sum(2 if kind == "CITY" else 1 for n in tile.nodes.values()
                        for c, kind in [board.buildings.get(n, (None, None))] if c == seat.color)
            if units:
                i = RESOURCES.index(tile.resource)
                payouts[tile.number, i] += units
                blocked[coord] = (i, units * ((dice == tile.number) & active))
        income = payouts[dice]
        gross = hand + income.sum(axis=1)
        routes = scoring_routes(board, seat)
        if table.endgame and not seat.has_road and np.any(needed <= 2):
            from .endgame import capture_distance
            roads = capture_distance(board, seat.color, 3)
            if roads:
                routes.append(((roads, roads, 0, 0, 0), 2))
        dev_cost = (0, 0, 1, 1, 1)
        discard_routes = routes + [(dev_cost, 1)]
        ratios = np.asarray(seat.forecast.ratios)
        # Reuse evaluations when a choice affects neither this seat's income nor hand.
        estimates = {}
        for move in moves:
            coord, victim = move.value
            key = (coord if coord in blocked else None, victim == seat.color)
            if key not in estimates:
                if np.any((gross.sum(axis=1) > table.discard_limit) & (dice == 7).any(axis=1)):
                    cards = hand - steal if key[1] else hand.copy()
                    for step in range(distance):
                        cards += income[:, step]
                        if key[0] is not None:
                            i, lost = blocked[coord]
                            cards[:, i] -= lost[:, step]
                        discard_excess(cards, dice[:, step] == 7, table.discard_limit, discard_routes)
                else:
                    cards = gross - steal if key[1] else gross.copy()
                    if key[0] is not None:
                        i, lost = blocked[coord]
                        cards[:, i] -= lost.sum(axis=1)
                can_win = needed <= 0
                for cost, points in routes:
                    delta = cards - cost
                    can_pay = (np.maximum(delta, 0) // ratios).sum(axis=1) >= np.maximum(-delta, 0).sum(axis=1)
                    can_win |= (needed <= points) & can_pay
                if np.any(top_point & (needed == 1)):
                    delta = cards - dev_cost
                    can_buy = (np.maximum(delta, 0) // ratios).sum(axis=1) >= np.maximum(-delta, 0).sum(axis=1)
                    can_win |= (needed == 1) & top_point & can_buy
                estimates[key] = can_win
            losses[move] |= estimates[key]
    # Weight whole deals, never individual seats in isolation. A Knight less
    # likely to be held by one seat is still in the deck or another hand.
    weights = valid.astype(float)
    for seat in table.seats:
        if seat.color in held and seat.knight_odds < 1:
            weights[held[seat.color][1]] *= seat.knight_odds
    mass = weights.sum()
    return {move: float(weights[worlds].sum() / mass) for move, worlds in losses.items()}
