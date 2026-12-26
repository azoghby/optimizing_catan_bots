"""Archived late-panel challenger. Use only supported original confirmations."""
import json
from pathlib import Path

from catanatron import state_functions as sf
from catanatron.models.enums import ActionType as T

from .goal_auctionv22 import Candidate as Frozen
from .goal_rproof import finish
from .goal_v2threat import wins_now
from .goal_v2win import secure
from .goal_v3trade import margin
from .r_dealloop import features
from .v3_loop import KEYS, vector

MODEL = json.loads((Path(__file__).with_name('deal_data')/'v3_late.json').read_text())


def switch(x, risk):
    if MODEL['keys']!=list(KEYS):
        raise ValueError('Incompatible model')
    return sum(v*w for v,w in zip(vector(x,risk),MODEL['weights'],strict=True)) > MODEL['threshold']


class Candidate(Frozen):
    LABEL = 'V3 frozen confirmation learner'

    def decide(self, game, playable_actions):
        move = super().decide(game,playable_actions)
        if move.action_type!=T.CONFIRM_TRADE or game.vps_to_win!=10 or len(game.state.colors)!=4:
            return move
        state, hero, partner = game.state,self.color,move.value[-1]
        if (state.num_turns<20 or not state.acceptees[state.colors.index(partner)] or
                sf.get_visible_victory_points(state,partner)<7 or
                sf.player_can_play_dev(state,hero,'MONOPOLY')):
            return move
        cancel = next((a for a in playable_actions if a.action_type==T.CANCEL_TRADE),None)
        if cancel is None:
            return move
        x = features(game,hero,partner,move.value[:5],move.value[5:10],
                     sf.player_num_resource_cards(state,partner))
        if not switch(x,margin(game,move,getattr(self,'_hand_memory',None))):
            return move
        gap = 10-sf.get_actual_victory_points(state,hero)
        if wins_now(game,move) or (1<=gap<=4 and (
                finish(state,hero,playable_actions,gap)==move or secure(self,game,playable_actions)==move)):
            return move
        return cancel
