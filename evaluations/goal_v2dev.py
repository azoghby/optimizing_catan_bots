"""A single recoverable sale before Auction plays a post-roll Monopoly."""
from catanatron import state_functions as sf
from catanatron.game import is_valid_action
from catanatron.models.enums import Action, ActionType as T, RESOURCES

from bots.endgame import rates
from bots.land_strategy import CITY, DEVELOPMENT, SETTLEMENT
from bots.turn_search import fund
from bots.v23 import exchange, shortage
from .goal_auction import Candidate as Auction
from .goal_opposition import history


def packages(state, hero):
    """Simultaneously affordable builds and development draws at current ports."""
    board = state.board
    pieces = list(board.buildings.values())
    upgrades = min(pieces.count((hero, "SETTLEMENT")), 4 - pieces.count((hero, "CITY")))
    can_settle = (pieces.count((hero, "SETTLEMENT")) < 5
                  and bool(board.buildable_node_ids(hero)))
    for cities in range(min(upgrades, 2) + 1):
        for houses in range(1 + int(can_settle)):
            for draws in range(min(3, len(state.development_listdeck)) + 1):
                if 0 < cities + houses + draws <= 4:
                    cost = tuple(cities * u + houses * h + draws * d
                                 for u, h, d in zip(CITY, SETTLEMENT, DEVELOPMENT))
                    yield cost, 1.55 * cities + 1.40 * houses + .84 * draws, cities, houses


def sale(state, hero, hand, index):
    """Price one input that the target resource alone cannot efficiently buy.

    Recomputed from unchanged board and bank on confirmation and recovery.
    No saved policy object or knowledge of a particular supplier is needed.
    """
    if not hand[index] or sf.get_actual_victory_points(state, hero) >= 8:
        return None
    bank = state.resource_freqdeck
    pool = tuple(19 - b - h for b, h in zip(bank, hand))
    if min(pool) < 0 or pool[index] < 3:
        return None
    hauled = list(hand)
    hauled[index] += pool[index]
    prices = rates(state.board, hero)
    plans = list(packages(state, hero))
    if not plans:
        return None

    def value(cards):
        return max(points / (1 + shortage(cards, cost, prices, bank)) ** 2
                   for cost, points, _, _ in plans)

    before = value(hauled)
    conversion = before - value(hand)
    if conversion < .60:
        return None
    choices = []
    for i, supply in enumerate(pool):
        if not supply or i == index:
            continue
        after = hauled.copy()
        after[i] += 1
        gain = value(after) - before
        # A completed sale returns its entire payment via Monopoly. Prefer
        # liquid asks when equally useful, without revealing any rival hand.
        choices.append((gain, min(4, supply), -hand[i], i))
    if not choices:
        return None
    gain, _, _, want = max(choices)
    if gain < .10:
        return None
    terms = [0] * 10
    terms[index] = min(3, hand[index])
    terms[5 + want] = 1
    return conversion + .5 * gain, pool[index], tuple(terms)


def proposal(state, hero, hand):
    """A failed bid still leaves a meaningful Monopoly without the sale."""
    choices = [q for i in range(5) if (q := sale(state, hero, hand, i))]
    return max(choices)[2] if choices else None


