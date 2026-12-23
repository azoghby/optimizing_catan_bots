"""Screen isolated tactics without timed search on common dice streams."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from importlib import import_module
import json
from pathlib import Path
from random import Random
from time import perf_counter

from catanatron import Color, Game
from catanatron.game import TURNS_LIMIT
from catanatron.models.enums import ActionRecord, ActionType as T
from catanatron.state_functions import get_actual_victory_points

from bots.practice import Normal
from evaluations.eval_trade_styles import styled_decision


@lru_cache(None)
def policy(name):
    if name == "control":
        return Normal
    base=import_module("evaluations.goal_"+name).Candidate
    return type("Screen"+name, (base,), {"budget":0.})


def play(name, seed):
    g=Game([Normal(c) for c in Color],seed=seed)
    s=g.state
    seat=seed%4
    hero=s.colors[seat]
    s.players[seat]=policy(name)(hero)
    dice=Random(seed ^ 0xBA7)
    stats=Counter()
    max_ms=0
    history=[]
    rolls=0
    while s.num_turns<TURNS_LIMIT and g.winning_color() is None:
        player=s.current_player()
        own=player.color==hero
        start=perf_counter()
        if own:
            move=player.decide(g,g.playable_actions)
            max_ms=max(max_ms,1000*(perf_counter()-start))
            stats[move.action_type.name]+=1
        else:
            style=("normal","premium","reluctant","cautious")[(s.colors.index(player.color)+seed//4)%4]
            move=styled_decision(style,player,g,g.playable_actions)
        kind=move.action_type
        rolls += kind==T.ROLL
        rec=ActionRecord(move,(dice.randint(1,6),dice.randint(1,6))) if kind==T.ROLL else None
        if own and s.is_initial_build_phase and kind==T.BUILD_SETTLEMENT:
            history.append(move.value)
        if own and not s.is_initial_build_phase and kind in (T.BUILD_SETTLEMENT,T.BUILD_CITY,T.BUY_DEVELOPMENT_CARD):
            stats.setdefault("first_"+kind.name, rolls)
        g.execute(move,action_record=rec)
    if g.winning_color() is None:
        raise RuntimeError((seed,name,"unfinished"))
    return dict(win=g.winning_color()==hero,points=get_actual_victory_points(s,hero),
                turns=rolls,opening=history,max_ms=round(max_ms,2),stats=stats)


def board(task):
    seed,names=task
    return dict(seed=seed,rows={name:play(name,seed) for name in names})


def report(data):
    from evaluations.goal_arena import compare
    for n in data[0]["rows"]:
        obs=[r["rows"][n] for r in data]
        print(n,len(obs),"wins",sum(r["win"] for r in obs),"points",round(sum(r['points'] for r in obs)/len(obs),3),
              "settled by 24",sum(r["stats"].get("first_BUILD_SETTLEMENT",999)<=24 for r in obs),
              "max ms",max(r["max_ms"] for r in obs))
        if n!="control":
            compare({r["seed"]:int(r["rows"]["control"]["win"]) for r in data},
                    {r["seed"]:int(r["rows"][n]["win"]) for r in data})


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("out",type=Path)
    p.add_argument("names",nargs="*")
    p.add_argument("--start",type=int,default=320000)
    p.add_argument("--boards",type=int,default=512)
    p.add_argument("--workers",type=int,default=5)
    args=p.parse_args()
    saved=[json.loads(line) for line in args.out.read_text().splitlines()] if args.out.exists() else []
    if args.names:
        done={r["seed"] for r in saved}
        names=["control"]+args.names
        if any(list(r["rows"])!=names for r in saved):
            p.error("Choose a separate file per experiment")
        with ProcessPoolExecutor(args.workers) as pool,args.out.open("a") as stream:
            for r in pool.map(board,((i,names) for i in range(args.start,args.start+args.boards) if i not in done)):
                print(json.dumps(r),file=stream,flush=True)
                saved.append(r)
    if saved:
        report(saved)
