"""V22 candidates. Normal and Expert in the published engine stay independent."""

from time import monotonic

from catanatron.models.enums import ActionType as T
from catanatron.state_functions import (
    get_actual_victory_points,
    get_visible_victory_points,
)

from .endgame import RoadGuard
from .practice import Normal
from .v20 import followup, search, select
from .v21 import V21, Journal, profile, sampler
from .v22_economy import negotiate, opening
from .v22_paths import Planner
from .v22_responses import STYLES, predicted_styles, respond
from .v22_tactics import (
    BUILDS,
    alternative_builds,
    exposure,
    finish,
    first_fork,
    visible_gain,
)
from .v22_value import probabilities


class Reference(RoadGuard, Normal):
    """Same composition as offline Normal. No browser dependencies."""


def leaf(game, hero):
    return 20 * probabilities(game, hero)[hero] - 10


def responses(hero, styles):
    """Use a consistent rival personality in all branches of one sampled world."""

    def step(game, tree, path, rng):
        state = game.state
        if not isinstance(state.current_player(), Reference):
            state.players = [Reference(c) for c in state.colors]
            for p in state.players:
                predicted = styles.get(p.color)
                if predicted not in STYLES:
                    predicted = rng.choice(STYLES)
                p.style = predicted if rng.random() < 0.65 else "normal"
        player = state.current_player()
        if len(game.playable_actions) == 1 and not state.is_resolving_trade:
            return game.playable_actions[0]
        # Keep full negotiation, robber and tactical play. On ordinary turns
        # below six points use the lightweight rollout for unopposed builds
        # and passes. Specialist choices still run when their move is possible.
        if (
            not state.is_resolving_trade
            and get_actual_victory_points(state, player.color) < 6
        ):
            kinds = {a.action_type for a in game.playable_actions}
            special = player.color != hero and (
                (player.style == "development" and T.BUY_DEVELOPMENT_CARD in kinds)
                or (player.style == "road" and T.BUILD_ROAD in kinds)
            )
            if (
                not special
                and T.END_TURN in kinds
                and T.MARITIME_TRADE not in kinds
                and not any(t.name.startswith("PLAY_") for t in kinds)
            ):
                return followup(game, None, path)
        if player.color == hero:
            return finish(game, game.playable_actions) or player.decide(
                game, game.playable_actions
            )
        return respond(player.style, player, game, game.playable_actions)

    return step


def strategic_moves(game, actions, base, plan):
    """Only consider genuine choices, without breaking a multi-payment finish."""
    s = game.state
    color = base.color
    if base.action_type == T.PLAY_KNIGHT_CARD:
        tile = s.board.map.land_tiles[s.board.robber_coordinate]
        if any(
            s.board.buildings.get(n, (None,))[0] == color for n in tile.nodes.values()
        ):
            return [base]
        roll = next((a for a in actions if a.action_type == T.ROLL), None)
        if roll:
            return [base, roll]
    if not any(a.action_type == T.END_TURN for a in actions) or not first_fork(
        s, color
    ):
        return [base]
    if base.action_type not in BUILDS | {T.END_TURN, T.OFFER_TRADE, T.PLAY_KNIGHT_CARD}:
        return [base]
    choices = alternative_builds(game, actions, base)
    if plan.paths:
        route = plan.paths[0]
        for kind, targets in (
            (T.BUILD_ROAD, route.edges),
            (T.BUILD_SETTLEMENT, route.sites),
        ):
            step = next(
                (a for a in actions if a.action_type == kind and a.value in targets),
                None,
            )
            if step and step != base and step not in choices:
                choices.append(step)
    # Compare delaying an exposed award with claiming now. Keep both options
    # available when the swing creates a lead but does not end the game.
    if (visible_gain(game, base) >= 2 and exposure(game, base)) or (
        base.action_type == T.OFFER_TRADE and get_visible_victory_points(s, color) >= 7
    ):
        choices.append(next(a for a in actions if a.action_type == T.END_TURN))
    return [base, *choices]


def prefer(game, base, choices, plan):
    """Do not sacrifice an earned point for a speculative plan in fast play."""
    if len(choices) < 2 or base.action_type not in BUILDS or not plan.paths:
        return base
    if visible_gain(game, base) >= 2 or plan.turns == 0:
        return base
    best = base
    threshold = plan.bonus(base) + 0.10
    for a in choices[1:]:
        if a.action_type not in BUILDS or plan.bonus(a) <= threshold:
            continue
        if (
            base.action_type in (T.BUILD_SETTLEMENT, T.BUILD_CITY)
            and a.action_type != base.action_type
        ):
            continue
        if a.action_type == base.action_type == T.BUILD_SETTLEMENT:
            rates = game.state.board.map.node_production
            if sum(rates[a.value].values()) + 0.05 < sum(rates[base.value].values()):
                continue
        if (
            base.action_type == T.BUY_DEVELOPMENT_CARD
            and a.action_type == T.BUILD_ROAD
            and not plan.paths[0].road
        ):
            continue
        best = a
        threshold = plan.bonus(a)
    return best


