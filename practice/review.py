"""List bookmarks, inspect the acting seat's decision, and compare a legal alternative."""
import argparse
from importlib import import_module
import json
import random
from pathlib import Path
from unittest.mock import patch

from catanatron.game import TURNS_LIMIT, is_valid_action
from catanatron.models.enums import ActionRecord, ActionType, RESOURCES
from catanatron.models.player import Color, Player
from catanatron.registry import REGISTRY
from catanatron.serialization import SCHEMA_VERSION, action_from_json, action_to_json, state_from_json, state_to_json
from catanatron.state_functions import get_actual_victory_points, get_dev_cards_in_hand, get_player_freqdeck
from catanatron.web.models import StoredGame, db, get_game_state
from sqlalchemy import text

from practice.bookmarks import Bookmark
from server import app
from bots.player import BotPlayer
from bots.intelligence import finish_features, finish_probability
from bots.threat_routes import forecast_route


def describe(position):
    player = position.state.current_player()
    print("Actor", player.color.value, "·", getattr(player, "LABEL", type(player).__name__))
    print("Own hand", dict(zip(RESOURCES, get_player_freqdeck(position.state, player.color))))
    cards = ("KNIGHT", "VICTORY_POINT", "ROAD_BUILDING", "YEAR_OF_PLENTY", "MONOPOLY")
    print("Own points", get_actual_victory_points(position.state, player.color),
          "· held development cards", {card: n for card in cards
              if (n := get_dev_cards_in_hand(position.state, player.color, card))})
    module = import_module(type(player).__module__)
    if not hasattr(module, "choose") or not player.is_bot:
        return
    # Capture the inputs to this *seated release's* normal chooser. The review
    # never substitutes true opponent cards for the bot's own estimates.
    with patch.object(module, "choose", wraps=module.choose) as choose:
        replayed = player.decide(position, position.playable_actions)
    print("Policy replay", json.dumps(action_to_json(replayed)))
    if choose.called and len(choose.call_args.args) >= 6:
        table = choose.call_args.args[5]
        for seat in getattr(table, "seats", ()):
            if seat.color != player.color:
                estimates = dict(zip(RESOURCES, (round(n, 1) for n in getattr(seat, "holdings", ()))))
                print(seat.color.value, "· visible points", seat.points,
                      "· hand size", seat.hand_size, "· estimated cards", estimates)


def continuation(position, action, seed):
    branch = position.copy()
    branch.random = branch.state.random = random.Random(seed)
    dice = random.Random(seed ^ 0x15A)
    random.Random(seed ^ 0xC47).shuffle(branch.state.development_listdeck)
    # Rebuild all player instances for each branch so their beliefs are
    # reconstructed from the log. Substitute the working bot for human seats.
    branch.state.players = [
        REGISTRY.build(REGISTRY.spec_of(p), p.color) if p.is_bot else BotPlayer(p.color)
        for p in position.state.players
    ]
    actor = action.color
    while branch.state.num_turns < TURNS_LIMIT:
        record = None
        if action.action_type == ActionType.ROLL:
            record = ActionRecord(action, (dice.randint(1, 6), dice.randint(1, 6)))
        branch.execute(action, action_record=record)
        if branch.winning_color():
            return branch.winning_color() == actor
        action = branch.state.current_player().decide(branch, branch.playable_actions)
    raise RuntimeError("Continuation reached the game turn limit")


def replay_steps(start, end, seat=None):
    """Walk the actions once, keeping each candidate's game at its pre-move state."""
    actors = [Player(Color[name]) for name in start["colors"]]
    game = state_from_json(start, actors)
    offset = len(game.state.action_records)
    for index, record in enumerate(end.state.action_records[offset:], offset + 1):
        if seat is None or record.action.color == seat:
            yield index, game, record.action
        game.execute(record.action, validate_action=False, action_record=record)
    actual = state_to_json(game)
    expected = state_to_json(end)
    # A recorded replay consumes no RNG. Its board, card counts, turn and log
    # must still match the finished game before we report any comparisons.
    if any(actual[k] != v for k, v in expected.items() if k not in ("game", "random_state")):
        raise ValueError("the recorded actions did not reproduce the final position")


