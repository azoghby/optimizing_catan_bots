"""Public development-draw odds and the next two rounds of the Largest Army race."""
from functools import lru_cache
from math import comb

from catanatron.models.enums import Action, ActionType as T, RESOURCES

from .land_strategy import CITY, DEVELOPMENT
from .production_forecast import RoundForecast


@lru_cache(maxsize=4096)
def _point_allocations(vp, nonvp, seats):
    """Mass by number of VP cards left undealt, excluding already-won hands."""
    if not seats:
        return ((vp, 1.),)
    held, maximum = seats[0]
    ways = comb(vp + nonvp, held)
    masses = {}
    for n in range(max(0, held - nonvp), min(held, vp, maximum) + 1):
        p = comb(vp, n) * comb(nonvp, held - n) / ways
        for left, mass in _point_allocations(vp - n, nonvp - held + n, seats[1:]):
            masses[left] = masses.get(left, 0.) + p * mass
    return tuple(masses.items())


def point_draw_chance(table, color, pool, draws=1, needed=1):
    """Chance of drawing at least needed VP cards, using observable deck facts."""
    total, points = sum(pool), pool[1]
    seats = tuple((getattr(s, 'dev_count', 0), max(0, table.target_points - getattr(s, 'points', 0) - 1))
                  for s in table.seats if s.color != color)
    deck = total - sum(n for n, _ in seats)
    draws = min(draws, deck)
    if draws < needed or points < needed:
        return 0.
    # Without a binding constraint any unseen card is exchangeable with the top.
    if all(limit >= min(n, points) for n, limit in seats):
        populations = ((points, 1.),)
        deck = total
    else:
        populations = _point_allocations(points, total - points, seats)
    mass = sum(p for _, p in populations)
    if not mass:
        return 0.
    return sum(p * sum(comb(v, k) * comb(deck - v, draws - k)
                       for k in range(max(needed, draws - deck + v), min(draws, v) + 1))
               for v, p in populations) / (mass * comb(deck, draws))


@lru_cache(maxsize=4096)
def _allocations(knights, others, counts):
    """Exact joint Knight counts conditioned on drawing a Knight ourselves."""
    if not counts:
        return (((), 1.),)
    n = counts[0]
    ways = comb(knights + others, n)
    result = []
    for k in range(max(0, n - others), min(knights, n) + 1):
        probability = comb(knights, k) * comb(others, n - k) / ways
        for tail, mass in _allocations(knights - k, others - n + k, counts[1:]):
            result.append(((k,) + tail, probability * mass))
    return tuple(result)


def _race_value(played, held, holder, can_play_now, extra, winning):
    """Turn order starts with self. Ties keep the incumbent. A new card waits."""
    played, held = list(played), list(held)

    def play(seat):
        nonlocal holder
        if held[seat]:
            held[seat] -= 1
            played[seat] += 1
            if played[seat] >= 3 and (holder is None or played[seat] > played[holder]):
                holder = seat
                return winning[seat]
        return False

    if can_play_now and play(0):
        return 3.
    held[0] += extra
    value = 0.
    for discount, remaining_weight in ((.60, 1.), (.40, .40)):
        for i in range(1, len(played)):
            if play(i):
                return value - 3. * remaining_weight
        if play(0):
            return value + 3. * remaining_weight
        award = 2. if holder == 0 else 0.
        if holder not in (0, None):
            award -= .65
        # Matching the incumbent is valuable even when one further Knight
        # would still be needed. Acquiring the third Knight first is better.
        if holder not in (0, None) and played[0] == played[holder]:
            award += .55
        value += discount * award
    return value


@lru_cache(maxsize=8192)
def _knight_leverage(played, counts, held, holder, can_play_now, knights, vp, unseen, winning, limits, odds):
    if not knights or sum(counts) >= unseen:
        return 0.
    leverage, mass = 0., 0.
    for rival_hands, p in _allocations(knights - 1, unseen - knights, counts):
        if any(cap < min(n - k, vp) for n, k, cap in zip(counts, rival_hands, limits)):
            spaces = tuple((n - k, cap) for n, k, cap in zip(counts, rival_hands, limits))
            p *= sum(m for _, m in _point_allocations(vp, unseen - knights - vp, spaces))
        for n, likelihood in zip(rival_hands, odds):
            if n:
                p *= likelihood
        mass += p
        hands = (held,) + rival_hands
        gain = (_race_value(played, hands, holder, can_play_now, 1, winning)
                - _race_value(played, hands, holder, can_play_now, 0, winning))
        leverage += p * gain
    return leverage / mass if mass else 0.


