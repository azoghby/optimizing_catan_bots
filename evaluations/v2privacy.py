"""Offline checks for Sites under alternative completions of the same seat view."""
import argparse
from collections import Counter
from copy import copy
from random import Random
from time import perf_counter
from unittest.mock import patch

from catanatron import state_functions as sf
from catanatron.models.enums import DEVELOPMENT_CARDS, RESOURCES

from .goal_v2sites import Candidate as Sites
from .hexbridge.agent import Seat
from .hexbridge.position import color


def rival_cards(state, observer):
    return {c: (tuple(sf.get_player_freqdeck(state, c)),
                tuple(sf.get_dev_cards_in_hand(state, c, card) for card in DEVELOPMENT_CARDS))
            for c in state.colors if c != observer}


def perturb(game, observer, seed):
    """Redistribute only the bridge's synthetic placeholders, never server state."""
    s = game.state
    rng = Random(seed)
    before = rival_cards(s, observer)
    resources = [r for hand, _ in before.values()
                 for r, count in zip(RESOURCES, hand) for _ in range(count)]
    old_deck = list(s.development_listdeck)
    unseen = old_deck + [d for _, dev in before.values()
                         for d, count in zip(DEVELOPMENT_CARDS, dev) for _ in range(count)]
    rng.shuffle(resources)
    for c, (hand, _) in before.items():
        assigned = Counter(resources.pop() for _ in range(sum(hand)))
        for r in RESOURCES:
            s.player_state[sf.player_key(s, c) + "_" + r + "_IN_HAND"] = assigned[r]
    # Avoid generating a false terminal position in the alternate projection.
    for _ in range(256):
        rng.shuffle(unseen)
        pool = unseen.copy()
        assigned = {c: Counter(pool.pop() for _ in range(sum(dev))) for c, (_, dev) in before.items()}
        if all(sf.get_visible_victory_points(s, c) + cards["VICTORY_POINT"] < game.vps_to_win
               for c, cards in assigned.items()):
            for c, cards in assigned.items():
                key = sf.player_key(s, c) + "_"
                s.player_state[key + "ACTUAL_VICTORY_POINTS"] = (
                    sf.get_visible_victory_points(s, c) + cards["VICTORY_POINT"])
                for d in DEVELOPMENT_CARDS:
                    s.player_state[key + d + "_IN_HAND"] = cards[d]
                    s.player_state[key + d + "_OWNED_AT_START"] = bool(cards[d])
            s.development_listdeck = pool
            break
    else:
        # An inactive seat may have ten through an off-turn road cut.
        rng.shuffle(s.development_listdeck)
    after = rival_cards(s, observer)
    return dict(resources=any(before[c][0] != after[c][0] for c in before),
                development=any(before[c][1] != after[c][1] for c in before),
                deck=s.development_listdeck != old_deck,
                hidden_points=any(before[c][1][DEVELOPMENT_CARDS.index("VICTORY_POINT")]
                                  != after[c][1][DEVELOPMENT_CARDS.index("VICTORY_POINT")] for c in before),
                late=sf.get_actual_victory_points(s, observer) >= 7,
                threat=any(sf.get_visible_victory_points(s, c) >= 7 for c in before))


def check_view(view, hero, events):
    for kind in ("devCardDeck", "balancedDice"):
        if kind in view and set(view[kind]) != {"remaining"}:
            raise ValueError(f"Unfiltered {kind}")
    for p in view["players"]:
        if p["color"] != hero and any(p.get(k) for k in ("hand", "devCards", "devCardsBoughtThisTurn")):
            raise ValueError("Unfiltered opponent cards")
    for e in events:
        if e["type"] == "devCardBought" and e.get("player") != hero and "card" in e:
            raise ValueError("Unfiltered development draw")
        if e["type"] == "resourceStolen" and hero not in (e["player"], e["target"]) and "resource" in e:
            raise ValueError("Unfiltered theft")


def audit(seed, seat, field):
    from bots.practice import Normal
    from .goal_arena import Mixed
    from .hexbridge import local
    from .v2field import field_for

    counts, timings = Counter(), []

    class ProbeSeat(Seat):
        def decide(self, d, hero, events, **kwargs):
            if self.policy != Sites:
                return super().decide(d, hero, events, **kwargs)
            check_view(d, hero, events)
            if not hasattr(self, "alternate"):
                self.alternate = copy(self)
                self.alternate.search_stats = Counter()
            counts["actions"] += 1
            project = self.geometry.project
            flags = {}

            def varied(*args):
                trial = project(*args)
                flags.update(perturb(trial, color(hero), seed * 100000 + len(events)))
                return trial

            start = perf_counter()
            move = super().decide(d, hero, events, **kwargs)
            timings.append(1000 * (perf_counter() - start))
            with patch.object(self.geometry, "project", varied):
                changed = Seat.decide(self.alternate, d, hero, events, **kwargs)
            if move != changed or self.target != self.alternate.target:
                raise AssertionError((seed, hero, len(events), move, changed, self.target, self.alternate.target))
            counts.update(flags)
            if flags.get("resources") or flags.get("development"):
                counts["changed_hands"] += 1
                for key in ("late", "threat"):
                    counts["changed_" + key] += flags[key]
                if d["trades"]:
                    counts["changed_closing" if hero == d["currentPlayer"] else "changed_reply"] += 1
                if move["type"] in ("moveRobber", "playKnight"):
                    counts["changed_robber"] += 1
            if move["type"] == "proposeTrade":
                counts["counter" if move.get("counterTo") is not None else "original"] += 1
                guard = copy(self)
                guard.search_stats = Counter()
                fallback = Seat.decide(guard, d, hero, events, allow_offers=False)
                if fallback["type"] == "proposeTrade":
                    raise AssertionError(("disabled bid", seed, hero, len(events), fallback))
            return move

    opponent = {"normal": Normal, "mixed": Mixed, "transfer": field_for(seed, seat)}[field]
    with patch.object(local, "Seat", ProbeSeat):
        row = local.run(seed, "expert", seat, hero_policy=Sites, rival_policy=opponent,
                        matched=True, action_limit=6000)
    counts["searches"] = row["search"].get("forks", 0)
    counts["worlds"] = row["search"].get("pairs", 0)
    return counts, timings


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--seed", type=int, default=98340000)
    p.add_argument("--games", type=int, default=12)
    args = p.parse_args()
    totals, times = Counter(), []
    for i in range(args.games):
        field = ("normal", "mixed", "transfer")[(i // 4) % 3]
        counts, timings = audit(args.seed + i, i % 4, field)
        totals.update(counts)
        times.extend(timings)
        print(args.seed + i, i % 4, field, counts["actions"], flush=True)
    print(totals)
    if times:
        print("ms p50/p95/p99/max", [round(sorted(times)[int((len(times)-1)*q)], 3)
                                     for q in (.5, .95, .99, 1.)])


if __name__ == "__main__":
    main()
