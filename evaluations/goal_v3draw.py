"""Experimental nine-point correction to a bank import that strands a VP draw."""
from catanatron import state_functions as sf
from catanatron.models.enums import ActionType as T, RESOURCES

from bots.endgame import rates
from bots.land_strategy import DEVELOPMENT
from bots.player import unseen_development
from bots.turn_search import fund
from bots.v23 import shortage
from .goal_auctionv22 import Candidate as Frozen
from .goal_rproof import finish
from .goal_v2win import secure


def redirect(state, hero, move, actions):
    """Recover a funded pass or keep the original supplier bundle and price."""
    if (move.action_type not in (T.END_TURN, T.MARITIME_TRADE) or move not in actions
            or not state.development_listdeck or sf.get_actual_victory_points(state, hero) != 9
            or state.is_initial_build_phase or state.is_road_building or state.current_color() != hero
            or state.colors[state.current_turn_index] != hero or not sf.player_has_rolled(state, hero)
            or not any(a.action_type == T.END_TURN for a in actions)):
        return
    pool = unseen_development(state, hero)
    if min(pool) < 0 or sum(pool) < len(state.development_listdeck) or 4 * pool[1] < sum(pool):
        return
    held = sf.get_player_freqdeck(state, hero)
    bank = state.resource_freqdeck
    if move.action_type == T.END_TURN:
        payment = fund(DEVELOPMENT, held, bank, rates(state.board, hero), (0,)*5)
        if payment is None:
            return
        if payment[2] is None:
            return next((a for a in actions if a.action_type == T.BUY_DEVELOPMENT_CARD), None)
        return next((a for a in actions if a.action_type == T.MARITIME_TRADE
                     and a.value == payment[2]), None)
    missing = [r for r, n, h in zip(RESOURCES, DEVELOPMENT, held) if n > h]
    if len(missing) != 1 or move.value[-1] == missing[0]:
        return
    target = RESOURCES.index(missing[0])
    if not bank[target]:
        return
    paid = tuple(move.value[:-1].count(r) for r in RESOURCES)
    left = tuple(h-n for h,n in zip(held, paid))
    if any(h + (i == target) < n for i,(h,n) in enumerate(zip(left, DEVELOPMENT))):
        return
    current = tuple(int(r == move.value[-1]) for r in RESOURCES)
    after = tuple(h+n for h,n in zip(left, current))
    stock = tuple(b+n-k for b,n,k in zip(bank, paid, current))
    if not shortage(after, DEVELOPMENT, rates(state.board, hero), stock):
        return  # incumbent still has a fully funded draw
    return next((a for a in actions if a.action_type == T.MARITIME_TRADE
                 and a.value == move.value[:-1] + (missing[0],)), None)


class Candidate(Frozen):
    LABEL = 'Auction V3 final draw import'

    def decide(self, game, playable_actions):
        move = super().decide(game, playable_actions)
        s = game.state
        if game.vps_to_win == 10 and len(s.colors) == 4:
            other = redirect(s, self.color, move, playable_actions)
            if (other is not None and finish(s, self.color, playable_actions, 1) is None
                    and secure(self, game, playable_actions) is None):
                return other
        return move