def knight_leverage(table, color, actions, pool):
    """Marginal award value conditional on the purchased card being a Knight."""
    total = sum(pool)
    own = next((i for i, s in enumerate(table.seats) if s.color == color), None)
    if own is None:
        return 0.
    seats = table.seats[own:] + table.seats[:own]
    played = tuple(s.knights for s in seats)
    counts = tuple(s.dev_count for s in seats[1:])
    if sum(counts) >= total:
        return 0.
    holder = next((i for i, s in enumerate(seats) if s.has_army), None)
    can_play = any(a.action_type == T.PLAY_KNIGHT_CARD for a in actions)
    winning = tuple((table.own_points if i == 0 else s.points) - 2 * s.has_army + 2 >= table.target_points
                    for i, s in enumerate(seats))
    limits = tuple(max(0, table.target_points - s.points - 1) for s in seats[1:])
    return _knight_leverage(played, counts, table.own_knights_in_hand, holder, can_play,
                            pool[0], pool[1], total, winning, limits,
                            tuple(getattr(s, "knight_odds", 1.) for s in seats[1:]))


def port_city_target(land, exchange):
    """City enabled by this exact legal exchange, when the alternative is buying a card."""
    if land.cities >= 4 or not land.settlements or all(h >= n for h, n in zip(land.hand, CITY)):
        return None
    cards = list(land.hand)
    for resource in exchange.value[:-1]:
        if resource:
            cards[RESOURCES.index(resource)] -= 1
    cards[RESOURCES.index(exchange.value[-1])] += 1
    if not all(h >= n for h, n in zip(cards, CITY)):
        return None
    if all(h >= c + d for h, c, d in zip(cards, CITY, DEVELOPMENT)):
        return None
    targets = (Action(land.color, T.BUILD_CITY, n) for n, kind in land.own.items() if kind == 'SETTLEMENT')
    return max(targets, key=land.score).value


def army_purchase(land, actions, build):
    """Reconsider an affordable city against the value of one development draw."""
    if land.table.own_points + 1 >= land.table.target_points:
        return build
    target = build.value
    if build.action_type == T.MARITIME_TRADE and land.table.compare_port_city:
        if not any(a.action_type == T.BUY_DEVELOPMENT_CARD for a in actions):
            return build
        target = port_city_target(land, build)
        if target is None:
            return build
    elif build.action_type != T.BUILD_CITY:
        return build
    buy = next((a for a in actions if a.action_type == T.BUY_DEVELOPMENT_CARD), None)
    if buy is None or all(h >= c + d for h, c, d in zip(land.hand, CITY, DEVELOPMENT)):
        return build
    table, color = land.table, land.color
    pool = table.unseen_development
    total = sum(pool)
    if not total:
        return build
    leverage = knight_leverage(table, color, actions, pool)
    # A point helps immediately. Other action cards mature on the next turn.
    # Only an Army-relevant Knight or a VP-rich pool justifies this exception.
    vp = point_draw_chance(table, color, pool)
    if leverage <= 0 and vp <= .5:
        return build
    knight = (1 - vp) * pool[0] / max(1, total - pool[1])
    draw_value = vp + knight * (.30 + leverage) + (1 - vp - knight) * .55

    # The city gains one point and doubles production on exactly these hexes.
    # Buying preserves extra ore and wheat, sometimes allowing the city a
    # round later; discount the value of accelerating a likely next-round city.
    forecast = RoundForecast(land.board, color, len(table.seats))
    after = tuple(h - d for h, d in zip(land.hand, DEVELOPMENT))
    catch_up = forecast.chance(after, CITY)
    blocked = land.board.map.land_tiles[land.board.robber_coordinate]
    income = sum((6 - abs(7 - t.number)) / 36 * (.5 if t is blocked else 1.)
                 for t in land.board.map.adjacent_tiles[target] if t.resource)
    lead = max((s.threat for s in table.seats if s.color != color), default=0)
    rounds = min(4., max(1., table.target_points - lead))
    city_value = 1. + rounds * len(table.seats) * income / 5. - .55 * catch_up
    return buy if draw_value > city_value else build
