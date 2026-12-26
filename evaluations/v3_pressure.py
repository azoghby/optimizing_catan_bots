"""Anonymous development and price stress field. Opt in with field_for(seed, seat)."""
from itertools import permutations

from catanatron import state_functions as sf
from catanatron.models.enums import ActionType as T, RESOURCES

from bots.land_strategy import CITY, DEVELOPMENT, SETTLEMENT
from bots.v23 import exchange
from .goal_auctionv22 import Candidate as Champion
from .goal_opposition import history
from .v3_rivals import Busy


def payable(hand, need):
    return all(a >= b for a, b in zip(hand, need))


def unlocks_growth(state, hero, hand, give, take):
    after = exchange(hand, give, take)
    sites = [kind for owner, kind in state.board.buildings.values() if owner == hero]
    if (not payable(hand, CITY) and payable(after, CITY)
            and 'SETTLEMENT' in sites and sites.count('CITY') < 4):
        return True
    return (not payable(hand, SETTLEMENT) and payable(after, SETTLEMENT)
            and sites.count('SETTLEMENT') < 5 and bool(state.board.buildable_node_ids(hero)))


def dev_swap(actions, hand, cap):
    """Cheapest legal one-step bank conversion with a complete purchase left."""
    options = []
    for move in actions:
        if move.action_type != T.MARITIME_TRADE:
            continue
        paid = sum(r is not None for r in move.value[:4])
        if paid > cap:
            continue
        i, j = RESOURCES.index(move.value[0]), RESOURCES.index(move.value[-1])
        after = list(hand)
        after[i] -= paid
        after[j] += 1
        if payable(after, DEVELOPMENT):
            options.append(((paid, -after[i], i, j), move))
    if options:
        return min(options, key=lambda item: item[0])[1]


class Pressure(Busy):
    """Patient supplier. Protect parity, with a premium exception for growth."""
    limit = 2
    margin = .22
    substitutions = False
    port_cap = 3
    contest = False

    def rank(self, state, hero, choices):
        hand = tuple(sf.get_player_freqdeck(state, hero))
        viable = []
        for score, terms in choices:
            give, take = terms[:5], terms[5:10]
            loss = sum(give) - sum(take)
            if loss > 0 and not unlocks_growth(state, hero, hand, give, take):
                continue
            viable.append((score - .45 * max(0, loss) + .21 * (loss == 0), terms))
        if viable:
            return max(viable)[1]

    def decide(self, game, playable_actions):
        move = super().decide(game, playable_actions)
        state, hero = game.state, self.color
        kind = move.action_type
        by_type = {m.action_type: m for m in playable_actions}
        if kind in (T.CONFIRM_TRADE, T.ACCEPT_TRADE):
            give, take = move.value[:5], move.value[5:10]
            if kind == T.ACCEPT_TRADE:
                give, take = take, give
            if sum(give) > sum(take) and sf.get_actual_victory_points(state, hero) < 8:
                if not unlocks_growth(state, hero, sf.get_player_freqdeck(state, hero), give, take):
                    return by_type[T.CANCEL_TRADE if kind == T.CONFIRM_TRADE else T.REJECT_TRADE]
            return move
        if (state.is_initial_build_phase or state.num_turns < 25 or
                kind not in (T.ROLL, T.OFFER_TRADE, T.END_TURN, T.MARITIME_TRADE, T.BUILD_ROAD)
                or sf.get_actual_victory_points(state, hero) >= 7):
            return move
        if kind == T.ROLL:
            # Only an old, legal Knight. Leave other selected card plays alone.
            if T.PLAY_KNIGHT_CARD in by_type:
                ours = sf.get_played_dev_cards(state, hero, 'KNIGHT')
                theirs = max(sf.get_played_dev_cards(state, c, 'KNIGHT') for c in state.colors if c != hero)
                if ours <= theirs and (self.contest or ours >= 1 or theirs >= 2):
                    return by_type[T.PLAY_KNIGHT_CARD]
            return move
        if (T.END_TURN not in by_type or not state.development_listdeck or
                T.BUILD_SETTLEMENT in by_type or T.BUILD_CITY in by_type):
            return move
        if kind == T.BUILD_ROAD:
            # Leave near-award roads and road + settlement bundles alone.
            if not self.contest or sf.get_longest_road_length(state, hero) >= 3:
                return move
            hand = sf.get_player_freqdeck(state, hero)
            if payable(hand, (2, 2, 1, 1, 0)):
                return move
        if T.BUY_DEVELOPMENT_CARD in by_type:
            return by_type[T.BUY_DEVELOPMENT_CARD]
        if kind == T.BUILD_ROAD or (kind == T.OFFER_TRADE and not history(state, hero)):
            return move
        hand = sf.get_player_freqdeck(state, hero)
        if not payable(hand, DEVELOPMENT):
            return dev_swap(playable_actions, hand, self.port_cap) or move
        return move


class Mobilizer(Pressure):
    """Broader market, earlier Knight tempo, tolerates a full bank price."""
    limit = 4
    margin = .135
    substitutions = True
    port_cap = 4
    contest = True


class Dealer(Champion):
    """Retain V2.2 pricing, public inference and finishes without timed rollouts."""
    limit = 4
    budget = 0


ORDERS = tuple(permutations((Pressure, Mobilizer, Dealer)))


def field_for(seed, seat):
    if type(seed) is not int or type(seat) is not int or not 0 <= seat < 4:
        raise ValueError('Integer seed and four-player seat required')
    order = list(ORDERS[(seed // 4) % len(ORDERS)])
    order.insert(seat, None)
    return tuple(order)
