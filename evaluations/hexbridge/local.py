"""Exercise the API adapter against the official four-player OpenHex engine."""

import argparse
import json
from collections import Counter
from random import Random
from time import perf_counter

from openhex import (
    GameConfig,
    GameState,
    OpenHexEngine,
    PlayerColor,
    generate_standard_board,
    to_json,
)
from openhex.json_codec import (
    _action_from_json,
    convert_event_field_names,
    convert_state_field_names,
    normalize_action_fields,
    strip_static_board,
)
from services.hidden_info import filter_event_for_player, filter_state_for_player

from .agent import Seat, eligible
from .traffic import activity


def run(seed, mode, seat, *, hero_policy=None, rival_policy=None, matched=False,
        initial=None, prefix=(), action_limit=2500):
    engine = OpenHexEngine(Random(seed))
    # In confirmation trials, changing how often a policy buys or steals
    # must not replace all subsequent dice. Only the server simulator sees RNGs.
    streams = {
        "rollDice": Random(f"dice-{seed}"),
        "buyDevCard": Random(f"deck-{seed}"),
        "stealFromPlayer": Random(f"theft-{seed}"),
    }
    fallback = Random(f"other-{seed}")
    state = initial if initial is not None else GameState.new_game(
        GameConfig(), generate_standard_board(seed), list(PlayerColor)
    )
    board = convert_state_field_names(to_json(state))["board"]
    hero = state.turn_order[seat].value
    agents = {
        c.value: Seat(board, mode if c.value == hero else "normal")
        for c in state.turn_order
    }
    for i, (c, agent) in enumerate(agents.items()):
        rival = rival_policy[i] if isinstance(rival_policy, tuple) else rival_policy
        policy = hero_policy if c == hero else rival
        if policy is not None:
            agent.policy = policy
    logs = {c: [] for c in agents}
    kinds = Counter()
    slowest = 0
    hero_ms = []
    hero_moves = Counter()
    for step in range(action_limit):
        public = to_json(state)
        names = sorted(agents, key=lambda c: c == public["currentPlayer"])
        name = next(c for c in names if eligible(public, c))
        view = convert_state_field_names(
            strip_static_board(filter_state_for_player(public, name))
        )
        start = perf_counter()
        if step < len(prefix):
            player, move = prefix[step]
            if not state.is_setup_phase or player != name:
                raise ValueError("Only chronological opening placements may be fixed")
        else:
            move = agents[name].decide(view, name, logs[name])
        elapsed = perf_counter() - start
        slowest = max(slowest, elapsed)
        if name == hero:
            hero_ms.append(round(elapsed * 1000, 2))
            hero_moves[move["type"]] += 1
        if matched:
            engine.rng = streams.get(move["type"],fallback)
        action = _action_from_json(dict(normalize_action_fields(move), player=name))
        result = engine.execute_action(state, action)
        if not result.success:
            raise ValueError((seed, step, name, move, result.error))
        kinds[move["type"]] += 1
        state = result.state
        for e in result.events:
            for c in agents:
                logs[c].append(
                    convert_event_field_names(filter_event_for_player(to_json(e), c))
                )
        if state.winner:
            return {
                "seed": seed,
                "seat": seat,
                "mode": mode,
                "hero": hero,
                "winner": state.winner.value,
                "turns": state.turn_number,
                "actions": step + 1,
                "max_seconds": round(slowest, 3),
                "counts": kinds,
                "market": activity(logs[hero], agents),
                "hero_moves": hero_moves,
                "search": agents[hero].search_stats,
                "hero_max_ms": max(hero_ms),
                "hero_p95_ms": sorted(hero_ms)[int(.95 * (len(hero_ms)-1))],
                "matched": matched,
            }
    raise RuntimeError((seed, "action limit", kinds))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--seed", type=int, default=8001)
    p.add_argument("--games", type=int, default=1)
    p.add_argument("--mode", choices=["normal", "expert"], default="normal")
    args = p.parse_args()
    for i in range(args.games):
        print(json.dumps(run(args.seed + i, args.mode, i % 4)), flush=True)