def recovery(state, hero, actions):
    """Replay the first original offer, including after the seat is recreated."""
    if not sf.player_can_play_dev(state, hero, "MONOPOLY"):
        return None
    hand = tuple(sf.get_player_freqdeck(state, hero))
    offers = history(state, hero)
    if len(offers) != 1:
        return None
    for record in reversed(state.action_records):
        action = record.action
        if action.action_type in (T.ROLL, T.END_TURN):
            break
        if action.color != hero or action.action_type == T.CANCEL_TRADE:
            continue
        if action.action_type not in (T.OFFER_TRADE, T.CONFIRM_TRADE):
            break
        terms = tuple(action.value[:10])
        if terms not in offers or sum(terms[5:]) != 1 or sum(n > 0 for n in terms[:5]) != 1:
            break
        i = next(j for j, n in enumerate(terms[:5]) if n)
        if action.action_type == T.CONFIRM_TRADE:
            hand = exchange(hand, terms[5:], terms[:5])
        if min(hand) < 0 or proposal(state, hero, hand) != terms:
            break
        # A counteroffer that changes the payment is a different trade.
        # Never confirm it on the assumption that its cards can be reclaimed.
        matching = [a for a in actions if a.action_type == T.CONFIRM_TRADE
                    and tuple(a.value[:10]) == terms]
        if matching:
            return max(matching, key=lambda a: sf.get_visible_victory_points(state, a.value[-1]))
        return next((a for a in actions if a.action_type == T.CANCEL_TRADE or
                     (a.action_type == T.PLAY_MONOPOLY and a.value == RESOURCES[i])), None)
    return None


def cashout(state, hero, actions):
    """After a Monopoly sale, protect a funded package from further bids."""
    if sf.get_actual_victory_points(state, hero) >= 9:
        return None
    resource = None
    for record in reversed(state.action_records):
        action = record.action
        if action.action_type in (T.ROLL, T.END_TURN):
            return None
        if action.color != hero:
            continue
        if action.action_type == T.PLAY_MONOPOLY:
            resource = RESOURCES.index(action.value)
        elif action.action_type == T.CONFIRM_TRADE and resource is not None:
            if action.value[resource] != sum(action.value[:5]):
                return None
            break
    else:
        return None
    hand = sf.get_player_freqdeck(state, hero)
    bank = state.resource_freqdeck
    prices = rates(state.board, hero)
    ranked = sorted(packages(state, hero), key=lambda p: p[1], reverse=True)
    for cost, _, cities, houses in ranked:
        payment = fund(cost, hand, bank, prices, (0,) * 5)
        if not payment:
            continue
        if payment[2]:
            return next((a for a in actions if a.action_type == T.MARITIME_TRADE
                         and a.value == payment[2]), None)
        if not cities and not houses:
            return next((a for a in actions if a.action_type == T.BUY_DEVELOPMENT_CARD), None)
        kind = T.BUILD_CITY if cities else T.BUILD_SETTLEMENT
        return max((a for a in actions if a.action_type == kind),
                   key=lambda a: sum(state.board.map.node_production[a.value].values()), default=None)
    return None


class Candidate(Auction):
    def decide(self, game, playable_actions):
        s, hero = game.state, self.color
        if len(s.colors) != 4 or game.vps_to_win != 10 or s.colors[s.current_turn_index] != hero:
            return super().decide(game, playable_actions)
        kinds = {a.action_type for a in playable_actions}
        if T.CANCEL_TRADE in kinds or T.PLAY_MONOPOLY in kinds:
            follow = recovery(s, hero, playable_actions)
            if follow:
                return follow
        move = super().decide(game, playable_actions)
        if T.PLAY_MONOPOLY not in kinds:
            if (T.END_TURN in kinds and move.action_type in (T.OFFER_TRADE, T.END_TURN)
                    and s.player_state[sf.player_key(s, hero) + "_HAS_PLAYED_DEVELOPMENT_CARD_IN_TURN"]):
                return cashout(s, hero, playable_actions) or move
            return move
        if (move.action_type not in (T.PLAY_MONOPOLY, T.OFFER_TRADE, T.END_TURN,
                                     T.BUILD_CITY, T.BUY_DEVELOPMENT_CARD)
                or self.limit == 0 or history(s, hero)
                or not any(a.action_type == T.END_TURN for a in playable_actions)):
            return move
        hand = tuple(sf.get_player_freqdeck(s, hero))
        terms = proposal(s, hero, hand)
        if terms:
            # Keep Auction's chosen resource when it wants Monopoly now.
            if move.action_type == T.PLAY_MONOPOLY and not terms[RESOURCES.index(move.value)]:
                return move
            offer = Action(hero, T.OFFER_TRADE, terms)
            if is_valid_action(playable_actions, s, offer):
                return offer
        return move
