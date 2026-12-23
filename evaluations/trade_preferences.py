"""Score the public preference adjustment on offers before seeing any replies."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from random import Random
import json

from catanatron import Color, Game
from catanatron.models.enums import ActionRecord, ActionType as T
from catanatron.state_functions import get_visible_victory_points
from bots.card_memory import HandMemory
from bots.practice import Normal
from bots.v20_trade import probabilities
from evaluations.v18_trades import offer_features
from evaluations.eval_trade_styles import styled_decision


class Baseline(Normal):
    # Keep both arms of the archived trade experiment on its original tactical policy.
    plan_blocks = False
    plan_road_card = False
    model_preferences = False


class PaymentRanking(Baseline):
    model_preferences = True


class BroadRanking(PaymentRanking):
    rank_by_preferences = True


def evaluate(seed):
    game = Game([Baseline(c) for c in Color], seed=seed)
    state = game.state
    memories = {c: HandMemory(game, c) for c in state.colors}
    rows, ratings, outcomes = [], [], []
    pending = {}
    while not game.winning_color():
        actor = state.current_color()
        actions = game.playable_actions
        move = state.current_player().decide(game, actions)
        if move.action_type == T.OFFER_TRADE:
            pending = {}
            terms = move.value
            if (sum(terms[:5]) == 1 and sum(terms[5:]) == 1
                    and max(get_visible_victory_points(state, c) for c in state.colors) < 8):
                memory = memories[actor]
                memory.read(game)
                others = [c for c in state.colors if c != actor]
                history = [(a.color.name, a.action_type.name,
                            list(a.value) if a.action_type == T.OFFER_TRADE else None)
                           for a in (r.action for r in state.action_records)]
                features = offer_features(history, actor.name, list(terms), [c.name for c in others])
                for c, row in zip(others, features):
                    pending[c] = row, memory.preferences[c].factor(terms[:5], terms[5:])
        elif actor in pending and any(a.action_type == T.ACCEPT_TRADE for a in actions):
            row, rating = pending.pop(actor)
            rows.append(row)
            ratings.append(rating)
            outcomes.append(int(move.action_type == T.ACCEPT_TRADE))
        game.execute(move)
    if not rows:
        return []
    return [(float(p), min(1., float(p) * rating), y)
            for p, rating, y in zip(probabilities(rows)[:, 2], ratings, outcomes)]


def match(seed, policy):
    """Change one seat, holding opponents and dice by roll index fixed."""
    focal = list(Color)[seed % 4]
    players = [policy(c) if c == focal else Baseline(c) for c in Color]
    game = Game(players, seed=seed)
    dice = Random(seed + 371)
    lineup = ("wheat_premium", "reluctant", "normal") if seed % 8 < 4 else ("normal",) * 3
    styles = dict(zip((c for c in Color if c != focal), lineup))
    offers = closed = direct = 0
    while not game.winning_color() and game.state.num_turns < 500:
        state = game.state
        player = state.current_player()
        move = styled_decision(styles.get(player.color, "normal"), player, game, game.playable_actions)
        if player.color == focal:
            offers += move.action_type == T.OFFER_TRADE
            closed += move.action_type == T.CONFIRM_TRADE
        elif state.colors[state.current_turn_index] == focal:
            direct += move.action_type == T.ACCEPT_TRADE
        record = None
        if move.action_type == T.ROLL:
            record = ActionRecord(move, (dice.randint(1, 6), dice.randint(1, 6)))
        game.execute(move, action_record=record)
    if not game.winning_color():
        raise RuntimeError(f"Unfinished game on seed {seed}")
    return dict(offers=offers, deals=closed, direct_replies=direct, wins=int(game.winning_color() == focal))


def compare(task):
    seed, policy = task
    return match(seed, Baseline), match(seed, policy)


def report(pairs):
    result = {}
    for label, games in zip(("baseline", "adjusted"), zip(*pairs)):
        result[label] = {k: sum(g[k] for g in games) for k in games[0]}
    result["gained"] = sum(b["wins"] > a["wins"] for a, b in pairs)
    result["lost"] = sum(b["wins"] < a["wins"] for a, b in pairs)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start", type=int, default=57310000)
    parser.add_argument("--boards", type=int, default=80)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--paired", action="store_true", help="Play matched games instead of scoring replies")
    parser.add_argument("--broad", action="store_true", help="Also rank the initial offers in paired play")
    args = parser.parse_args()
    if args.broad and not args.paired:
        parser.error("--broad requires --paired")
    if args.boards <= 0:
        parser.error("boards must be positive")
    with ProcessPoolExecutor(args.workers) as pool:
        seeds = range(args.start, args.start + args.boards)
        if args.paired:
            policy = BroadRanking if args.broad else PaymentRanking
            print(json.dumps(report(list(pool.map(compare, ((s, policy) for s in seeds))))))
            raise SystemExit
        games = list(pool.map(evaluate, seeds))
    replies = [r for game in games for r in game]
    if not replies:
        parser.error("No eligible replies")
    def loss(rows, i):
        return sum((r[i] - r[2]) ** 2 for r in rows)
    print(json.dumps(dict(boards=len(games), replies=len(replies),
                          baseline_brier=loss(replies, 0) / len(replies),
                          adjusted_brier=loss(replies, 1) / len(replies),
                          improved=sum(loss(g, 1) < loss(g, 0) for g in games),
                          worsened=sum(loss(g, 1) > loss(g, 0) for g in games))))
