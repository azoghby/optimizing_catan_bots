"""Public predecision features only. Arm 0 buys now, arm 1 saves."""
from hashlib import sha256
import json
from time import monotonic

import numpy as np
from .v3_plan_forks import KEYS, fork, DRAW, END
from .goal_auctionv22 import Candidate as Frozen

COLUMNS=('bias','would_buy','phase','relative','cards','income','army_gap','hidden_points',
         'deck','city_gain','expansion_gain','quality_gain','discard_risk')


def design(features):
    x=dict(zip(KEYS,features,strict=True))
    z=[1.,2*x['incumbent_draw']-1,(x['points']-4)/2,
       (x['points']-x['rival_visible'])/3,(x['cards']-4.5)/1.5,
       (x['income_pips']-24)/12,(x['army_gap']-2)/2,
       (x['unseen_vp_share']-.2)*5,(x['deck_size']-16)/9,
       2*(x['save_city']-x['draw_city']),2*(x['save_site']-x['draw_site']),
       (x['save_best']-x['draw_best'])/3,
       5*(x['save_discard']-x['draw_discard'])]
    if not np.isfinite(z).all() or x['incumbent_draw'] not in (0,1):
        raise ValueError('Invalid public features')
    return np.clip(z,-2,2)


def choose(x,model):
    if model['keys']!=list(KEYS) or model['columns']!=list(COLUMNS):
        raise ValueError('Feature mismatch')
    gain=float(design(x)@model['weights'])
    return int(gain>model['threshold'] if x[0] else gain>=-model['threshold'])


def load(path,checksum):
    data=path.read_bytes()
    if sha256(data).hexdigest()!=checksum:
        raise ValueError('Model checksum mismatch')
    model=json.loads(data)
    if (model['keys']!=list(KEYS) or model['columns']!=list(COLUMNS)
            or len(model['weights'])!=len(COLUMNS) or model['threshold']!=.025
            or not np.isfinite(model['weights']).all()):
        raise ValueError('Invalid decision model')
    return model


class Strategy(Frozen):
    """Subclasses supply the immutable model. Never replace a partial comparison."""
    model=None
    planning_seconds=.15
    first_only=True
    plan_expired=None

    def decide(self,game,playable_actions):
        started=monotonic()
        move=super().decide(game,playable_actions)
        if self.model is None or move.action_type not in (DRAW,END):
            return move
        deadline=min(started+1.1,monotonic()+self.planning_seconds)
        pair=fork(game,self.color,playable_actions,move,getattr(self,'_messages',()),
                  deadline=deadline,first_only=self.first_only)
        answer=move
        if pair is not None and monotonic()<deadline:
            alternative,features=pair
            if choose(features,self.model)!=int(move.action_type==END):
                answer=alternative
        if monotonic()>=deadline:
            if self.plan_expired is not None:
                self.plan_expired()
            return move
        return answer
