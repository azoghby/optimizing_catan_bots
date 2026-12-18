"""Replay Red's completed table without mutating the save or sampling future moves."""
from catanatron import Color
from catanatron.apply_action import yield_resources
from catanatron.models.enums import ActionType as T
from catanatron.serialization import action_record_from_json
from catanatron.state_functions import player_num_resource_cards


def weight(number):
    return 6 - abs(7 - number)


def site(board, node):
    # Long-run production potential of one new settlement or one upgrade.
    # Ignore today's robber and bank, which can both move before the next roll.
    tiles = sorted((t.number, t.resource) for t in board.map.adjacent_tiles[node] if t.resource)
    return dict(tiles=tiles, pips=sum(weight(number) for number, _ in tiles))


def decision(game, action, move, turn):
    state = game.state
    kind = action.action_type
    if action.color != Color.RED:
        return
    if kind == T.END_TURN:
        options = {a.action_type for a in game.playable_actions}
        build = "city" if T.BUILD_CITY in options else "settlement" if T.BUILD_SETTLEMENT in options else None
        if build:
            return dict(kind="pass", move=move, turn=turn, build=build,
                        cards=player_num_resource_cards(state, Color.RED), limit=state.discard_limit)
    if kind in (T.BUILD_CITY, T.BUILD_SETTLEMENT):
        chosen = site(state.board, action.value)
        best = max((site(state.board, a.value) for a in game.playable_actions if a.action_type == kind),
                   key=lambda s: s["pips"], default=chosen)
        return dict(kind="site", move=move, turn=turn, chosen=chosen, best=best,
                    build="city" if kind == T.BUILD_CITY else "settlement")


def analyze(game, records):
    expected = [0]*5
    actual = [0]*5
    turns = 0
    decisions = []
    for move, entry in enumerate(records, 1):
        record = action_record_from_json(entry)
        if record.action.action_type == T.ROLL:
            turns += 1
            rolled = sum(entry[1])
            for number in range(2, 13):
                if number == 7:
                    continue
                paid, _ = yield_resources(game.state.board, game.state.resource_freqdeck, number)
                for i, n in enumerate(paid.get(Color.RED, ())):
                    expected[i] += n * weight(number)
                    if rolled == number:
                        actual[i] += n
        else:
            choice = decision(game, record.action, move, turns)
            if choice:
                decisions.append(choice)
        game.execute(record.action, validate_action=False, action_record=record)
    return dict(expected=[n/36 for n in expected], actual=actual, decisions=decisions)
