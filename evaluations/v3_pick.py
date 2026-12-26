"""Anonymous opening choice learning. Only public map and own first site as inputs."""
from functools import cached_property
import json
from pathlib import Path
import numpy as np
from catanatron.models.enums import RESOURCES, ActionType as T
from bots.opening_plan import OpeningDraft

MODEL=Path(__file__).parent/'deal_data/v3_pick.json'
KEYS=['pips','ore','wheat','sheep','brick','variety','numbers','startup',
      'port','conversion','city','road','draw','diverse','blocked','ready_city','ready_dev']


class PredictDraft(OpeningDraft):
    @cached_property
    def terrain(self):
        n=len(self.economy.first)
        pips=np.zeros((n,5))
        numbers=np.zeros((n,13))
        for node in self.board.map.land_nodes:
            for tile in self.board.map.adjacent_tiles[node]:
                if tile.resource:
                    pips[node,RESOURCES.index(tile.resource)]+=6-abs(7-tile.number)
                    numbers[node,tile.number]=1
        return pips,numbers

    def design(self,first=None):
        pips,nums=self.terrain
        hand=self.economy.starting
        rates=self.economy.port_rates
        blocked=np.zeros(len(hand))
        if first is not None:
            pips=pips+pips[first]
            rates=np.minimum(rates,rates[first])
            nums=np.maximum(nums,nums[first])
            for t in self.board.map.adjacent_tiles[first]:
                if t.resource:
                    for n in t.nodes.values():
                        blocked[n]+=6-abs(7-t.number)
        wood,brick,sheep,wheat,ore=pips.T
        def need(cost):
            return np.minimum(hand,cost).sum(axis=1)
        return np.stack([pips.sum(axis=1),ore,wheat,sheep,brick,(pips>0).sum(axis=1),
                         nums.sum(axis=1),hand.sum(axis=1),4-rates.min(axis=1),
                         (pips*(1/rates-.25)).sum(axis=1),np.minimum(ore*2/3,wheat),
                         np.minimum(wood,brick),np.minimum.reduce([sheep,wheat,ore]),
                         (pips>0).all(axis=1),blocked,need([0,0,0,2,3]),need([0,0,1,1,1])],axis=1)


def logprobs(x):
    z=x-x.max()
    return z-np.log(np.exp(z).sum())


def fit(examples):
    if not examples:
        raise ValueError('No examples')
    w=np.zeros(len(KEYS))
    for _ in range(25):
        grad=16*w
        hess=16*np.eye(len(w))
        for x,y,_ in examples:
            prob=np.exp(logprobs(x@w))
            mean=prob@x
            grad+=mean-x[y]
            centered=x-mean
            hess+=(centered.T*prob)@centered
        step=np.linalg.solve(hess,grad)
        w-=step
        if max(abs(step))<1e-8:
            return w
    raise ValueError('No convergence')


def rows(docs):
    from .r_elite import project_setup
    result=[[],[]]
    for doc in docs:
        homes={}
        for game,a in project_setup(doc):
            if a.action_type!=T.BUILD_SETTLEMENT:
                continue
            draft=PredictDraft(game.state.board,a.color,game.state.players)
            first=homes.get(a.color)
            nodes=sorted(m.value for m in game.playable_actions)
            if set(nodes)!=draft.available:
                raise ValueError('different legal menu')
            x=draft.design(first)[nodes]
            base=np.stack([draft.ranking(a.color,homes,style)[nodes] for style in range(3)],axis=1)
            result[int(first is not None)].append((x,nodes.index(a.value),base))
            homes[a.color]=a.value
    if any(len(block)!=4*len(docs) for block in result):
        raise ValueError('Incomplete setup')
    return result


def performance(examples,w):
    scores=[]
    for x,y,base in examples:
        pred=logprobs(x@w)
        mixed=np.stack([np.exp(logprobs(col/.045)) for col in base.T],axis=1)@np.array([.55,.25,.20])
        scores.append([-np.log(mixed[y]),-pred[y],mixed.argmax()==y,pred.argmax()==y])
    a=np.asarray(scores).reshape(-1,4,4).mean(axis=1)
    diffs=a[:,0]-a[:,1]
    replicates=np.random.default_rng(822).choice(diffs,(5000,len(a))).mean(axis=1)
    return dict(games=len(a),means=a.mean(axis=0).tolist(),gain_ci=np.quantile(replicates,[.025,.975]).tolist())


if __name__=='__main__':
    from .goal_v3reply_audit import groups
    from .v3_loop import digest,freeze
    docs=groups()
    training=rows(docs['fit'])
    weights=[fit(g) for g in training]
    snapshot=dict(keys=KEYS,ridge=16,weights=[w.round(10).tolist() for w in weights],
                  games=len(docs['fit']),digest=digest([[(x.tolist(),y) for x,y,_ in g] for g in training]))
    freeze(MODEL,snapshot)
    for name in ('later','diagnostic'):
        print(name,[performance(g,np.asarray(w)) for g,w in zip(rows(docs[name]),snapshot['weights'])])
