"""Experimental use of public forecasts. Does not change the practice defaults."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from functools import lru_cache
import json
from pathlib import Path

from catanatron.models.enums import ActionType as T
from catanatron.state_functions import get_visible_victory_points

from bots.opponent import assess, features, forecast, history_before_offer, threats
from bots.practice import Normal
from bots.trade_policy import TradeTable, trade_defense
from bots.v20_public import design
from evaluations.trade_preferences import Baseline, match, report


@dataclass(frozen=True)
class RiskTable(TradeTable):
    estimate: object = None

    def trade_risk(self, partner, gets, pays):
        risk = super().trade_risk(partner, gets, pays)
        if partner != self.turn_color:
            return risk
        # The estimate is conditional on agreement. Do not interpret it as
        # the causal benefit of this trade or add it on top of a bigger risk.
        score = self.estimate(tuple(pays) + tuple(gets))
        return max(risk, self.leader_pressure(partner) * max(0., score - .5) * 2)


class Candidate(Normal):
    # Keep both arms of the archived trade experiment on its original tactical policy.
    plan_blocks = False
    plan_road_card = False
    models = None
    trade = True
    robber = True

    def decide(self, game, playable_actions):
        s = game.state
        self.adjustment = self.estimate = None
        if (len(s.colors) == 4 and game.vps_to_win == 10 and
                max(get_visible_victory_points(s, c) for c in s.colors) >= 5):
            if self.robber and playable_actions[0].action_type == T.MOVE_ROBBER:
                self.adjustment = dict(zip(s.colors, threats(self.models, design(s))))
            if self.trade and any(a.action_type == T.ACCEPT_TRADE for a in playable_actions):
                seat = s.current_turn_index
                snapshot = design(s)
                history = history_before_offer(s.action_records, s.colors[seat])

                @lru_cache(maxsize=64)
                def score(terms):
                    detailed = features(snapshot, seat, history, terms)[1]
                    return forecast(self.models['score_history'], detailed)
                self.estimate = score
        return super().decide(game, playable_actions)

    def select_move(self, color, hand, board, actions, offered, table):
        if self.adjustment and self.pressure:
            peak = max(self.adjustment[c] for c in self.pressure)
            if peak > .1:
                self.pressure = {c: .65 * v + .35 * self.adjustment[c] / peak
                                 for c, v in self.pressure.items()}
        if self.estimate:
            table = RiskTable(**vars(table), estimate=self.estimate)
        return super().select_move(color, hand, board, actions, offered, table)


def inspect_offer(game, models):
    """Explain the current reply from this seat's observations. No game mutation."""
    state = game.state
    if not any(a.action_type == T.REJECT_TRADE for a in game.playable_actions):
        raise ValueError("Expected an open trade reply")
    if len(state.colors) != 4 or game.vps_to_win != 10:
        raise ValueError("Forecasts require four seats and a ten-point target")
    actor = state.current_turn_index
    snapshot = design(state)
    history = history_before_offer(state.action_records, state.colors[actor])
    terms = tuple(state.current_trade[:10])
    result = assess(models, snapshot, actor, history, terms)
    result["proposer"] = state.colors[actor].name

    class Probe(Normal):
        def select_move(self, color, hand, board, actions, offered, table):
            self.table = table
            return super().select_move(color, hand, board, actions, offered, table)

    player = Probe(state.current_color())
    reply = player.decide(game, game.playable_actions)
    result["reply"] = reply.action_type.name
    result["responder"] = state.current_color().name
    defense = trade_defense(state.board, player.table)
    if defense:
        def exposure(price):
            _, finish, capture = defense(tuple(price[:5]), tuple(price[5:10]))
            return dict(road_capture_gain=capture, finish_gain=finish)
        result["original"] = exposure(terms)
        if result["original"]["road_capture_gain"] > .5:
            result["warning"] = "The trade newly funds Longest Road in most compatible hand samples."
        if reply.action_type == T.COUNTER_TRADE:
            result["counter"] = exposure(reply.value)
    return result


def initialize(path, mode):
    Candidate.models = json.loads(path.read_text())
    Candidate.trade = mode != "robber"
    Candidate.robber = mode != "trade"


def pair(seed):
    return match(seed, Baseline), match(seed, Candidate)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("models", type=Path, nargs="?",
                        default=Path(__file__).with_name("opponent_models.json"))
    parser.add_argument("--save", type=Path, help="Inspect a local practice checkpoint")
    parser.add_argument("--index", default="latest", help="Action count before replying")
    parser.add_argument("--mode", choices=["both", "robber", "trade"], default="both")
    parser.add_argument("--start", type=int, default=58100000)
    parser.add_argument("--boards", type=int, default=128)
    parser.add_argument("--workers", type=int, default=5)
    args = parser.parse_args()
    if args.save:
        from browser.engine import restore
        game = restore(json.loads(args.save.read_text()), args.index)
        print(json.dumps(inspect_offer(game, json.loads(args.models.read_text())), indent=2))
        raise SystemExit
    if args.boards < 1:
        parser.error("boards must be positive")
    with ProcessPoolExecutor(args.workers, initializer=initialize, initargs=(args.models, args.mode)) as pool:
        print(json.dumps(report(list(pool.map(pair, range(args.start, args.start + args.boards))))))
