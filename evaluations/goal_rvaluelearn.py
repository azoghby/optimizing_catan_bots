"""Experimental search cross-check for Rproof. No live or offline registration."""

from hashlib import blake2b
from math import exp
from time import monotonic

from bots.v20 import evaluate, select, simulate
from bots.v22_value import design, weights
from .goal_fastsearch import quick_rollout, sample_root
from .goal_rproof import Candidate as Rproof

# Refit on train + validation groups by evaluations.r_valuelearn. No rival
# resource or development identities are consumed in the learned estimate.
SCALE = .8596187322308594


def estimate(game, hero):
    rows = design(game.state, hero)
    if not 4 <= max(x[0] for x in rows) <= 8:
        return None
    scores = [SCALE * sum(v*w for v,w in zip(row, weights(), strict=True)) for row in rows]
    peak = max(scores)
    mass = [exp(v-peak) for v in scores]
    return mass[game.state.colors.index(hero)] / sum(mass)


def crosscheck(points, odds, worlds):
    """Permit only corroborated changes in complete, nonterminal batches."""
    if any(len(row) != worlds or None in row for row in odds):
        return points
    relative = [[v-p for v,p in zip(row, odds[0], strict=True)] for row in odds]
    winner = select(points)
    if winner:
        # Restore the ordinary policy only when the calibrated comparison
        # strongly opposes the point-based search override.
        if select([relative[0], [-x for x in relative[winner]]], margin=.02):
            return [[0.] * worlds for _ in points]
        return points
    # A strong learned preference can reinforce a positive but uncertain
    # point advantage. The blend must independently pass the existing test.
    candidate = select(relative, margin=.02)
    if not candidate or sum(points[candidate]) <= 0:
        return points
    blended = [[.75 * a + .25 * 20 * b for a,b in zip(old, new, strict=True)]
               for old,new in zip(points, relative, strict=True)]
    return blended if select(blended) == candidate else points


class Candidate(Rproof):
    LABEL = "Rproof calibrated cross-check"

    def compare(self, game, choices, started):
        deadline = started + self.budget
        memory = getattr(self, "_observed", None)
        n = len(game.state.action_records)
        worlds = memory.worlds if memory and memory.matches(game) and memory.index == n else ()
        samples = [[] for _ in choices]
        odds = [[] for _ in choices]
        for i in range(self.worlds):
            if monotonic() >= deadline:
                return samples
            key = f"v20/{n}/{self.color.name}/{i}"
            seed = int.from_bytes(blake2b(key.encode(), digest_size=8).digest(), "big")
            root = sample_root(game, seed, worlds)
            scores = []
            for j, (move, _) in enumerate(choices):
                def leaf(position, hero):
                    odds[j].append(estimate(position, hero))
                    return evaluate(position, hero)

                delta = simulate(root, move, seed, self.rounds, deadline, {},
                                 evaluator=leaf, rollout=quick_rollout)
                if delta is None:
                    return samples
                scores.append(delta)
            for row, result in zip(samples, scores):
                row.append(result - scores[0])
        # A terminal branch bypasses leaf(), leaving that column incomplete.
        # Always defer to the ordinary simulator on a terminal, unseen phase
        # or partial batch. Never create a different trade price here.
        return crosscheck(samples, odds, self.worlds)
