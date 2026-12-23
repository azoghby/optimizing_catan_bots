"""Offline replay audit. Identify recorded spends that depend on a completed exchange.

Remove one exchange per side, keeping all subsequent card flows fixed. Follow each
seat through the end of its next active turn (including a turn already in progress).
Only the first resulting shortfall counts. This cannot measure alternative deals,
different dice, the value of retained cards or a different winning probability.
"""
from collections import Counter, defaultdict
from pathlib import Path
import json

from .hexbridge.replay import BUILD_COSTS


def audit(replay, name="CatanOfflineExpert"):
    hero = next(p["color"] for p in replay["players"] if p["name"] == name)
    hands = defaultdict(Counter)
    pending = defaultdict(list)
    records = []
    turn = 0

    def change(player, gain=(), pay=()):
        hand = hands[player]
        hand.subtract(pay)
        if any(n < 0 for n in hand.values()):
            raise ValueError((replay["gameId"], turn, player, hand, event))
        for record, side, delta in pending[player]:
            if side not in record and any(hand[r] < n for r, n in delta.items()):
                record[side] = (kind, turn)
        hand.update(gain)

    for event in replay["events"]:
        kind, actor = event["type"], event.get("player")
        if kind == "diceRolled":
            turn += 1
        elif kind == "turnEnded":
            for record, side, _ in pending.pop(actor, []):
                record.setdefault(side, ("unused", turn))
        elif kind in BUILD_COSTS:
            change(actor, pay=BUILD_COSTS[kind])
        elif kind in ("setupResourcesGranted", "yearOfPlentyPlayed"):
            change(actor, event["resources"])
        elif kind == "resourcesProduced":
            for c, cards in event["production"].items():
                change(c, cards)
        elif kind == "resourcesDiscarded":
            change(actor, pay=event["resources"])
        elif kind == "resourceStolen":
            change(event["target"], pay=[event["resource"]])
            change(actor, [event["resource"]])
        elif kind == "monopolyPlayed":
            for victim, n in event["collected"].items():
                change(victim, pay=[event["resource"]] * n)
                change(actor, [event["resource"]] * n)
        elif kind in ("tradeExecuted", "bankTradeExecuted"):
            give, ask = event["offering"], event["requesting"]
            change(actor, ask, give)
            if kind == "bankTradeExecuted":
                continue
            other = event["partner"]
            change(other, give, ask)
            if hero not in (actor, other):
                continue
            rival = other if actor == hero else actor
            record = dict(turn=turn, rival=rival, trade=event["tradeId"], own_offer=hero == actor)
            records.append(record)
            for c, gain, cost in ((actor, ask, give), (other, give, ask)):
                pending[c].append((record, "hero" if c == hero else "partner", Counter(gain)-Counter(cost)))
    for record in records:
        for side in ("hero", "partner"):
            record.setdefault(side, ("censored", turn))
    return records


def main():
    results = []
    for path in sorted(Path(".local/ladder/ranked").glob("*.json")):
        replay = json.loads((Path(".local/openhex") / path.name).read_text())
        deals = audit(replay)
        results += deals
        print(path.stem, len(deals), *(sum(r[k][0] in BUILD_COSTS for r in deals)
                                       for k in ("hero", "partner")))
    for side in ("hero", "partner"):
        print(side, Counter(r[side][0] for r in results))
    both = [r for r in results if all(r[k][0] != "censored" for k in ("hero","partner"))]
    print("Direct buy dependencies (hero, partner)",
          Counter((r["hero"][0] in BUILD_COSTS, r["partner"][0] in BUILD_COSTS) for r in both))


if __name__ == "__main__":
    main()
