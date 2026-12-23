"""Counterfactual opening trials using only the board and earlier public placements."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from importlib import import_module
import json
from pathlib import Path

from openhex import GameConfig, GameState, PlayerColor
from openhex.json_codec import _board_from_json

from bots.practice import Normal
from .hexbridge.local import run


def setup(doc):
    seat = next(p["color"] for p in doc["players"] if p["name"]=="CatanOfflineExpert")
    order = doc["turnOrder"]
    prefix=[]
    for e in doc["events"]:
        if e["player"]==seat:
            break
        if e["type"]=="setupSettlementPlaced":
            prefix.append((e["player"],dict(type="placeInitialSettlement",vertex=e["vertex"])))
        elif e["type"]=="setupRoadPlaced":
            prefix.append((e["player"],dict(type="placeInitialRoad",edge=e["vertices"])))
        else:
            raise ValueError(e["type"])
    if len(prefix)!=2*order.index(seat):
        raise ValueError("Expected an opening player order")
    board=_board_from_json(doc["board"])
    if board.settlements or board.roads or board.cities:
        raise ValueError("Requires an empty initial board")
    return GameState.new_game(GameConfig(),board,list(map(PlayerColor,order))),order.index(seat),prefix


def future(task):
    path,seed,names=task
    doc=json.loads(path.read_text())
    outcomes={}
    for name in names:
        cls=Normal if name=="control" else import_module("evaluations.goal_"+name).Candidate
        policy=type("Opening", (cls,),{"budget":0.})
        state,seat,prefix=setup(doc)
        r=run(seed,"normal",seat,hero_policy=policy,matched=True,initial=state,prefix=prefix)
        outcomes[name]=r["hero"]==r["winner"]
    return dict(game=doc["gameId"],seed=seed,wins=outcomes)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("files",type=Path,nargs="+")
    p.add_argument("--names",nargs="+",default=["access","tempo","opening"])
    p.add_argument("--start",type=int,default=660000)
    p.add_argument("--futures",type=int,default=32)
    p.add_argument("--workers",type=int,default=2)
    a=p.parse_args()
    jobs=((path,a.start+i*len(a.files)+j,["control",*a.names])
          for i in range(a.futures) for j,path in enumerate(a.files))
    with ProcessPoolExecutor(a.workers) as pool:
        for row in pool.map(future,jobs):
            print(json.dumps(row),flush=True)
