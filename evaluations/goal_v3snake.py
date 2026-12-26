"""Forecast rival picks in the opening snake. Only the first settlement may change."""
from functools import cached_property
import json
from time import monotonic

import numpy as np
from catanatron.models.enums import ActionType as T

from bots.intelligence import production_rates
from bots.land_strategy import LandPlan
from bots.trade_policy import PublicSeat, TradeTable
from .goal_auctionv22 import Candidate as Champion
from .v3_pick import PredictDraft, KEYS, MODEL, RESOURCES


def weights():
    model=json.loads(MODEL.read_text())
    w=np.asarray(model['weights'])
    if model['keys']!=KEYS or w.shape!=(2,len(KEYS)) or not np.isfinite(w).all():
        raise ValueError('Unexpected rival choice model')
    return w


WEIGHTS=weights()


def physical_columns(tiles):
    # Use the first encounter in fixed tile and compass order, independent of node names.
    directions=('NORTH','NORTHEAST','SOUTHEAST','SOUTH','SOUTHWEST','NORTHWEST')
    columns={}
    for tile in sorted(tiles,key=lambda t:t.id):
        for ref,n in sorted(tile.nodes.items(),key=lambda item:directions.index(item[0].name)):
            columns.setdefault(n,len(columns))
    return [columns[n] for n in range(len(columns))]


class LearnedDraft(PredictDraft):
    """Common preference draws shared across all alternative first sites."""
    samples=14

    @cached_property
    def scenarios(self):
        return [(i,)*4 for i in range(self.samples)]

    @cached_property
    def noise(self):
        rng=np.random.default_rng(37723)
        shape=(self.samples,8,len(self.economy.first))
        u=(rng.random(shape).argsort(axis=0)+.5)/self.samples
        return -np.log(-np.log(u[:,:,physical_columns(self.board.map.land_tiles.values())]))

    @cached_property
    def scores(self):
        return {}

    def ranking(self,color,placed,style):
        first=placed.get(color)
        if first not in self.scores:
            self.scores[first]=self.design(first)@WEIGHTS[int(first is not None)]
        seat=self.snake.index(color)
        index=seat if first is None else 7-seat
        return self.scores[first]+self.noise[style,index]


def pick(state,hero,actions,deadline):
    seats=tuple(PublicSeat(c,0,0) for c in state.colors)
    table=TradeTable(seats,hero,initial=True)
    rates=dict(zip(RESOURCES,production_rates(state.board,state.colors)[hero]))
    land=LandPlan(hero,(0,)*5,state.board,table,rates)
    land.draft=LearnedDraft(state.board,hero,seats)
    scored=[]
    for action in actions:
        score=land.score(action)
        if monotonic()>=deadline:
            return None
        scored.append((score,action))
    return max(scored,key=lambda x:x[0])[1]


class Candidate(Champion):
    LABEL='Auction V3 learned draft'

    def decide(self,game,playable_actions):
        s=game.state
        if (s.is_initial_build_phase and game.vps_to_win==10 and len(s.colors)==4
                and len(s.board.buildings)<3 and self.color not in {c for c,_ in s.board.buildings.values()}
                and playable_actions[0].action_type==T.BUILD_SETTLEMENT):
            self.last_search=None
            result=pick(s,self.color,playable_actions,monotonic()+.45)
            if result is not None:
                return result
        return super().decide(game,playable_actions)
