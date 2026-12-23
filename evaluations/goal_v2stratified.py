"""Balance two pivotal rolls and test deterministic finishes in simulated play."""

from hashlib import blake2b
from random import Random
from time import monotonic

from catanatron.models.enums import ActionType as T
from catanatron.state_functions import get_actual_victory_points

from bots.v20 import simulate
from bots.v22_tactics import takes_army
from .goal_fastsearch import quick_rollout, sample_root
from .goal_v2value import Candidate as Learned

# Six ordered pairs per stratum. Seven gets a separate group, while the
# other 30 outcomes are in increasing order of payout number.
PAIRS = sorted(((i, j) for i in range(1, 7) for j in range(1, 7)),
               key=lambda p: (sum(p) == 7, sum(p)))
GROUP = {pair: k // 6 for k, pair in enumerate(PAIRS)}


def strata(seed):
    # Match bots.v20.simulate. Only inspect the dice for this hypothetical
    # rollout, never the game's random source or turn log.
    dice = Random(seed ^ 0xC20)
    rolls = [(dice.randint(1, 6), dice.randint(1, 6)) for _ in range(4)]
    return GROUP[rolls[0]], GROUP[rolls[3]]


def balanced_streams(roots):
    """Independently permute strata for the next player and our return."""
    if len(roots) != 6:
        raise ValueError("Expected six paired worlds")
    rng = Random(roots[0] ^ 0x30E8)
    first = rng.sample(range(6), 6)
    fourth = rng.sample(range(6), 6)
    for root, a, b in zip(roots, first, fourth):
        # Rejection sampling lets us use the unchanged simulator and its
        # ordinary dice for all later turns. Reuse the same seed for each
        # alternative. Abandon the batch on a pathological draw.
        for _ in range(1024):
            seed = rng.getrandbits(64)
            if strata(seed) == (a, b):
                yield root, seed
                break
        else:
            return


def tactical(game, tree, path, rng):
    """Take an immediate Army win or pair it with a legal one-point build.

    The rollout already checks every buildable edge for the Road award.
    Avoid launching an expensive recursive trail search in every branch.
    """
    actions, s = game.playable_actions, game.state
    knight = next((a for a in actions if a.action_type == T.PLAY_KNIGHT_CARD), None)
    if knight and takes_army(s, knight.color):
        gap = game.vps_to_win - get_actual_victory_points(s, knight.color)
        if gap <= 2 or (gap == 3 and any(
            a.action_type in (T.BUILD_CITY, T.BUILD_SETTLEMENT) for a in actions
        )):
            return knight
    return quick_rollout(game, tree, path, rng)


class Candidate(Learned):
    LABEL = "Balanced tactical rollouts"
    worlds = 6
    rollout_policy = staticmethod(tactical)

    def streams(self, n):
        roots = []
        for i in range(self.worlds):
            key = f"v20/{n}/{self.color.name}/{i}"
            roots.append(int.from_bytes(blake2b(key.encode(), digest_size=8).digest(), "big"))
        return balanced_streams(roots)

    def compare(self, game, choices, started):
        deadline = started + self.budget
        memory = getattr(self, "_observed", None)
        n = len(game.state.action_records)
        worlds = memory.worlds if memory and memory.matches(game) and memory.index == n else ()
        samples = [[] for _ in choices]
        for root_seed, seed in self.streams(n):
            if monotonic() >= deadline:
                break
            root = sample_root(game, root_seed, worlds)
            scores = []
            for move, _ in choices:
                score = simulate(root, move, seed, self.rounds, deadline, {},
                                 evaluator=self.evaluator, rollout=self.rollout_policy)
                if score is None:
                    return [[] for _ in choices]
                scores.append(score)
            for dest, score in zip(samples, scores):
                dest.append(score - scores[0])
        # An incomplete batch would weight some dice groups more than others.
        if len(samples[0]) < self.worlds:
            return [[] for _ in choices]
        return samples
