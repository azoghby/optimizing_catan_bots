"""Counter an expensive incoming price from a prolific proposer before conceding."""
from catanatron.game import is_valid_action
from catanatron.models.enums import Action, ActionType as T
from catanatron.state_functions import get_actual_victory_points, get_player_freqdeck
from bots.endgame import rates
from bots.land_strategy import CITY, DEVELOPMENT, SETTLEMENT
from bots.v23 import exchange, shortage
from .goal_fastsearch import Candidate as Search


def frequent(state, active):
    """Use the last three turns including this one, without persistent identity."""
    rolls = offers = 0
    for rec in reversed(state.action_records):
        a = rec.action
        if a.color != active:
            continue
        if a.action_type == T.ROLL:
            rolls += 1
            if rolls == 3:
                break
        elif a.action_type == T.OFFER_TRADE:
            offers += 1
    return offers >= 4 * max(1, rolls)


def respond(game, actions, move):
    if move.action_type != T.ACCEPT_TRADE:
        return move
    s, hero = game.state, move.color
    active = s.colors[s.current_turn_index]
    gain, pay = tuple(move.value[:5]), tuple(move.value[5:10])
    if (sum(gain) != 1 or sum(pay) != 2 or max(pay) != 2
            or active == hero or not frequent(s, active)):
        return move
    hand = tuple(get_player_freqdeck(s, hero))
    if sum(hand) > s.discard_limit or get_actual_victory_points(s, hero) >= game.vps_to_win - 2:
        return move
    after = exchange(hand, pay, gain)
    prices = rates(s.board, hero)
    pieces = [kind for c,kind in s.board.buildings.values() if c == hero]
    projects = []
    if s.development_listdeck:
        projects.append(DEVELOPMENT)
    if "SETTLEMENT" in pieces and pieces.count("CITY") < 4:
        projects.append(CITY)
    if pieces.count("SETTLEMENT") < 5 and s.board.buildable_node_ids(hero):
        projects.append(SETTLEMENT)
    if any(shortage(hand, cost, prices, s.resource_freqdeck)
           and not shortage(after, cost, prices, s.resource_freqdeck) for cost in projects):
        return move
    price = gain + tuple(n//2 for n in pay)
    for rec in reversed(s.action_records):
        a = rec.action
        if a.action_type in (T.ROLL, T.END_TURN):
            break
        if a.color == hero and a.action_type == T.COUNTER_TRADE and tuple(a.value[:10]) == price:
            return next((x for x in actions if x.action_type == T.REJECT_TRADE), move)
    counter = Action(hero, T.COUNTER_TRADE, price)
    return counter if is_valid_action(actions, s, counter) else move


class Candidate(Search):
    def decide(self, game, playable_actions):
        return respond(game, playable_actions, super().decide(game, playable_actions))
