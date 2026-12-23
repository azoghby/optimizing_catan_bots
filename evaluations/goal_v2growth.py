"""Auction experiment. Protect the first income upgrade before discretionary draws."""

import numpy as np
from catanatron.game import is_valid_action
from catanatron.models.enums import Action, ActionType as T, RESOURCES
from catanatron.state_functions import (
    get_actual_victory_points, get_dev_cards_in_hand, get_played_dev_cards,
    get_player_freqdeck, get_visible_victory_points, player_num_resource_cards,
)

from bots.endgame import rates
from bots.land_strategy import CITY, DEVELOPMENT, ROAD_SETTLEMENT, SETTLEMENT
from bots.v18_plan import ROLLS, production
from bots.v20_negotiation import possible
from bots.v23 import exchange, shortage
from .goal_auction import Candidate as Auction
from .goal_opposition import bundles, history, valuation


def stagnant_turns(state, hero, active=True):
    """Completed turns without an income build or draw since the last purchase."""
    rolls = 0
    for rec in reversed(state.action_records):
        move = rec.action
        if move.color != hero:
            continue
        if move.action_type in (T.BUILD_CITY, T.BUILD_SETTLEMENT, T.BUY_DEVELOPMENT_CARD):
            break
        if move.action_type == T.ROLL:
            rolls += 1
            if rolls == 4:
                break
    return max(0, rolls - int(active))  # Exclude only an ongoing own turn.


def targets(board, hero):
    """First city and productive third-site corridors, in marginal cards per roll."""
    homes = [n for n, (c, _) in board.buildings.items() if c == hero]
    blocked = board.map.land_tiles[board.robber_coordinate]

    def output(n):
        return sum((6 - abs(7 - tile.number)) * (.5 if tile is blocked else 1.) / 36
                   for tile in board.map.adjacent_tiles[n] if tile.resource)

    if not any(board.buildings[n][1] == "CITY" for n in homes) and homes:
        yield CITY, max(map(output, homes))
    if len(homes) != 2:
        return
    direct = set(board.buildable_node_ids(hero))
    near = {n for edge in board.buildable_edges(hero)
            for n in edge if n in board.board_buildable_ids and n not in direct}
    for cost, sites in ((SETTLEMENT, direct), (ROAD_SETTLEMENT, near)):
        if sites and (cost == SETTLEMENT or sum(c == hero for c in board.roads.values()) < 30):
            yield cost, max(map(output, sites))


def growth_trade(game, hero, memory, hand, projects):
    """Offer a spare card for the missing input before paying for a draw.

    Auction ordinarily skips the bid generator when the base buyer is already
    drawing. Only suggest an immediately payable project with a plausible seller
    and enough valuation gain for Auction's normal confirmation.
    """
    state = game.state
    seen = history(state, hero)
    if len(seen) >= 2 or not memory or not memory.matches(game):
        return None
    sizes = {c: player_num_resource_cards(state, c) for c in state.colors}
    worlds = memory.posterior(hand, sizes, True)[2]
    value = valuation(state, hero)
    choices = []
    for cost, income in projects:
        if cost == ROAD_SETTLEMENT:
            continue  # A bare road does not guarantee a favorable confirmation.
        want = tuple(max(0, n - h) for n, h in zip(cost, hand))
        count = sum(want)
        if not 1 <= count <= 2 or not possible(state, hero, hand, want):
            continue
        spare = tuple(max(0, h - n) for h, n in zip(hand, cost))
        for give in bundles(spare, count):
            if give + want in seen or value(exchange(hand, give, want)) - value(hand) <= .04:
                continue
            for samples in worlds.values():
                if not samples:
                    continue
                holds = [s for s in samples if all(h >= n for h, n in zip(s, want))]
                if 2 * len(holds) < len(samples):
                    continue
                demand = sum(sum(n / (1 + h) for n, h in zip(give, s)) for s in holds)
                choices.append((income * demand / (len(samples) * count), give + want))
    if choices:
        return Action(hero, T.OFFER_TRADE, max(choices)[1])


