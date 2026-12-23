"""Matched four-seat OpenHex trials. Use distinct seed ranges for screening and confirmation."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from importlib import import_module
import json
from pathlib import Path
from random import Random
from statistics import mean

from bots.practice import Expert, Normal
from evaluations.eval_trade_styles import styled_decision
from evaluations.hexbridge.local import run
from evaluations.hexbridge.agent import Seat


class Mixed(Normal):
    def decide(self, game, actions):
        style = ("premium", "cautious", "reluctant", "normal")[game.state.colors.index(self.color)]
        return styled_decision(style, super(), game, actions)


def play(task):
    name, seed, seat, field = task
    hero = Expert if name == "expert" else getattr(import_module("evaluations.goal_" + name), "Candidate")
    rival = {"normal": Normal, "mixed": Mixed, "expert": Expert}[field]
    return dict(run(seed, "expert", seat, hero_policy=hero, rival_policy=rival),
                candidate=name, field=field)


def summarize(rows):
    return { (r["seed"], r["seat"],r["field"]): int(r["hero"] == r["winner"]) for r in rows }


def compare(a,b):
    keys = sorted(a.keys() & b.keys())
    diff = [b[k]-a[k] for k in keys]
    rng = Random(441)
    boots = sorted(sum(rng.choices(diff,k=len(keys))) for _ in range(2000))
    print("paired", len(keys), "wins", sum(a[k] for k in keys),sum(b[k] for k in keys),
          "changes", dict(Counter(diff)), "delta pp/95% bootstrap",
          [round(100*n/len(keys),2) for n in (sum(diff),boots[49],boots[1949])])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("names", nargs="+")
    parser.add_argument("--seed", type=int, default=310000)
    parser.add_argument("--games", type=int, default=256)
    parser.add_argument("--workers", type=int, default=5)
    parser.add_argument("--field", choices=["normal","mixed","expert","vary"], default="vary")
    parser.add_argument("--out", type=Path, default=Path(".local/ladder/screen"))
    parser.add_argument("--report", action="store_true")
    args = parser.parse_args()
    args.out.mkdir(parents=True,exist_ok=True)
    files = {n:args.out / (n+".jsonl") for n in args.names}
    saved = {n: [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else [] for n,path in files.items()}
    done = {n:summarize(v) for n,v in saved.items()}
    jobs = []
    for i in range(args.games):
        field = ("normal","mixed")[i//4%2] if args.field=="vary" else args.field
        key = (args.seed+i,i%4,field)
        for n in args.names:
            if key not in done[n]:
                jobs.append((n,*key))
    if not args.report:
        with ProcessPoolExecutor(args.workers) as pool:
            for row in pool.map(play,jobs):
                n = row["candidate"]
                with files[n].open("a") as f:
                    print(json.dumps(row),file=f)
                saved[n].append(row)
    for n,rows in saved.items():
        if not rows:
            continue
        print(n,len(rows),"wins",sum(summarize(rows).values()),"max_s",max(r["max_seconds"] for r in rows),
              "mean turns",round(mean(r["turns"] for r in rows),1))
        if n!=args.names[0] and saved[args.names[0]]:
            compare(summarize(saved[args.names[0]]),summarize(rows))


if __name__ == "__main__":
    main()
