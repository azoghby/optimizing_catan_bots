"""An isolated first-draw alternative for productive, reachable opening builds."""
from dataclasses import dataclass
from time import monotonic

from catanatron import state_functions as sf
from catanatron.models.enums import Action, ActionType as T

from bots.endgame import rates
from bots.land_strategy import CITY, DEVELOPMENT, ROAD_SETTLEMENT, SETTLEMENT
from bots.v23 import shortage
from .goal_auctionv22 import Candidate as Frozen
from .goal_rfund import production
from .goal_v3plan import outcomes, projects
from .hexbridge.agent import connected


@dataclass(frozen=True)
class Target:
    cost: tuple
    node: int
    edge: tuple | None
    pips: float
    safety: float


@dataclass(frozen=True)
class Choice:
    action: Action
    target: Target | None
    saving: float
    drawing: float


def access(board, hero):
    direct = set(board.buildable_node_ids(hero))
    near = {}
    if sum(c == hero for c in board.roads.values()) < 30:
        for edge in sorted(board.buildable_edges(hero)):
            if connected(board, hero, edge):
                for n in edge:
                    if n not in direct and n in board.board_buildable_ids:
                        near.setdefault(n, edge)
    return direct, near


def targets(state, hero):
    board = state.board
    blocked = board.map.land_tiles[board.robber_coordinate]
    homes = [n for n, (c, _) in board.buildings.items() if c == hero]
    sources = {tile.resource for node in homes for tile in board.map.adjacent_tiles[node]
               if tile.resource and tile is not blocked}
    direct, near = access(board, hero)
    rival_direct, rival_near = set(), set()
    for c in state.colors:
        if c != hero:
            now, soon = access(board, c)
            rival_direct.update(now)
            rival_near.update(soon)
    for node in sorted(set(homes) | direct | set(near)):
        tiles = [t for t in board.map.adjacent_tiles[node] if t.resource and t is not blocked]
        pips = sum(6 - abs(7 - t.number) for t in tiles)
        if node in homes:
            if pips >= 8:
                yield Target(CITY, node, None, pips, 1.)
            continue
        if pips < 5:
            continue
        # Only an expansion can add production of a previously missing input.
        pips += min(2, len({t.resource for t in tiles} - sources))
        rivals = {node, *board.buildable_subgraph[node]}
        safety = .35 if rivals & rival_direct else .75 if rivals & rival_near else 1.
        edge = near.get(node)
        yield Target(ROAD_SETTLEMENT if edge else SETTLEMENT, node, edge, pips, safety)


def funded(cards, stock, prices, cost):
    if cost == ROAD_SETTLEMENT:
        # Spending a road replenishes one wood and brick before the settlement.
        # If neither hand nor bank can fund the first piece, that line is dead.
        if any(cards[i] + stock[i] < 1 for i in (0, 1)):
            return False
        stock = (stock[0]+1, stock[1]+1, *stock[2:])
    return not shortage(cards, cost, prices, stock)


def trade_chance(hand, stock, cost):
    """A one-for-one trade could close the gap without selling a required input."""
    if sum(hand) < sum(cost):
        return False
    missing = [i for i, (n, h) in enumerate(zip(cost, hand)) if n > h]
    if len(missing) != 1:
        return False
    i = missing[0]
    return cost[i] - hand[i] == 1 and stock[i] + hand[i] < 19


def score(law, cards, bank, limit, prices, options, deadline, trade_weight=.30):
    """Expected premium pips of the best affordable build on our next turn."""
    dist = outcomes(law, cards, bank, limit, deadline=deadline)
    if dist is None:
        return
    total = 0.
    for i, ((hand, stock), mass) in enumerate(dist.items()):
        if i % 16 == 0 and monotonic() >= deadline:
            return
        credit = 0.
        for target in options:
            premium = target.pips * target.safety
            if funded(hand, stock, prices, target.cost):
                credit = max(credit, premium)
                break
            if trade_weight and trade_chance(hand, stock, target.cost):
                credit = max(credit, trade_weight * premium)
        total += mass * credit
    return total / 36**4


