"""Experiment with reordering similarly priced ordinary offers using public history."""
from functools import lru_cache
import json
from pathlib import Path

from catanatron.state_functions import get_actual_victory_points

from .goal_opposition import history
from .goal_v2sites import Candidate as Sites
from .r_tradelearn import Book, SCHEMA, predict

CAP = .06


@lru_cache(maxsize=1)
def snapshot():
    model = json.loads(Path(__file__).with_name("r_tradelearn_weights.json").read_text())
    if model["schema"] != SCHEMA:
        raise ValueError("Trade snapshot schema does not match")
    return model


def rerank(menu, book, actor, model):
    """A 25% closure estimate earns the full capped price bonus."""
    def value(entry):
        score, terms = entry
        probability = predict(model, book.features(actor, terms[:5], terms[5:10]))
        return score + CAP * min(1., 4 * probability), entry
    return max(menu, key=value)[1]


class Candidate(Sites):
    LABEL = "Auction V2 public trade closure"

    def rank(self, state, hero, choices):
        top, original = max(choices)
        events = getattr(self, '_messages', None)
        if (not events or len(choices) < 2 or get_actual_victory_points(state, hero) >= 7
                or len(state.colors) != 4):
            return original
        cap = self.limit if self.limit is not None else 12
        remaining = max(0, cap - len(history(state, hero)))
        size = sum(original[:5]), sum(original[5:10])
        menu = [(score, terms) for score, terms in sorted(choices, reverse=True)[:remaining]
                if score >= top - CAP and (sum(terms[:5]), sum(terms[5:10])) == size]
        if len(menu) < 2:
            return original
        book = Book(c.name.lower() for c in state.colors)
        for event in events:
            book.observe(event)
        return rerank(menu, book, hero.name.lower(), snapshot())
