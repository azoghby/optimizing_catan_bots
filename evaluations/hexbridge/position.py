"""Project a coordinate-format OpenHex seat view into our practice engine."""

from collections import defaultdict
from random import Random

from catanatron import Color, Game
from catanatron import state_functions as sf
from catanatron.models.enums import RESOURCES, Action, ActionRecord
from catanatron.models.enums import ActionType as T
from catanatron.models.map import CatanMap, build_map

from browser.engine import Normal

TERRAIN = {
    "forest": "WOOD",
    "hills": "BRICK",
    "pasture": "SHEEP",
    "fields": "WHEAT",
    "mountains": "ORE",
    "desert": None,
}
DEV = {
    "knight": "KNIGHT",
    "victoryPoint": "VICTORY_POINT",
    "yearOfPlenty": "YEAR_OF_PLENTY",
    "roadBuilding": "ROAD_BUILDING",
    "monopoly": "MONOPOLY",
}
OFFSETS = {
    "NORTH": (1, 0, 1),
    "NORTHEAST": (1, 0, 0),
    "SOUTHEAST": (1, 1, 0),
    "SOUTH": (0, 1, 0),
    "SOUTHWEST": (0, 1, 1),
    "NORTHWEST": (0, 0, 1),
}


def color(name):
    return Color[name.upper()]


def xyz(pt):
    return pt["x"], pt["y"], pt["z"]


def cube(pt):
    x, y, z = xyz(pt)
    return x, z, y


def point(coords):
    return dict(zip("xyz", coords))


def bundle(resources):
    return tuple(resources.get(r.lower(), 0) for r in RESOURCES)


def terms(offer):
    return bundle(offer["offering"]) + bundle(offer["requesting"])


def cards(resources):
    return [r for r, n in zip(RESOURCES, bundle(resources)) for _ in range(n)]


