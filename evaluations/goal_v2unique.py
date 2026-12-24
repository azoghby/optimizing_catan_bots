"""Sites with a same-turn counter price check against public OpenHex events."""
from catanatron.models.enums import ActionType as T

from .goal_v2sites import Candidate as Sites
from .hexbridge.position import terms


def repeated_price(events, actor, price):
    """An automatic closure is not a refusal. Use only explicit rejections."""
    rejected = set()
    for event in reversed(events):
        if event["type"] == "turnEnded":
            break
        if event["type"] == "tradeRejected":
            rejected.add(event["tradeId"])
        elif (event["type"] == "tradeProposed" and event.get("player") == actor
              and event.get("tradeId") in rejected and event.get("counterTo") is not None
              and terms(event) == price):
            return True
    return False


class Candidate(Sites):
    LABEL = "Auction V2 unique counters"

    def decide(self, game, playable_actions):
        move = super().decide(game, playable_actions)
        if move.action_type == T.COUNTER_TRADE:
            # Catanatron records the active player's side first. OpenHex
            # records the responder's payment first, even on older originals.
            price = move.value[5:10] + move.value[:5]
            if repeated_price(getattr(self, "_messages", ()), self.color.name.lower(), price):
                return next(a for a in playable_actions if a.action_type == T.REJECT_TRADE)
        return move
