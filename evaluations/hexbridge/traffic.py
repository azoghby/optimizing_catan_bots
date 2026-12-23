"""Per-seat public market activity. Computed after play, independent of policy."""
from collections import Counter


def activity(events, colors):
    totals = {color: Counter() for color in colors}
    active = None
    for event in events:
        kind = event["type"]
        player = event.get("player")
        if kind == "diceRolled":
            active = player
        elif kind == "turnEnded":
            active = None
        elif kind == "tradeProposed":
            totals[player]["offers" if event.get("counterTo") is None else "counters"] += 1
        elif kind == "tradeAccepted":
            totals[player]["acceptances"] += 1
        elif kind == "tradeExecuted":
            partner = event["partner"]
            change = sum(event["requesting"].values()) - sum(event["offering"].values())
            totals[player]["net_cards"] += change
            totals[partner]["net_cards"] -= change
            for seat in (player, partner):
                totals[seat]["own_turn" if seat == active else "other_turn"] += 1
        elif kind == "devCardBought":
            totals[player]["dev_cards_bought"] += 1
        elif kind == "bankTradeExecuted":
            totals[player]["bank_got"] += sum(event["requesting"].values())
    return totals