def robust_choice(samples, margin=0.20):
    """Require the preferred move to survive dropping its luckiest world."""
    best = select(samples, margin)
    if not best or len(samples[best]) < 3:
        return 0
    row = sorted(samples[best])[:-1]
    return best if select([[0.0] * len(row), row], margin) else 0


class V22(Reference):
    LABEL = "V22 experimental"
    draft = True
    economy = True
    strategy = True
    disruption = True
    budget = 0.0
    worlds = 8
    rounds = 3

    def select_move(self, color, hand, board, actions, offered, table):
        self._public_table = table
        if self._threats and self.pressure:
            peak = max(self._threats[c] for c in self.pressure)
            self.pressure = {
                c: 0.65 * v + 0.35 * (self._threats[c] / peak) ** 0.5
                for c, v in self.pressure.items()
            }
        return super().select_move(color, hand, board, actions, offered, table)

    def decide(self, game, playable_actions):
        start = monotonic()
        self.last_search = None
        self.last_plan = None
        self._public_table = None
        self._threats = None
        s = game.state
        if len(s.colors) != 4 or game.vps_to_win != 10:
            return super().decide(game, playable_actions)
        if win := finish(game, playable_actions):
            return win
        if (
            self.disruption
            and playable_actions[0].action_type == T.MOVE_ROBBER
            and max(get_visible_victory_points(s, c) for c in s.colors) >= 4
        ):
            self._threats = probabilities(game, self.color)
        base = super().decide(game, playable_actions)
        if s.is_initial_build_phase:
            return opening(game, playable_actions, base) if self.draft else base
        pricing = self.economy and base.action_type in (T.ACCEPT_TRADE, T.OFFER_TRADE)
        strategic = (
            self.strategy
            and not s.is_resolving_trade
            and base.action_type
            in BUILDS | {T.END_TURN, T.OFFER_TRADE, T.PLAY_KNIGHT_CARD}
            and (base.action_type == T.PLAY_KNIGHT_CARD or first_fork(s, self.color))
        )
        if not (pricing or strategic):
            return base
        if not hasattr(self, "planner"):
            self.planner = Planner()
        plan = self.last_plan = self.planner.update(game, self.color)
        if pricing:
            base = negotiate(game, playable_actions, base, plan.style)
        if not strategic:
            return base
        choices = strategic_moves(game, playable_actions, base, plan)
        pick = prefer(game, base, choices, plan)
        if not self.budget or len(choices) < 2 or plan.turns == 0:
            return pick
        if (
            max(get_visible_victory_points(s, c) for c in s.colors) < 4
            and get_actual_victory_points(s, self.color) < 4
        ):
            return pick
        deadline = start + self.budget
        if not hasattr(self, "journal") or not self.journal.matches(game):
            self.journal = Journal(game)
        self.journal.update(s.action_records)
        profiles = {}
        table = self._public_table
        if table:
            profiles = {
                seat.color: profile(
                    self.journal.seats[seat.color], s.board, seat, table
                )
                for seat in table.seats
                if seat.color != self.color
            }
        prior = {a: plan.bonus(a) - exposure(game, a) for a in choices}
        alternatives = sorted(
            (a for a in choices if a != pick), key=prior.get, reverse=True
        )
        wait = next(
            (a for a in alternatives if a.action_type in (T.END_TURN, T.ROLL)), None
        )
        if wait and wait not in alternatives[:2]:
            alternatives[1] = wait
        moves = [pick, *alternatives[:2]]
        estimates = search(
            game,
            [(a, None) for a in moves],
            self.worlds,
            self.rounds,
            deadline,
            evaluator=leaf,
            rollout=responses(self.color, predicted_styles(self.journal, game)),
            sample=sampler(profiles),
        )
        adjusted = [
            [d + prior[a] - prior[pick] for d in row]
            for a, row in zip(moves, estimates)
        ]
        best = robust_choice(adjusted)
        self.last_search = (len(estimates[0]), best)
        return moves[best]


class V22Expert(V22):
    LABEL = "V22 Expert experimental"
    budget = 1.5


class V22Defense(V22, V21):
    """Layer V21's public award, trade and rival-intent checks under V22."""

    LABEL = "V22 defense experimental"
