"""Learn paired purchase decisions from trade and expansion alternatives."""
import json
from pathlib import Path

from catanatron.models.enums import ActionType as T, RESOURCES
from catanatron.state_functions import get_actual_victory_points, get_played_dev_cards, get_player_freqdeck


BASE = "4e86ce18a02f9231e68b5af50521b1aaf8fa54f8"
STORE = Path(__file__).resolve().parents[1] / ".local" / "replay-learning"


def promoted_seats(store):
    for path in sorted(store.glob("round-*/result.json")):
        result = json.loads(path.read_text())
        if result["base"] == BASE and (result["evaluation"] or {}).get("promoted"):
            yield f"Replay round {result['round']}", result["champion"]


def decision_pair(game, proposed, legal):
    if proposed.action_type == T.BUILD_ROAD:
        from .road_site_candidate import reconsider, road_context
        site = reconsider(game, proposed)
        if site == proposed:
            return None
        return "BUILD_ROAD/settle-first/" + road_context(game, proposed), site
    if proposed.action_type not in (T.OFFER_TRADE, T.MARITIME_TRADE):
        return None
    draw = next((a for a in legal if a.action_type == T.BUY_DEVELOPMENT_CARD), None)
    if draw is None or game.vps_to_win != 10 or len(game.state.colors) != 4:
        return None
    if not 3 <= get_actual_victory_points(game.state, proposed.color) <= 8:
        return None
    own = get_played_dev_cards(game.state, proposed.color, "KNIGHT")
    rival = max(get_played_dev_cards(game.state, c, "KNIGHT") for c in game.state.colors if c != proposed.color)
    return trade_context(proposed, get_player_freqdeck(game.state, proposed.color), own, rival), draw


def trade_context(proposed, hand, own, rival):
    after = list(hand)
    if proposed.action_type == T.OFFER_TRADE:
        for i in range(5):
            after[i] += proposed.value[5+i] - proposed.value[i]
    else:
        for resource in proposed.value[:-1]:
            if resource:
                after[RESOURCES.index(resource)] -= 1
        after[RESOURCES.index(proposed.value[-1])] += 1
    can_buy = min(after[2:]) > 0
    race = own >= 1 and max(own, rival) >= 2 and abs(own - rival) <= 1
    key = "/".join((proposed.action_type.name, "keeps-draw" if can_buy else "loses-draw",
                    "army-race" if race else "ordinary"))
    return key


def learned_seat(base, rules):
    """The rules are fixed for the life of a game. Only seat-visible inputs select a rule."""
    active = frozenset(rules)

    class ReplaySeat(base):
        def decide(self, game, playable_actions):
            proposed = super().decide(game, playable_actions)
            if not active:
                return proposed
            pair = decision_pair(game, proposed, playable_actions)
            return pair[1] if pair and pair[0] in active else proposed

    return ReplaySeat
