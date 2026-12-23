"""A single OpenHex seat. No networking or access to opponents' hands."""

from collections import Counter

from catanatron.models.actions import generate_playable_actions
from catanatron.models.enums import RESOURCES
from catanatron.models.enums import ActionPrompt as P
from catanatron.models.enums import ActionType as T

from catanatron.state_functions import (
    get_dev_cards_in_hand, get_visible_victory_points,
)

from browser.engine import Expert, Normal

from .position import Geometry, color, point, terms


def amounts(values):
    return {r.lower(): n for r, n in zip(RESOURCES, values) if n}


def search_compatible(state, observer, target):
    """Can every rival be below target, as required by the rollout engine?

    OpenHex awards a win only to the current player. A road cut can give
    another seat ten before their turn. The tactical policy can still play.
    """
    remaining = 5 - get_dev_cards_in_hand(state, observer, "VICTORY_POINT")
    capacity = len(state.development_listdeck)
    for color in state.colors:
        if color != observer:
            room = target - 1 - get_visible_victory_points(state, color)
            if room < 0:
                return False
            capacity += min(room, get_dev_cards_in_hand(state, color))
    return capacity >= remaining


def connected(board, owner, edge):
    """A route may end at an enemy building but cannot extend through it."""
    for node in edge:
        if node in board.buildings:
            if board.buildings[node][0] == owner:
                return True
            continue
        if any(c == owner and node in road for road, c in board.roads.items()):
            return True
    return False


def eligible(d, hero):
    pending = d.get("pendingAction") or {}
    if pending.get("type") == "discardResources":
        return bool(pending["players"].get(hero))
    return d["currentPlayer"] == hero or bool(unanswered(d, hero))


def unanswered(d, hero):
    counters = {t["counterTo"] for t in d["trades"] if t["proposer"] == hero}
    return [
        t
        for t in d["trades"]
        if t["counterTo"] is None
        and t["tradeId"] not in counters
        and hero not in t["accepting"] + t["rejected"]
        and t["proposer"] != hero
    ]


