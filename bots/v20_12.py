"""Compare opening roads by how much they add to the existing network."""

from catanatron.models.enums import ActionType as T, RESOURCES

from .land_strategy import LandPlan
from .v20_negotiation import Fast211


def route_value(existing, new, sites, scores, excludes):
    """Prefer a valuable new destination and an independent second site.

    A settlement removes adjacent sites. A shared endpoint reachable in
    one more road from either starting house is only one opportunity.
    """
    reachable = (existing | new) & sites
    return max((scores[n] + .35 * max((scores[m] for m in reachable - excludes[n]), default=0.)
                for n in reachable), default=0.)


def next_sites(board, color):
    return {n for edge in board.buildable_edges(color)
            for n in edge if n in board.board_buildable_ids}


def adds_site(board, action, existing):
    trial = board.copy()
    trial.build_road(action.color, action.value)
    return bool(next_sites(trial, action.color) - existing)


def opening_road(land, actions, base, only_duplicates=False):
    board = land.board
    draft = land.draft
    existing = {n for edge in board.buildable_edges(land.color)
                for n in edge if n in draft.available and n not in land.network}
    if not existing:
        return base
    if only_duplicates:
        reachable = next_sites(board, land.color)
        if adds_site(board, base, reachable):
            return base
        alternatives = [a for a in actions if a != base and adds_site(board, a, reachable)]
        if not alternatives:
            return base
        actions = [base, *alternatives]
    scores = {n: land.site(n) for n in draft.available}

    def evaluate(action):
        new = {n for end in set(action.value) - land.network - board.buildings.keys()
               for n in board.buildable_subgraph[end] if n in draft.available
               and n not in land.network and board.get_edge_color((end, n)) is None}
        def value(sites):
            return route_value(existing, new, sites, scores, draft.excludes)
        forecast = draft.surviving_sites
        # Retain a preference for the strongest standalone route, in case
        # opponents cut off the first road before the next settlement.
        return (.7 * sum(map(value, forecast)) / len(forecast)
                + .15 * value(draft.available) + .15 * land.score(action))

    values = {a: evaluate(a) for a in actions}
    best = max(actions, key=values.get)
    return best if values[best] > values[base] + .005 else base


class Fast212(Fast211):
    LABEL = "Fast 20.12"
    only_duplicates = False

    def select_move(self, color, hand, board, actions, offered, table):
        base = super().select_move(color, hand, board, actions, offered, table)
        if (not table.initial or len(table.seats) != 4 or table.target_points != 10
                or base.action_type != T.BUILD_ROAD or len(actions) < 2):
            return base
        homes = [n for n, (owner, _) in board.buildings.items() if owner == color]
        if len(homes) != 2:
            return base
        income = {r: sum(board.map.node_production[n].get(r, 0.) for n in homes) for r in RESOURCES}
        return opening_road(LandPlan(color, hand, board, table, income), actions, base, self.only_duplicates)


class DistinctRoutes(Fast212):
    """Reroute only when the parent road opens no new site one road away."""
    LABEL = "Fast 20.12 distinct routes"
    only_duplicates = True
