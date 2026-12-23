"""Print reproducible trial counts, paired search diagnostics and public game records."""
from collections import Counter
import json
from pathlib import Path
from statistics import median

from .goal_arena import summarize, compare

ROOT = Path(__file__).resolve().parents[1] / ".local/ladder"


def rows(path):
    with path.open() as f:
        for line in f:
            yield json.loads(line)


def accepted_rows(path):
    # R15 restarted from the start of the four-seat block that hit the old
    # local action limit. Never double-count a partially completed block.
    restarted = path.parent.name == "r15" and (ROOT/"r15tail"/path.name).exists()
    for row in rows(path):
        if not restarted or row["seed"] < 1810108:
            yield row


def paired(rounds, names):
    groups = {}
    for name in names:
        group = [r for d in rounds for r in accepted_rows(ROOT/d/(name+".jsonl"))]
        trials = summarize(group)
        if len(trials) != len(group) or not all(r["matched"] for r in group):
            raise ValueError("Duplicate trials or unmatched random streams")
        if groups and trials.keys() != groups[names[0]].keys():
            raise ValueError("Missing pairs")
        groups[name] = trials
        stats = Counter()
        for r in group:
            stats.update(r["search"])
        print(name, len(group), sum(trials.values()), dict(stats),
              "max ms", max(r["hero_max_ms"] for r in group),
              "median game p95 ms", median(r["hero_p95_ms"] for r in group))
        if name != names[0]:
            compare(groups[names[0]], trials)


def ladder():
    games = [json.loads(p.read_text()) for p in (ROOT/"ranked").glob("*.json")]
    for g in sorted(games, key=lambda g:g["before"]["games_4p"]):
        r = g["result"]
        if r["status"] != "completed" or "report" not in g:
            print("Incomplete", r["id"])
            continue
        players = g["report"]["players"]
        own = next(p for p in players if p["color"] == r["seat"])
        rivals = ", ".join(p["name"] + ("*" if p["won"] else "")
                           for p in players if p is not own)
        a = g["after"]
        print(f'| [{g["before"]["games_4p"]+1}](https://openhex.io/games/{r["id"]}) '
              f'| {r["policy"].split(".")[-2].removeprefix("goal_")} {r["revision"][:7]} '
              f'| {own["color"]} | {own["points"]} | {own["deals"]} | {own["max_ms"]} '
              f'| {a["elo_4p"]:.0f} ± {a["elo_se_4p"]:.0f} | {rivals} |')


if __name__ == "__main__":
    total = 0
    for trial in ("native", "tempo", "replay"):
        n = sum(len(r["wins" if trial=="replay" else "rows"]) for r in rows(ROOT/(trial+".jsonl")))
        print(trial,n)
        total += n
    for d in sorted(ROOT.iterdir()):
        if d.name in ("screen", "confirm", "r3tail", "r15tail", "cal") or (d.name.startswith("r") and d.name[1:].isdigit()):
            n = sum(1 for p in d.glob("*.jsonl") for _ in accepted_rows(p))
            print(d.name,n)
            total += n
    print("Recorded local games including in-progress batches",total)
    paired(("r4","r7"),("expert","fastsearch"))
    ladder()
