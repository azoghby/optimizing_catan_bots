"""One late-game fork per archived board, using only public information to select it."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import partial
import json
from pathlib import Path

from catanatron.models.enums import ActionType as T
from catanatron.serialization import action_record_from_json
from catanatron.state_functions import get_player_freqdeck
from bots.last_point import LastPoint, draw_option, Fast211
from experiments.midgame_world import branch_wins
from .archive_turns import load
from .eval_midgame_corpus import stable_seed


class Observer(LastPoint):
    def select_move(self, color, hand, board, actions, offered, table):
        self.table = table
        return super().select_move(color, hand, board, actions, offered, table)


def trial(row, cache, samples):
    indices = {d['index'] for d in row['decisions'] if d['points'] == 9 and d['first'] == 'END_TURN'}
    if not indices:
        return
    game, records = load(cache / row['board'])
    for index, payload in enumerate(records):
        if index in indices:
            hero = game.state.current_color()
            bot = Observer(hero)
            actions = game.playable_actions
            before = Fast211(hero).decide(game, actions)
            after = bot.decide(game, actions)
            if before.action_type == T.END_TURN and after.action_type == T.MARITIME_TRADE:
                hand = get_player_freqdeck(game.state, hero)
                option = draw_option(hero, hand, game.state.board, actions, bot.table)
                if not option or after != option[0]:
                    raise ValueError("Unexpected candidate")
                follow = game.copy()
                follow.execute(after)
                next_move = Fast211(hero).decide(follow, follow.playable_actions)
                pairs = [branch_wins(game, (before, after), stable_seed("last-point", row["board"], index, n),
                                     policy_cls=Fast211) for n in range(samples)]
                return dict(board=row["board"], index=index, chance=option[1], hand=hand,
                            leader=max(s.threat for s in bot.table.seats if s.color != hero),
                            next_move=next_move.action_type.name, wins=list(map(sum, zip(*pairs))))
        record = action_record_from_json(payload)
        game.execute(record.action, validate_action=False, action_record=record)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("scan", type=Path)
    parser.add_argument("--workers", type=int, default=7)
    parser.add_argument("--samples", type=int, default=2)
    parser.add_argument("--split", choices=("train", "test"), required=True)
    args = parser.parse_args()
    with args.scan.open() as stream:
        rows = [row for row in map(json.loads, stream)
                if (stable_seed(row["board"]) % 2 == 0) == (args.split == "train")]
    with ProcessPoolExecutor(args.workers) as pool:
        run = partial(trial, cache=args.cache, samples=args.samples)
        for result in pool.map(run, rows):
            if result:
                print(json.dumps(result), flush=True)
