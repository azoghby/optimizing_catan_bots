"""Within-turn refusal filter with anonymous, supplier-specific exceptions."""
from collections import Counter

from catanatron import state_functions as sf

from .goal_auctionv22 import Candidate as Champion
from .goal_opposition import history
from .goal_v3adapt import COUNTS, probabilities, replies, rerank
from .goal_v3retry import dominated, failures

PREMIUM = (1, 2)


def premium(terms):
    return (sum(terms[:5]), sum(terms[5:])) == PREMIUM


def exception(terms, worlds, counts):
    """Keep a retry if a plausible supplier has often accepted premium prices."""
    if not premium(terms):
        return False
    prior = COUNTS[PREMIUM][0] / sum(COUNTS[PREMIUM])
    for color, samples in worlds.items():
        player = color.name.lower()
        if not samples or probabilities(player, PREMIUM, counts)[0] < 3 * prior:
            continue
        offered = sum(all(h >= n for h, n in zip(cards, terms[5:])) for cards in samples)
        if 4 * offered >= len(samples):
            return True
    return False


def replace(shortlist, refused, worlds, counts):
    """Only reprice alternatives after the original has failed the retry test."""
    retain = [(gain, price) for gain, price in shortlist
              if not premium(price) or not any(dominated(price, old) for old in refused)
              or exception(price, worlds, counts)]
    return rerank(retain, worlds, counts) if len(retain) > 1 else retain


class Candidate(Champion):
    LABEL = 'Auction V3 selective retries'

    def rank(self, state, hero, choices):
        original = super().rank(state, hero, choices)
        if not original or len(state.colors) != 4 or not premium(original):
            return original
        seen = history(state, hero)
        if not seen:
            return original
        events = getattr(self, '_messages', ())
        others = {c.name.lower() for c in state.colors if c != hero}
        refused = seen.intersection(failures(events, hero.name.lower(), others))
        if not any(dominated(original, old) for old in refused):
            return original
        memory = getattr(self, '_hand_memory', None)
        if not memory or not memory.worlds or memory.index != len(state.action_records):
            return original
        sizes = {c: sf.player_num_resource_cards(state, c) for c in state.colors}
        worlds = memory.posterior(sf.get_player_freqdeck(state, hero), sizes, True)[2]
        if any(not worlds.get(c) for c in state.colors if c != hero):
            return original
        counts = Counter(replies(events))
        if exception(original, worlds, counts):
            return original
        cap = self.limit if self.limit is not None else 12
        shortlist = sorted(choices, reverse=True)[:max(0, cap - len(seen))]
        return super().rank(state, hero, replace(shortlist, refused, worlds, counts))
