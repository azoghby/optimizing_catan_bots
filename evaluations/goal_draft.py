"""Learn settlement pair values from archived simulations. Never train on practice saves."""
from collections import Counter
import csv
import gzip
import json
from pathlib import Path

import numpy as np
from catanatron import Color, Game
from catanatron.models.enums import RESOURCES, ActionType as T
from bots.practice import Expert, Normal
from evaluations.v18_corpus import ARCHIVE, split_for_seed
from evaluations.v20_value_fit import fit, predict

ROOT = Path(__file__).resolve().parents[1]
STUDY = ROOT / ".local/midgame-study"
MODEL = Path(__file__).with_name("goal_draft.json")


def features(game_map, first, second):
    income = Counter()
    opening = Counter()
    rolls = Counter()
    for n in (first,second):
        for t in game_map.adjacent_tiles[n]:
            if t.resource:
                pips = 6-abs(7-t.number)
                income[t.resource] += pips
                rolls[t.number] += pips
                if n == second:
                    opening[t.resource] += 1
    w,b,s,g,o = (income[r] for r in RESOURCES)
    ports = {p for p,sites in game_map.port_nodes.items() if first in sites or second in sites}
    # The same income can fund different paths, but a port only helps if
    # it matches a resource produced by this particular opening.
    return [w,b,s,g,o, len(income), len(rolls), max(rolls.values(),default=0),
            int(None in ports),sum(income[p] for p in ports if p),
            min(w,b),min(w,b,g,s),min(s,g,o),min(3*g,2*o)/2,
            *(opening[r] for r in RESOURCES), int(opening["BRICK"] and opening["WOOD"]>0)]


def examples():
    winners = {}
    with (STUDY/"decisions.csv").open() as stream:
        for row in csv.DictReader(stream):
            if row["source"] in ARCHIVE and row["observed_actor_win"] == "1":
                winners[row["board"]] = int(row["seed"]),row["seat"]
    for key,(seed,winner) in sorted(winners.items()):
        with gzip.open(STUDY/"cache"/(key+".json.gz")) as f:
            doc = json.load(f)
        picks = [(c,node) for (c,kind,node),_ in doc["records"][:16] if kind=="BUILD_SETTLEMENT"]
        if len(picks)!=8 or [c for c,_ in picks[:4]] != [c for c,_ in picks[4:][::-1]]:
            raise ValueError(key)
        game = Game([Normal(c) for c in Color],seed=seed)
        rows = [features(game.state.board.map,n,picks[7-i][1]) for i,(_,n) in enumerate(picks[:4])]
        yield split_for_seed(seed),rows,[c for c,_ in picks].index(winner)


def train():
    games = list(examples())
    def data(split):
        x,y = zip(*[(rows,winner) for fold,rows,winner in games if fold==split])
        return np.array(x),np.eye(4)[list(y)]
    x,y = data("train")
    scale = np.maximum(.35,x.std(axis=(0,1)))
    weights = fit(x/scale,y,np.ones(len(y)),ridge=60.)/scale
    pips = fit(x[:,:,:5].sum(axis=2,keepdims=True),y,np.ones(len(y)))
    for split in ("train","validation","test"):
        x,y=data(split)
        print(split,len(y))
        for scores in (x[:,:,:5].sum(axis=2)*pips[0],x@weights):
            print("loss",round(-float((np.log(predict(scores))*y).sum())/len(y),4),
                  "winner",round(float((scores.argmax(1)==y.argmax(1)).mean()),3))
    MODEL.write_text(json.dumps(weights.round(7).tolist())+"\n")


class Candidate(Expert):
    """Retain the standard draft's first pick and road strategy."""
    def decide(self,game,playable_actions):
        s=game.state
        if s.is_initial_build_phase and playable_actions[0].action_type==T.BUILD_SETTLEMENT:
            own=[n for n,(c,_) in s.board.buildings.items() if c==self.color]
            if len(own)==1:
                weights=json.loads(MODEL.read_text())
                base=super().decide(game,playable_actions)
                def score(a):
                    return np.dot(features(s.board.map,own[0],a.value),weights)+.16*(a==base)
                return max(playable_actions,key=score)
        return super().decide(game,playable_actions)


if __name__=="__main__":
    train()