class Geometry:
    def __init__(self, board):
        base = build_map("BASE")
        self.nodes = {}
        for tile in board["tiles"]:
            land = base.land_tiles[cube(tile["hex"])]
            land.resource = TERRAIN[tile["terrain"]]
            land.number = tile.get("number") or None
            for ref, node in land.nodes.items():
                key = tuple(a + b for a, b in zip(xyz(tile["hex"]), OFFSETS[ref.name]))
                if self.nodes.setdefault(key, node) != node:
                    raise ValueError("Inconsistent vertex mapping")
        self.vertices = {v: point(k) for k, v in self.nodes.items()}
        if len(self.vertices) != 54 or len(self.nodes) != 54:
            raise ValueError("Expected standard four-player board")
        self.map = CatanMap.from_tiles(base.tiles)
        self.map.port_nodes = defaultdict(set)
        for port in board["ports"]:
            r = port.get("resource")
            self.map.port_nodes[r.upper() if r else None].update(self.edge(port))

    def edge(self, event):
        return tuple(sorted(self.nodes[xyz(v)] for v in event["edge"]))

    def history(self, s, events):
        offers = {}
        # OpenHex allows simultaneous offers and a seat can counter and then
        # reject. The decision model expects one response per seat for the
        # current offer. Keep every executed transfer, including older offers.
        active = None
        answered = set()

        def first_reply(trade_id, actor):
            return (
                trade_id == active
                and actor not in answered
                and actor != color(offers[trade_id]["player"])
            )

        for e in events:
            if not e.get("player"):
                continue
            c, k = color(e["player"]), e["type"]

            def record(kind, value=None, result=None, actor=c):
                nonlocal active
                if kind not in (T.OFFER_TRADE, T.COUNTER_TRADE, T.ACCEPT_TRADE, T.REJECT_TRADE):
                    active = None
                s.action_records.append(
                    ActionRecord(Action(actor, kind, value), result)
                )

            if k in ("setupSettlementPlaced", "settlementBuilt"):
                v = self.nodes[xyz(e["vertex"])]
                s.board.build_settlement(c, v, k == "setupSettlementPlaced")
                sf.build_settlement(s, c, v, True)
                record(T.BUILD_SETTLEMENT, v)
            elif k in ("setupRoadPlaced", "roadBuilt", "freeRoadPlaced"):
                edge = self.edge(e)
                s.board.build_road(c, edge)
                sf.build_road(s, c, edge, True)
                record(T.BUILD_ROAD, edge)
            elif k == "cityBuilt":
                v = self.nodes[xyz(e["vertex"])]
                s.board.build_city(c, v)
                sf.build_city(s, c, v)
                record(T.BUILD_CITY, v)
            elif k == "diceRolled":
                dice = e["die1"], e["die2"]
                record(T.ROLL, dice, dice)
            elif k == "turnEnded":
                record(T.END_TURN)
            elif k == "devCardBought":
                record(T.BUY_DEVELOPMENT_CARD, DEV.get(e.get("card")))
            elif k == "roadBuildingPlayed":
                record(T.PLAY_ROAD_BUILDING)
            elif k == "monopolyPlayed":
                record(T.PLAY_MONOPOLY, e["resource"].upper())
            elif k == "yearOfPlentyPlayed":
                record(T.PLAY_YEAR_OF_PLENTY, tuple(r.upper() for r in e["resources"]))
            elif k in ("knightPlayed", "robberMoved"):
                if k == "knightPlayed":
                    record(T.PLAY_KNIGHT_CARD)
                if e.get("hex"):
                    record(T.MOVE_ROBBER, (cube(e["hex"]), None))
            elif k in ("resourceStolen", "nothingToSteal"):
                i = next(
                    i
                    for i in reversed(range(len(s.action_records)))
                    if s.action_records[i].action.action_type == T.MOVE_ROBBER
                )
                pos = s.action_records[i].action.value[0]
                s.action_records[i] = ActionRecord(
                    Action(c, T.MOVE_ROBBER, (pos, color(e["target"]))),
                    e.get("resource", "").upper() or None,
                )
            elif k == "resourcesDiscarded":
                for r in cards(e["resources"]):
                    record(T.DISCARD_RESOURCE, r)
            elif k == "bankTradeExecuted":
                pay = cards(e["offering"])
                for i, r in enumerate(cards(e["requesting"])):
                    record(T.MARITIME_TRADE, tuple((pay if i == 0 else []) + [r]))
            elif k == "tradeProposed":
                offers[e["tradeId"]] = e
                v = terms(e)
                if e.get("counterTo") is not None:
                    if first_reply(e["counterTo"], c):
                        record(T.COUNTER_TRADE, v[5:] + v[:5])
                        answered.add(c)
                else:
                    active = e["tradeId"]
                    answered.clear()
                    record(T.OFFER_TRADE, v)
            elif k in ("tradeAccepted", "tradeRejected"):
                offer = offers[e["tradeId"]]
                if first_reply(e["tradeId"], c):
                    answered.add(c)
                    record(
                        T.ACCEPT_TRADE if k == "tradeAccepted" else T.REJECT_TRADE,
                        terms(offer),
                    )
            elif k == "tradeExecuted":
                v = terms(e)
                partner = color(e["partner"])
                if offers[e["tradeId"]].get("counterTo") is not None:
                    c, partner = partner, c
                    v = v[5:] + v[:5]
                record(T.CONFIRM_TRADE, v + (partner,), actor=c)
            elif k == "tradeCancelled" and active == e["tradeId"]:
                record(T.CANCEL_TRADE)

    def project(self, d, hero, events):
        order = tuple(map(color, d["turnOrder"]))
        if len(order) != 4 or d["config"]["victoryPoints"] != 10:
            raise ValueError("Requires standard OpenHex 4p")
        game = Game([Normal(c) for c in order], seed=71, catan_map=self.map)
        s = game.state
        s.colors = order
        s.players = [Normal(c) for c in order]
        s.color_to_index = {c: i for i, c in enumerate(order)}
        s.current_turn_index = order.index(color(d["currentPlayer"]))
        s.current_player_index = order.index(color(hero))
        s.is_initial_build_phase = d["isSetupPhase"]
        s.num_turns = d["turnNumber"]
        self.history(s, events)
        board = d["board"]
        if len(s.board.roads) != 2 * len(board.get("roads", [])) or len(
            s.board.buildings
        ) != len(board.get("settlements", [])) + len(board.get("cities", [])):
            raise ValueError("Board and event history out of sync")
        s.board.robber_coordinate = cube(board["robberHex"])
        s.board.road_color = (
            color(d["longestRoadPlayer"]) if d["longestRoadPlayer"] else None
        )
        s.board.road_length = max(p["longestRoadLength"] for p in d["players"])
        s.resource_freqdeck = list(bundle(d["bank"]))
        # Populate missing identities using public totals only, never the server's hidden hands.
        me = next(p for p in d["players"] if p["color"] == hero)
        stock = [
            r
            for r, b, h in zip(RESOURCES, s.resource_freqdeck, bundle(me["hand"]))
            for _ in range(19 - b - h)
        ]
        Random(71).shuffle(stock)
        deck = s.development_listdeck
        for p in d["players"]:
            for pile in [p["playedDevCards"], me["devCards"] if p is me else {}]:
                for card, n in pile.items():
                    for _ in range(n):
                        deck.remove(DEV[card])
        for p in d["players"]:
            name = p["color"]
            c = color(name)
            key = sf.player_key(s, c) + "_"
            data = s.player_state
            active = name == d["currentPlayer"]
            hand = (
                cards(me["hand"])
                if p is me
                else [stock.pop() for _ in range(p["handSize"])]
            )
            dev = (
                [DEV[k] for k, n in me["devCards"].items() for _ in range(n)]
                if p is me
                else [deck.pop() for _ in range(p["devCardCount"])]
            )
            for r in RESOURCES:
                data[key + r + "_IN_HAND"] = hand.count(r)
            for raw, card in DEV.items():
                data[key + card + "_IN_HAND"] = dev.count(card)
                data[key + "PLAYED_" + card] = p["playedDevCards"].get(raw, 0)
                data[key + card + "_OWNED_AT_START"] = dev.count(card) > p.get(
                    "devCardsBoughtThisTurn", {}
                ).get(raw, 0)
            data[key + "HAS_ROLLED"] = active and d["dice"] is not None
            data[key + "HAS_PLAYED_DEVELOPMENT_CARD_IN_TURN"] = (
                active and d["playedDevCardThisTurn"]
            )
            data[key + "LONGEST_ROAD_LENGTH"] = p["longestRoadLength"]
            s.board.road_lengths[c] = p["longestRoadLength"]
            for flag, field in (
                ("HAS_ROAD", "longestRoadPlayer"),
                ("HAS_ARMY", "largestArmyPlayer"),
            ):
                data[key + flag] = name == d[field]
                data[key + "VICTORY_POINTS"] += 2 * data[key + flag]
            data[key + "ACTUAL_VICTORY_POINTS"] = data[
                key + "VICTORY_POINTS"
            ] + dev.count("VICTORY_POINT")
        if stock or len(deck) != d["devCardDeck"]["remaining"]:
            raise ValueError("Inconsistent public card counts")
        return game
