"""Experiment: defend a road lead against concealed same-turn finishes."""

from dataclasses import replace
from math import comb

from catanatron.models.enums import ActionType as T

from bots.endgame import capture_distance, roll_risk
from bots.practice import Expert
from bots.v20_5 import PlanningBoard


def road_win_weights(seat, table):
    """Mass of paid-road and free-road threats in disjoint hidden hands.

    We act now, so all cards already held by a rival will be playable on
    their next turn. A Knight that takes Army can accompany paid roads only.
    If Army alone wins, extending our road cannot prevent the victory.
    """
    gap = table.target_points - seat.points
    if seat.has_road or gap <= 0 or gap > seat.dev_count + 3:
        return 0., 0.
    if not seat.dev_count:
        return float(gap <= 2), 0.
    if not table.unseen_development:
        return 0., 0.
    knights, vp, roads, *other = table.unseen_development
    army_target = max([3] + [s.knights + 1 for s in table.seats if s.has_army])
    takes_army = not seat.has_army and seat.knights + 1 >= army_target
    paid = free = mass = 0.
    for points in range(min(gap - 1, seat.dev_count, vp) + 1):
        need = gap - points
        for road_cards in range(min(roads, seat.dev_count - points) + 1):
            left = seat.dev_count - points - road_cards
            base = comb(vp, points) * comb(roads, road_cards)
            no_knight = comb(sum(other), left)
            with_knight = (comb(knights + sum(other), left) - no_knight) * seat.knight_odds
            for can_take, count in ((False, no_knight), (takes_army, with_knight)):
                weight = base * count
                mass += weight
                if need <= 2 and not can_take:
                    if road_cards:
                        free += weight
                    else:
                        paid += weight
                elif 2 < need <= 4 and can_take:
                    paid += weight
    return (paid / mass, free / mass) if mass else (0., 0.)


def extension(board, hero, actions, table, samples):
    """One-roll estimate of finishes stopped by adding one to the road record."""
    edges = [a for a in actions if a.action_type == T.BUILD_ROAD]
    if not edges or board.road_color != hero or table.free_roads or not table.bank:
        return None
    after = tuple(n + int(i < 2) for i, n in enumerate(table.bank))
    danger = []
    for rival in table.seats:
        if rival.color == hero:
            continue
        paid, free = road_win_weights(rival, table)
        if paid + free < .07:
            continue
        distance = capture_distance(board, rival.color, 3)
        if not distance:
            continue
        if not rival.hand_size:
            rival = replace(rival, hand_worlds=((0,) * 5,))
        elif not rival.hand_worlds:
            rival = replace(rival, hand_worlds=samples.get(rival.color, ()))
        # The old guard assumes the rival must pay for every road. If a
        # card supplies two roads, a one-road attack survives our extension.
        prevented = 0.
        if paid:
            prevented += paid * roll_risk(board, rival, table, distance, extra_bank=after)
        if free and distance >= 2:
            prevented += free * roll_risk(board, rival, table, distance - 2, extra_bank=after)
        if prevented >= .07:
            danger.append((rival.color, distance))
    if not danger:
        return None

    # A branch or a shortcut can jump past the new record. Verify the
    # attacker cannot still win in the same number of placements.
    legal = []
    for move in edges:
        trial = board.copy()
        trial.build_road(hero, move.value)
        if trial.road_length > board.road_length:
            legal.append((trial, move))
    for trial, move in sorted(legal, key=lambda item: -item[0].road_length):
        if any(capture_distance(trial, color, n) is None for color, n in danger):
            return move
    return None


class Candidate(Expert):
    """Only replace Expert's final pass with a directly affordable defense."""

    def select_move(self, color, hand, board, actions, offered, table):
        if board.road_color == color and any(a.action_type == T.END_TURN for a in actions):
            self._race_context = tuple(hand), table
        return super().select_move(color, hand, board, actions, offered, table)

    def decide(self, game, playable_actions):
        self._race_context = None
        move = super().decide(game, playable_actions)
        context, self._race_context = self._race_context, None
        if move.action_type != T.END_TURN or not context:
            return move
        hand, table = context
        if not any(a.action_type == T.BUILD_ROAD for a in playable_actions):
            return move
        memory = getattr(self, "_hand_memory", None)
        hands = {}
        if memory and memory.matches(game):
            sizes = {s.color: s.hand_size for s in table.seats}
            hands = memory.posterior(hand, sizes, True)[2]
        board = PlanningBoard.snapshot(game.state.board)
        return extension(board, self.color, playable_actions, table, hands) or move
