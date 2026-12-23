"""Carry the same filtered resource posterior into the search tree's root worlds."""
from random import Random

from catanatron.models.enums import RESOURCES
from catanatron.state_functions import player_key, player_num_resource_cards

from bots.v20 import search
from bots.v22 import leaf
from experiments.midgame_world import sampled_game
from .goal_inference import Candidate as Observer, public_worlds


class Candidate(Observer):
    LABEL = "Observed search"

    def observe_openhex(self,game,events):
        super().observe_openhex(game,events)
        self._observations = tuple(events)

    def compare(self, game, choices, started):
        budget, rounds, rollout = self.search_settings(game,choices)
        posterior = public_worlds(game.state,self.color,getattr(self,"_observations",()))
        if not posterior:
            return super().compare(game,choices,started)

        def sample(root, seed):
            # Generic sampler handles development cards, redaction and legal
            # root actions. Only replace resources in simulated hands.
            branch = sampled_game(root,seed)
            world = Random(seed ^ 0x42).choice(posterior)
            for color,cards in world.items():
                if color == self.color:
                    continue
                key = player_key(branch.state,color)
                assert sum(cards)==player_num_resource_cards(branch.state,color)
                for r,n in zip(RESOURCES,cards,strict=True):
                    branch.state.player_state[f"{key}_{r}_IN_HAND"] = n
            return branch

        return search(game,choices,self.worlds,rounds,started+budget,
                      sample=sample,evaluator=leaf,rollout=rollout)
