"""Fit an opt-in policy selector from independent, paired human-game reviews."""

import argparse
import json
from collections import defaultdict
from math import comb
from pathlib import Path

from catanatron.state_functions import get_actual_victory_points

from bots.v21 import V21
from browser.engine import Normal


def context(game, base, candidate):
    gap = game.vps_to_win - get_actual_victory_points(game.state, base.color)
    phase = "last" if gap == 1 else "race" if gap <= 4 else "early"
    return f"{phase}/{base.action_type.name}/{candidate.action_type.name}"


def fit(rows):
    """One vote per saved game and context. Skip repeated exports and selected replies."""
    by_game = defaultdict(dict)
    for row in rows:
        if not row.get("context") or row["followed_offer"]:
            continue
        key = row["context"], row["game"]
        move = row["move"]
        if row["worlds"] < 16:
            continue
        old = by_game[key].get(move)
        if not old or old[0] < row["worlds"]:
            direction = -1 if row.get("reason") == "live" else 1
            by_game[key][move] = (
                row["worlds"],
                direction * (row["gained"] - row["lost"]) / row["worlds"],
            )
    groups = defaultdict(list)
    for (key, _), observations in by_game.items():
        groups[key].append(sum(d for _, d in observations.values()) / len(observations))
    rules = {}
    for key, effects in groups.items():
        wins = sum(e > 0 for e in effects)
        n = sum(e != 0 for e in effects)
        p = sum(comb(n, k) for k in range(wins, n + 1)) / 2**n
        mean = sum(effects) / len(effects)
        rules[key] = {
            "games": len(effects),
            "mean": mean,
            "wins": wins,
            "losses": n - wins,
            "enabled": n >= 8 and mean > 0 and p * len(groups) < 0.05,
        }
    return rules


def learned_policy(rules):
    active = {k for k, v in rules.items() if v["enabled"]}

    class Learned(Normal):
        def decide(self, game, playable_actions):
            base = super().decide(game, playable_actions)
            if not active:
                return base
            candidate = V21(self.color).decide(game, playable_actions)
            return candidate if context(game, base, candidate) in active else base

    return Learned


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("reports", nargs="+", type=Path)
    args = cli.parse_args()
    print(
        json.dumps(
            fit(
                json.loads(line)
                for path in args.reports
                for line in path.read_text().splitlines()
                if line.strip()
            ),
            indent=2,
        )
    )