def scan_saved_game(args, parser):
    from evaluations.eval_midgame_corpus import saved_prefix, stable_seed
    from evaluations.eval_self_review import print_report, run_review, sample_positions

    if args.move is not None or args.alternative or args.decision_move is not None or args.threats:
        parser.error("--scan reviews the whole game; use it without a move or single-move options")
    if min(args.positions, args.screen_worlds, args.finalists, args.workers, args.samples) < 1:
        parser.error("scan counts must be positive")
    if args.game:
        stored = db.session.get(StoredGame, args.game)
        if stored is None:
            parser.error("unknown saved game")
        end = get_game_state(stored.uuid)
        if end.winning_color() is None:
            parser.error("finish the game before scanning seat-private decisions")
        if end.vps_to_win != 10 or len(end.state.colors) != 4:
            parser.error("the scanner supports four-player games to ten points")
    else:
        stored = None
        # Practice saves are local SQLite rows. Use insertion order to find
        # the most recently created finished base game, even without bookmarks.
        latest = db.session.query(StoredGame.uuid).filter_by(schema_version=SCHEMA_VERSION)
        for game_id, in latest.order_by(text("rowid desc")):
            end = get_game_state(game_id)
            if end.winning_color() is not None and end.vps_to_win == 10 and len(end.state.colors) == 4:
                stored = db.session.get(StoredGame, game_id)
                break
        if stored is None:
            parser.error("no finished four-player game to ten points found")
    game_id = stored.uuid
    base_index = stored.base_index
    start = json.loads(stored.base_state)
    # All following operations work on in-memory copies. Release the connection
    # before the simulations so the browser can keep saving another game.
    db.session.remove()
    if base_index:
        try:
            start = saved_prefix(start) or start
        except ValueError:
            # A custom checkpoint may contain valid injected state whose prior
            # actions cannot be replayed from a fresh seeded board.
            pass
    offset = len(start["action_records"])
    seat = Color[args.seat] if args.seat else None
    print(f"Game {game_id} · {len(end.state.action_records)} recorded moves · "
          f"{seat.name if seat else 'all seats'}", flush=True)
    if offset:
        print(f"Starting after checkpoint move {offset}.")
    try:
        eligible, positions = sample_positions(
            replay_steps(start, end, seat), args.positions, stable_seed(game_id, args.seed)
        )
    except ValueError as e:
        parser.error(str(e))
    print(f"Found {eligible} eligible midgame decisions; sampled {len(positions)} "
          "from post-roll turns with an affordable build at three to eight points.", flush=True)
    result = run_review(positions, revision=args.revision, screen_worlds=args.screen_worlds,
                        verify_worlds=args.samples, finalists=args.finalists, workers=args.workers)
    if positions:
        print_report(result)
    else:
        print("No qualifying build, trade or save decisions to compare.")
    if args.output:
        report = {"game": game_id, "seat": args.seat, "seed": args.seed, "start_after": offset,
                  "eligible": eligible, "sampled": len(positions), "review": result}
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, indent=2) + "\n")
        print(f"Saved report to {args.output}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game", nargs="?")
    parser.add_argument("move", type=int, nargs="?")
    parser.add_argument("--decision-move", type=int,
                        help="inspect this earlier move if the bookmark was made after the decision")
    parser.add_argument("--threats", action="store_true",
                        help="show the working observer's end-of-turn rival win estimates")
    parser.add_argument("--alternative", help="working, an option number, or JSON action for a custom trade")
    parser.add_argument("--samples", type=int, default=32)
    parser.add_argument("--seed", type=int, default=410000)
    parser.add_argument("--scan", action="store_true",
                        help="review a finished game or the most recent completed base game")
    parser.add_argument("--seat", type=str.upper, choices=[c.name for c in Color],
                        help="scan only this seat's decisions")
    parser.add_argument("--revision", default="v_17", help="local Git policy revision used for scan continuations")
    parser.add_argument("--positions", type=int, default=6, help="maximum positions to screen in a scan")
    parser.add_argument("--screen-worlds", type=int, default=6, help="paired futures per screening action")
    parser.add_argument("--finalists", type=int, default=3, help="maximum alternatives to recheck")
    parser.add_argument("--workers", type=int, default=4, help="parallel workers for the scan")
    parser.add_argument("--output", type=Path, help="write the private scan report as JSON")
    args = parser.parse_args()
    if args.scan:
        with app.app_context():
            scan_saved_game(args, parser)
        return
    if args.seat or args.output:
        parser.error("--seat and --output require --scan")
    if (args.game is None) != (args.move is None) or args.samples < 1:
        parser.error("supply a game and move together, and a positive sample count")
    if args.decision_move is not None and (args.move is None or not 1 <= args.decision_move <= args.move):
        parser.error("--decision-move must be between 1 and the bookmarked move")
    with app.app_context():
        if args.game is None:
            bookmarks = Bookmark.query.order_by(Bookmark.game_id, Bookmark.move).all()
            if not bookmarks:
                print("No bookmarked moves. Use ./review.sh --scan to review a finished game.")
            for mark in bookmarks:
                print(mark.game_id, mark.move)
                if mark.note:
                    print(mark.note)
            return
        if db.session.get(StoredGame, args.game) is None:
            parser.error("unknown saved game")
        mark = Bookmark.query.filter_by(game_id=args.game, move=args.move).first()
        if mark and mark.note:
            print(mark.note)
        end = get_game_state(args.game)
        if end is None or not 1 <= args.move <= len(end.state.action_records):
            parser.error("unknown game or move")
        if end.winning_color() is None:
            parser.error("finish the game before reviewing seat-private decisions")
        move = args.decision_move if args.decision_move is not None else args.move
        position = get_game_state(args.game, move - 1)
        original = end.state.action_records[move - 1].action
        # The engine attaches the outcome to these two decisions in its log.
        if original.action_type in (ActionType.BUY_DEVELOPMENT_CARD, ActionType.ROLL):
            original = original._replace(value=None)
        print("Recorded move", json.dumps(action_to_json(original)))
        describe(position)
        observer = BotPlayer(original.color)
        if args.threats:
            module = import_module(type(observer).__module__)
            with patch.object(module, "choose", wraps=module.choose) as choose:
                working = observer.decide(position, position.playable_actions)
            if choose.called:
                table = choose.call_args.args[5]
                order = [s.color for s in table.seats]
                rivals = [s for s in table.seats if s.color != original.color]
                if (table.turn_color == original.color and len(order) == 4 and table.target_points == 10
                        and max(s.points for s in rivals) >= 6):
                    army = max([3] + [s.knights + 1 for s in table.seats if s.has_army])
                    print("Estimated rival wins before your next turn if you end here")
                    ranks = []
                    for rival in rivals:
                        distance = (order.index(rival.color) - order.index(original.color)) % len(order)
                        chance = finish_probability(finish_features(rival, army, distance))
                        ranks.append((chance, rival))
                    for chance, rival in sorted(ranks, key=lambda pair: -pair[0]):
                        route = forecast_route(position.state.board, rival, table).lower().replace("_", " ")
                        percent = f"{chance:.0%}" if chance >= .01 else "<1%"
                        print(f"{rival.color.value}: {percent} · {rival.points} public VP · "
                              f"resources {rival.hand_size} · development cards {rival.dev_count} · "
                              f"plausible finish: {route}")
                else:
                    print("Estimates apply on the observer's own late turn in four-seat, ten-point games.")
            else:
                print("Forced action; no threat assessment for this decision.")
        else:
            working = observer.decide(position, position.playable_actions)
        print(f"Working bot at move {move}", json.dumps(action_to_json(working)))
        options = sorted(position.playable_actions, key=lambda a: json.dumps(action_to_json(a)))
        for i, move in enumerate(options, 1):
            print(i, json.dumps(action_to_json(move)))
        if args.alternative is None:
            return
        if args.alternative == "working":
            alternative = working
            if alternative == original:
                print("Both policies chose the recorded move.")
                return
        elif args.alternative.isdecimal():
            index = int(args.alternative)
            if not 1 <= index <= len(options):
                parser.error("option number out of range")
            alternative = options[index - 1]
        else:
            try:
                alternative = action_from_json(json.loads(args.alternative))
            except (TypeError, KeyError, IndexError, ValueError):
                parser.error("invalid JSON action")
        if not is_valid_action(options, position.state, alternative):
            parser.error("alternative is illegal in this position")
        if alternative == original:
            parser.error("choose a move different from the recorded action")
        wins = [sum(continuation(position, action, seed)
                    for seed in range(args.seed, args.seed + args.samples))
                for action in (original, alternative)]
        print(f"Acting-seat wins on {args.samples} matched continuations each: "
              f"recorded {wins[0]}, alternative {wins[1]}.")
        print("Recorded starting hands, fresh dice and remaining deck, bots in human seats.")


if __name__ == "__main__":
    main()