def expand(state, hero, actions, deadline, purchase=1, *, trade_weight=.30):
    if (state.is_initial_build_phase or state.colors[state.current_turn_index] != hero
            or purchase not in (1, 2) or sf.get_visible_victory_points(state, hero) != 2
            or sf.get_dev_cards_in_hand(state, hero) + sf.get_played_dev_cards(state, hero) != purchase - 1
            or max(sf.get_visible_victory_points(state, c) for c in state.colors if c != hero) >= 6
            or monotonic() >= deadline):
        return
    end = next((a for a in actions if a.action_type == T.END_TURN), None)
    if not end or not any(a.action_type == T.BUY_DEVELOPMENT_CARD for a in actions):
        return
    rolls, bought_road, since_draw = 0, False, None
    for record in reversed(state.action_records):
        a = record.action
        if a.color != hero:
            continue
        if a.action_type == T.ROLL:
            rolls += 1
            if rolls > 6:
                return
        elif a.action_type == T.BUY_DEVELOPMENT_CARD:
            since_draw = rolls
        elif not rolls and a.action_type == T.PLAY_ROAD_BUILDING:
            return  # Free roads must not reopen the paid-road exception.
        elif not rolls and a.action_type == T.BUILD_ROAD:
            bought_road = True
    if not rolls or (purchase == 2 and since_draw is None):
        return
    hand = tuple(sf.get_player_freqdeck(state, hero))
    bank = tuple(state.resource_freqdeck)
    prices = rates(state.board, hero)
    left = tuple(h - d for h, d in zip(hand, DEVELOPMENT))
    stock = tuple(b + d for b, d in zip(bank, DEVELOPMENT))
    options = list(targets(state, hero))
    if not options or monotonic() >= deadline:
        return
    if any(funded(left, stock, prices, t.cost) for t in options):
        return  # Incumbent can obtain both immediately.
    payable = [t for t in options if funded(hand, bank, prices, t.cost)]
    if payable:
        # No speculative construction or bank conversion. Require all ingredients.
        for t in sorted(payable, key=lambda t: -t.pips):
            if any(h < n for h, n in zip(hand, t.cost)):
                continue
            kind = T.BUILD_CITY if t.cost == CITY else T.BUILD_ROAD if t.edge else T.BUILD_SETTLEMENT
            value = t.edge or t.node
            move = next((a for a in actions if a.action_type == kind and a.value == value), None)
            if move and monotonic() < deadline:
                return Choice(move, t, t.pips, 0.)
        return
    if (any(a.action_type.name.startswith("PLAY_") for a in actions)
            or any(cost != DEVELOPMENT and funded(hand, bank, prices, cost)
                   for cost in projects(state, hero))):
        return
    first_window = rolls == 1 if purchase == 1 else since_draw in (0, 1)
    if (not first_window and not bought_road) or sum(hand) >= state.discard_limit:
        return
    # After the initial window only allow holds following a road this turn.
    ordered = sorted(options, key=lambda t: -t.pips * t.safety)
    best = {}
    for t in ordered:
        best.setdefault(t.cost, t)
    options = tuple(best.values())
    law = production(state.board, hero)
    args = state.discard_limit, prices, options, deadline, trade_weight
    save = score(law, hand, bank, *args)
    if save is None or save < 2.0:
        return
    draw = score(law, left, stock, *args)
    if draw is not None and save - draw >= 1.8 and monotonic() < deadline:
        return Choice(end, None, save, draw)


class Candidate(Frozen):
    LABEL = "Auction V3 early expansion"
    PURCHASE = 1
    plan_expired = None

    def decide(self, game, playable_actions):
        move = super().decide(game, playable_actions)
        if (move.action_type == T.BUY_DEVELOPMENT_CARD and game.vps_to_win == 10
                and len(game.state.colors) == 4):
            deadline = monotonic() + .04
            change = expand(game.state, self.color, playable_actions, deadline, self.PURCHASE)
            if change is None and self.plan_expired is not None and monotonic() >= deadline:
                self.plan_expired()
            if change:
                return change.action
        return move
