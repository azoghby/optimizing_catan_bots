"""Matched four-seat OpenHex trials. Use distinct seed ranges for screening and confirmation."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from importlib import import_module
import json
import subprocess
from pathlib import Path
from random import Random
from statistics import mean

from bots.practice import Expert, Normal
from evaluations.eval_trade_styles import styled_decision


class Mixed(Normal):
    def decide(self, game, actions):
        style = ("premium", "cautious", "reluctant", "normal")[game.state.colors.index(self.color)]
        return styled_decision(style, super(), game, actions)


def play(task):
    from evaluations.hexbridge.local import run
    name, seed, seat, field, matched = task
    hero = Expert if name == "expert" else getattr(import_module("evaluations.goal_" + name), "Candidate")
    if field == "transfer":
        from evaluations.v2field import field_for
        rival = field_for(seed, seat)
    elif field == "champion":
        from evaluations.goal_auctionv21 import Candidate as rival
    elif field == "resistant":
        from evaluations.ranked_field import field_for
        rival = field_for(seed, seat)
    elif field == "ladder":
        from evaluations.goal_opposition import Rival as rival
    else:
        rival = {"normal": Normal, "mixed": Mixed, "expert": Expert}[field]
    return dict(run(seed, "expert", seat, hero_policy=hero, rival_policy=rival, matched=matched,
                    action_limit=6000 if field in ("ladder", "transfer", "resistant", "champion") else 2500),
                candidate=name, field=field)


def summarize(rows):
    return { (r["seed"], r["seat"],r["field"]): int(r["hero"] == r["winner"]) for r in rows }


def compare(a,b):
    keys = sorted(a.keys() & b.keys())
    if not keys:
        raise ValueError("No common seeds, seats and fields")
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
    parser.add_argument("--field", choices=["normal","mixed","expert","vary","ladder","transfer","resistant","champion"], default="vary")
    parser.add_argument("--out", type=Path, default=Path(".local/ladder/screen"))
    parser.add_argument("--report", action="store_true")
    parser.add_argument("--matched", action="store_true")
    args = parser.parse_args()
    args.out.mkdir(parents=True,exist_ok=True)
    files = {n:args.out / (n+".jsonl") for n in args.names}
    saved = {n: [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else [] for n,path in files.items()}
    revision = subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip()
    for n,rows in saved.items():
        if any(row.get("matched",False)!=args.matched for row in rows):
            parser.error("Mismatched random streams. Use a fresh output directory.")
        if len(summarize(rows))!=len(rows):
            parser.error(f"Duplicate seat trial in {n}")
        if not args.report and any(row.get("revision")!=revision for row in rows):
            parser.error("Changed code revision. Use a fresh output directory.")
    done = {n:summarize(v) for n,v in saved.items()}
    requested = set()
    jobs = []
    for i in range(args.games):
        field = ("normal","mixed")[i//4%2] if args.field=="vary" else args.field
        key = (args.seed+i,i%4,field)
        requested.add(key)
        for n in args.names:
            if key not in done[n]:
                jobs.append((n,*key,args.matched))
    if not args.report:
        with ProcessPoolExecutor(args.workers) as pool:
            for row in pool.map(play,jobs):
                row["revision"] = revision
                n = row["candidate"]
                with files[n].open("a") as f:
                    print(json.dumps(row),file=f)
                saved[n].append(row)
    saved = {n:[r for r in rows if (r["seed"],r["seat"],r["field"]) in requested]
             for n,rows in saved.items()}
    for n,rows in saved.items():
        if not rows:
            continue
        print(n,len(rows),"wins",sum(summarize(rows).values()),"max_s",max(r["max_seconds"] for r in rows),
              "mean turns",round(mean(r["turns"] for r in rows),1))
        if n!=args.names[0] and saved[args.names[0]]:
            compare(summarize(saved[args.names[0]]),summarize(rows))


if __name__ == "__main__":
    main()