class Seat:
    def __init__(self, board, mode="normal"):
        self.geometry = Geometry(board)
        self.policy = {"normal": Normal, "expert": Expert}[mode]
        self.target = None
        self.search_stats = Counter()

    def decide(self, d, hero, events, *, allow_offers=True):
        if not eligible(d, hero):
            return None
        pending = d.get("pendingAction") or {}
        kind = pending.get("type")
        if kind == "stealFromPlayer":
            targets = pending["targets"]
            return {
                "type": kind,
                "target": self.target if self.target in targets else targets[0],
            }
        game = self.geometry.project(d, hero, events)
        s = game.state
        bot = self.policy(color(hero))
        if not allow_offers and hasattr(bot, "limit"):
            # A closing bank exchange or build takes priority over another bid.
            bot.limit = 0
        if hasattr(bot, "observe_openhex"):
            bot.observe_openhex(game, events)
        if not s.is_initial_build_phase:
            # Board's component cache can retain a blocked junction after a cut.
            # Filter at source so planners see the same roads as the server.
            owner = color(hero)
            if isinstance(bot, Expert) and not search_compatible(s, owner, game.vps_to_win):
                bot.budget = 0
                self.search_stats["offturn_finish"] += 1
            board = s.board
            board.buildable_edges_cache[owner] = [
                e for e in board.buildable_edges(owner) if connected(board, owner, e)
            ]

        def choose():
            game.playable_actions = [
                a
                for a in generate_playable_actions(s)
                if a.action_type != T.PLAY_YEAR_OF_PLENTY or len(a.value) == 2
            ]
            choice = bot.decide(game, game.playable_actions)
            if getattr(bot, "last_search", None) is not None:
                pairs, changed = bot.last_search
                self.search_stats["forks"] += 1
                self.search_stats["pairs"] += pairs
                self.search_stats["under_two"] += pairs < 2
                self.search_stats["switches"] += int(bool(changed))
            return choice

        if kind == "discardResources":
            s.current_prompt = P.DISCARD
            s.is_discarding = True
            count = pending["players"][hero]
            s.discard_counts[s.current_player_index] = count
            pay = Counter()
            for _ in range(count):
                a = choose()
                pay[a.value.lower()] += 1
                game.execute(a)
            return {"type": kind, "resources": dict(pay)}

        if d["trades"]:
            return self.trade(d, hero, s, choose)
        s.current_prompt = {
            "placeInitialSettlement": P.BUILD_INITIAL_SETTLEMENT,
            "placeInitialRoad": P.BUILD_INITIAL_ROAD,
            "moveRobber": P.MOVE_ROBBER,
        }.get(kind, P.PLAY_TURN)
        if kind == "placeFreeRoad":
            s.is_road_building = True
            s.free_roads_available = pending["remaining"]
        a = choose()
        k, v = a.action_type, a.value
        simple = {
            T.ROLL: "rollDice",
            T.END_TURN: "endTurn",
            T.BUY_DEVELOPMENT_CARD: "buyDevCard",
            T.PLAY_ROAD_BUILDING: "playRoadBuilding",
        }
        if k in simple:
            return {"type": simple[k]}
        if k in (T.BUILD_SETTLEMENT, T.BUILD_CITY):
            return {
                "type": kind
                if s.is_initial_build_phase
                else ("buildCity" if k == T.BUILD_CITY else "buildSettlement"),
                "vertex": self.geometry.vertices[v],
            }
        if k == T.BUILD_ROAD:
            return {
                "type": kind or "buildRoad",
                "edge": [self.geometry.vertices[n] for n in v],
            }
        if k == T.MARITIME_TRADE:
            return {
                "type": "tradeWithBank",
                "offering": dict(Counter(r.lower() for r in v[:-1] if r)),
                "requesting": {v[-1].lower(): 1},
            }
        if k == T.OFFER_TRADE:
            return {
                "type": "proposeTrade",
                "offering": amounts(v[:5]),
                "requesting": amounts(v[5:]),
            }
        if k == T.PLAY_YEAR_OF_PLENTY:
            return {"type": "playYearOfPlenty", "resources": [r.lower() for r in v]}
        if k == T.PLAY_MONOPOLY:
            return {"type": "playMonopoly", "resource": v.lower()}
        if k in (T.PLAY_KNIGHT_CARD, T.MOVE_ROBBER):
            if k == T.PLAY_KNIGHT_CARD:
                game.execute(a)
                v = choose().value
            (x, y, z), victim = v
            self.target = victim.name.lower() if victim else None
            return {
                "type": "playKnight" if k == T.PLAY_KNIGHT_CARD else "moveRobber",
                "hex": point((x, z, y)),
            }
        raise ValueError(a)

    def trade(self, d, hero, s, choose):
        active = hero == d["currentPlayer"]
        offers = (
            [t for t in d["trades"] if t["counterTo"] is None]
            if active
            else unanswered(d, hero)
        )
        # Three rejections can close an original while its counters stay
        # executable. Keep those choices in the normal confirmation policy.
        offer = offers[0] if offers else None
        tid = offer["tradeId"] if offer else None
        s.is_resolving_trade = True
        s.current_prompt = P.DECIDE_ACCEPTEES if active else P.DECIDE_TRADE
        if offer:
            s.current_trade = terms(offer) + (s.current_turn_index,)
        accepting = offer["accepting"] if offer else ()
        s.acceptees = tuple(c.name.lower() in accepting for c in s.colors)
        counters = {}
        for t in d["trades"]:
            if offer and t["counterTo"] == tid:
                counters[color(t["proposer"])] = t
            elif not offer:
                # One price per seat. If declined, its next price will be
                # evaluated on the following state refresh.
                counters.setdefault(color(t["proposer"]), t)
        s.counteroffers = tuple(
            terms(counters[c])[5:] + terms(counters[c])[:5] if c in counters else None
            for c in s.colors
        )
        a = choose()
        if a.action_type == T.CONFIRM_TRADE:
            partner = a.value[-1]
            if s.acceptees[s.colors.index(partner)]:
                return {
                    "type": "confirmTrade",
                    "tradeId": tid,
                    "partner": partner.name.lower(),
                }
            return {"type": "confirmTrade", "tradeId": counters[partner]["tradeId"]}
        if not offer:
            return {"type": "rejectTrade", "tradeId": d["trades"][0]["tradeId"]}
        if a.action_type == T.COUNTER_TRADE:
            v = a.value[5:] + a.value[:5]
            if not any(t["proposer"] == hero and terms(t) == v for t in d["trades"]):
                return {
                    "type": "proposeTrade",
                    "counterTo": tid,
                    "offering": amounts(v[:5]),
                    "requesting": amounts(v[5:]),
                }
            return {"type": "rejectTrade", "tradeId": tid}
        return {
            "type": {
                T.REJECT_TRADE: "rejectTrade",
                T.ACCEPT_TRADE: "acceptTrade",
                T.CANCEL_TRADE: "cancelTrade",
            }[a.action_type],
            "tradeId": tid,
        }