def draw_balance(hand, move):
    """Remaining cards for a direct draw or the one bank payment funding it."""
    cards = list(hand)
    if move.action_type == T.MARITIME_TRADE:
        if all(h >= n for h, n in zip(hand, DEVELOPMENT)):
            return None  # Not a necessary draw payment.
        for r in move.value[:-1]:
            if r is not None:
                cards[RESOURCES.index(r)] -= 1
        cards[RESOURCES.index(move.value[-1])] += 1
    after = tuple(h - n for h, n in zip(cards, DEVELOPMENT))
    return after if min(after) >= 0 else None


def acceleration(hand, after, projects, payout, prices, limit, rolls=ROLLS, until_turn=4):
    """Extra production from earlier builds on paired, independent dice streams.

    At each horizon we take only the best funded project. A forced discard
    breaks an unfinished plan but cannot undo a purchase on the previous turn.
    """
    income = payout[rolls].cumsum(axis=1)
    cards = income[None, ...] + np.asarray([hand, after])[:, None, None, :]
    discard = (rolls == 7) & (cards.sum(axis=-1) > limit)
    horizons = [until_turn - 1, until_turn + 3]
    safe = ~np.logical_or.accumulate(discard, axis=-1)[:, :, horizons]
    available = cards[:, :, horizons, :]
    gains = np.zeros(safe.shape)
    for cost, output in projects:
        delta = available - cost
        need = np.maximum(-delta, 0).sum(axis=-1)
        imports = (np.maximum(delta, 0) // prices).sum(axis=-1)
        gains = np.maximum(gains, output * (safe & (need <= imports)))
    gains[:, :, 1] = np.where(gains[:, :, 0] > 0, gains[:, :, 0], gains[:, :, 1])
    lead = (gains[0] - gains[1]).mean(axis=0)
    return 4 * (lead[0] + .50 * lead[1])


def growth(game, actions, move, memory, limit):
    hero, state = move.color, game.state
    sale = move.action_type == T.ACCEPT_TRADE
    alternative = T.REJECT_TRADE if sale else T.END_TURN
    fallback = next((a for a in actions if a.action_type == alternative), None)
    if (not fallback or state.is_initial_build_phase or game.vps_to_win != 10 or len(state.colors) != 4
            or (not sale and not state.development_listdeck)
            or get_actual_victory_points(state, hero) > 5
            or max(get_visible_victory_points(state, c) for c in state.colors if c != hero) >= 7
            or get_played_dev_cards(state, hero, "KNIGHT") + get_dev_cards_in_hand(state, hero, "KNIGHT") >= 2
            or any(a.action_type in (T.BUILD_CITY, T.BUILD_SETTLEMENT) for a in actions)):
        return move
    hand = tuple(get_player_freqdeck(state, hero))
    until_turn = 4
    if sale:
        until_turn = (state.colors.index(hero) - state.current_turn_index) % 4
        if not until_turn:
            return move
        after = exchange(hand, move.value[5:10], move.value[:5])
    else:
        after = draw_balance(hand, move)
    if after is None:
        return move
    board = state.board
    prices = rates(board, hero)
    options = list(targets(board, hero))
    projects = [(cost, output) for cost, output in options if output >= 6 / 36]
    if not projects or any(not shortage(after if sale else hand, cost, prices, state.resource_freqdeck)
                           for cost, _ in options):
        return move  # Keep existing bank-funded builds and multi-purchase lines.
    if not sale and (limit is None or len(history(state, hero)) < limit):
        trade = growth_trade(game, hero, memory, hand, projects)
        if trade and is_valid_action(actions, state, trade):
            return trade
    idle = stagnant_turns(state, hero, active=not sale)
    if (idle >= 3 or sum(hand) >= state.discard_limit or
            any(a.action_type.name.startswith("PLAY_") for a in actions)):
        return move
    gain = acceleration(hand, after, projects, production(board, hero), prices,
                        state.discard_limit, until_turn=until_turn)
    return fallback if gain > .35 + .13 * idle else move


class Candidate(Auction):
    LABEL = "Auction early growth"

    def decide(self, game, playable_actions):
        move = super().decide(game, playable_actions)
        if move.action_type in (T.BUY_DEVELOPMENT_CARD, T.MARITIME_TRADE, T.ACCEPT_TRADE):
            return growth(game, playable_actions, move, getattr(self, "_hand_memory", None), self.limit)
        return move
