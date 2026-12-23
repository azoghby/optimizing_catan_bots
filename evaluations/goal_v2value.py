"""Auction with paired two-round simulations and an observer-relative winner estimate."""

from hashlib import blake2b
from time import monotonic

from bots.v20 import simulate
from bots.v22_value import probabilities
from .goal_auction import Candidate as Auction
from .goal_fastsearch import quick_rollout, sample_root


def value(game, hero):
    # Match the engine's +10 and -10 terminal scores. The V22 estimate
    # outperformed the new mixed-source fit on the held-out simulator games.
    return 20 * probabilities(game, hero)[hero] - 10


class Candidate(Auction):
    LABEL = "Auction learned search"
    worlds = 4
    rounds = 2
    evaluator = staticmethod(value)

    def compare(self, game, choices, started):
        deadline = started + self.budget
        memory = getattr(self, "_observed", None)
        n = len(game.state.action_records)
        worlds = memory.worlds if memory and memory.matches(game) and memory.index == n else ()
        samples = [[] for _ in choices]
        for i in range(self.worlds):
            if monotonic() >= deadline:
                break
            # Keep Auction's root particles and dice streams for matched trials.
            key = f"v20/{n}/{self.color.name}/{i}"
            seed = int.from_bytes(blake2b(key.encode(), digest_size=8).digest(), "big")
            root = sample_root(game, seed, worlds)
            scores = []
            for move, _ in choices:
                score = simulate(root, move, seed, self.rounds, deadline, {},
                                 evaluator=self.evaluator, rollout=quick_rollout)
                if score is None:
                    return samples
                scores.append(score)
            for dest, score in zip(samples, scores):
                dest.append(score - scores[0])
        return samples
