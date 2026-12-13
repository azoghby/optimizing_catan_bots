"""Start a playable copy at a decision, leaving the source game untouched."""
import argparse
import random
from uuid import uuid4
from importlib import import_module
from tempfile import TemporaryDirectory
import sys

from catanatron import Color, Game
from catanatron.registry import REGISTRY
from catanatron.serialization import state_from_json, state_to_json
from catanatron.web.models import get_game_state, upsert_game_state
from werkzeug.exceptions import HTTPException

from server import app
from versions import export_policy


def featured_position(example="city"):
    revision, seed, move = {
        "city": ("v_15", 573194, 396),
        "deal": ("v_17", 938016, 495),
        "road": ("v_17", 925056, 188),
        "army": ("v_17", 824003, 353),
        "cards": ("v_17", 874027, 264),
        "city-site": ("v_17", 856001, 91),
    }[example]
    with TemporaryDirectory() as folder:
        package = "practice_example_" + revision
        export_policy(folder, revision, package)
        sys.path.insert(0, folder)
        try:
            policy = import_module(package + ".player").BotPlayer
            game = Game([policy(color) for color in Color], seed=seed)
            for _ in range(move - 1):
                game.play_tick()
            return game
        finally:
            sys.path.remove(folder)


def for_practice(position, seed):
    # The browser initially requests Red's perspective. Relabel the acting seat
    # everywhere the engine serializes a color, including the public action log.
    hero = position.state.current_color().name
    labels = {hero: "RED", "RED": hero}

    def relabel(value):
        if isinstance(value, str):
            return labels.get(value, value)
        if isinstance(value, (list, tuple)):
            return [relabel(item) for item in value]
        if isinstance(value, dict):
            return {relabel(k): relabel(v) for k, v in value.items()}
        return value

    doc = relabel(state_to_json(position))
    doc["game"]["id"] = str(uuid4())
    rng = random.Random(seed)
    rng.shuffle(doc["development_listdeck"])
    doc["random_state"] = rng.getstate()
    seats = [REGISTRY.build("HUMAN" if color == Color.RED else "v_17", color)
             for color in (Color[name] for name in doc["colors"])]
    return state_from_json(doc, seats)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("game", nargs="?", help="finished local game ID; omit for the published example")
    p.add_argument("move", nargs="?", type=int, help="one-based decision number")
    p.add_argument("--seed", type=int, help="repeat the future dice and undealt deck for matched practice")
    p.add_argument("--example", choices=("deal", "road", "army", "city", "city-site", "cards"), help="play a published decision")
    args = p.parse_args()
    if args.example and args.game:
        p.error("choose a published example or a local game")
    if (args.game is None) != (args.move is None):
        p.error("provide both the finished game ID and the decision number, or neither")
    with app.app_context():
        if args.game is None:
            game = featured_position(args.example or "city")
        else:
            try:
                head = get_game_state(args.game)
                if not head.winning_color():
                    p.error("choose a finished game to practice from its acting seat")
                if not 1 <= args.move <= len(head.state.action_records):
                    p.error("move outside the saved game")
                game = get_game_state(args.game, args.move - 1)
            except HTTPException as error:
                p.error(f"saved game or earlier position unavailable ({error.code})")
        seed = args.seed if args.seed is not None else random.SystemRandom().getrandbits(63)
        practice = for_practice(game, seed)
        upsert_game_state(practice)
        print(f"Play move {len(game.state.action_records)+1} as Red "
              f"(original seat {game.state.current_color().name.title()}). Future seed {seed}.")
        print(f"http://127.0.0.1:5071/games/{practice.id}")
        print("Run ./play.sh in the project directory if the local server is stopped.")


if __name__ == "__main__":
    main()
