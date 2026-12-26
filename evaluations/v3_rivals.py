"""Opt-in anonymous challenge field. Run python -m evaluations.v3_rivals for the archive audit."""
from collections import Counter
from itertools import permutations
import json
from pathlib import Path

from catanatron.game import is_valid_action
from catanatron.models.enums import Action, ActionType as T
from catanatron.state_functions import get_player_freqdeck, get_visible_victory_points

from bots.v23 import exchange
from .goal_auctionv22 import Candidate as Champion
from .goal_opposition import Rival, bundles, history, valuation


def counter_terms(hand, offer, requested, substitutions):
    """One-for-one quotes only. Retain a proved payment from the original."""
    if sum(offer) != 1 or sum(requested) not in (1, 2):
        return
    for payment in bundles(hand, 1):
        if any(a and b for a, b in zip(payment, offer)) or payment == requested:
            continue
        matches = all(n <= m for n, m in zip(payment, requested))
        if matches or (substitutions and sum(requested) == 1 and
                       all(n < h for n, h in zip(payment, hand) if n)):
            yield offer + payment


class Busy(Rival):
    """Frequent proposals, but counters preserve the offered payment."""
    limit = 8
    margin = .055
    substitutions = True

    def style(self, state):
        return 0

    @staticmethod
    def rank(state, hero, choices):
        # Prefer liquid prices in a near tie without excluding premium asks.
        return max(choices, key=lambda x: (x[0] + .20 * (sum(x[1][:5]) == sum(x[1][5:])), x[1]))[1]

    def decide(self, game, playable_actions):
        reject = next((m for m in playable_actions if m.action_type == T.REJECT_TRADE), None)
        if reject is None or any(m.action_type == T.CANCEL_TRADE for m in playable_actions):
            return super().decide(game, playable_actions)
        state = game.state
        actor = state.colors[state.current_turn_index]
        hand = tuple(get_player_freqdeck(state, self.color))
        value = valuation(state, self.color)
        before = value(hand)
        threat = max(0, get_visible_victory_points(state, actor) - 6)
        floor = self.margin + .15 * threat
        offer, requested = tuple(state.current_trade[:5]), tuple(state.current_trade[5:10])
        accept = next((m for m in playable_actions if m.action_type == T.ACCEPT_TRADE), None)
        if accept is not None:
            gain = value(exchange(hand, requested, offer)) - before
            if gain > floor + .15 * max(0, sum(requested) - sum(offer)):
                return accept
        seen = history(state, self.color, T.COUNTER_TRADE)
        best, threshold = reject, floor + .08
        for terms in counter_terms(hand, offer, requested, self.substitutions):
            move = Action(self.color, T.COUNTER_TRADE, terms)
            if terms in seen or not is_valid_action(playable_actions, state, move):
                continue
            gain = value(exchange(hand, terms[5:], terms[:5])) - before
            if gain > threshold:
                threshold, best = gain, move
        return best


class Guarded(Busy):
    """One original at most. Decline thin gains and unrelated substitutions."""
    limit = 1
    margin = .28
    substitutions = False

    def style(self, state):
        return 1


ORDERS = tuple(permutations((Busy, Guarded, Champion)))


def field_for(seed, seat):
    """One of each opponent. Six adjacent four-seat blocks exhaust all orders."""
    if type(seat) is not int or not 0 <= seat < 4 or type(seed) is not int:
        raise ValueError('Integer seed and four-player seat required')
    rivals = list(ORDERS[(seed // 4) % len(ORDERS)])
    rivals.insert(seat, None)
    return tuple(rivals)


def public():
    """Pooled profiles from all eligible seats. No names or outcomes used."""
    import numpy as np
    from .goal_v3reply import turns, responses

    profiles, conversions = [], Counter()
    for path in sorted(Path('.local/v3/elite').glob('*.json')):
        if len(path.stem) != 16:
            continue
        doc = json.loads(path.read_text())
        if (doc['status'] != 'completed' or len(doc['players']) != 4 or
                any(e['type'] == 'playerLeft' for e in doc['events'])):
            continue
        seats = {seat: Counter() for seat in doc['turnOrder']}
        for turn in turns(doc['events']):
            for e in turn:
                if e['type'] == 'diceRolled':
                    seats[e['player']]['rolls'] += 1
                if e['type'] == 'tradeProposed' and e.get('counterTo') is None:
                    seats[e['player']]['offers'] += 1
            for r in responses(turn, seats):
                seats[r.supplier][r.action] += 1
                if r.action == 'counter' and r.closed is not None:
                    held = sum(r.original[:5]) == sum(r.quote[:5]) == 1 and r.original[:5] == r.quote[5:]
                    conversions[held, r.closed] += 1
        for s in seats.values():
            replies = s['reject'] + s['accept'] + s['counter']
            if s['rolls'] and replies:
                profiles.append((s['offers']/s['rolls'], s['reject']/replies))
    if not profiles:
        raise ValueError('Missing public archive')
    print('seat-games', len(profiles), 'offers/roll, rejection fraction p25/50/75/90',
          np.percentile(profiles, [25, 50, 75, 90], axis=0), 'held payment, closed', conversions)


def prompts(count=40):
    """Up to five initial bids, repeat bids and incoming prompts each per board."""
    from .hexbridge.agent import Seat
    from .v2stress import BASE, ROOT, read_trace

    counts = Counter()
    for i in range(count):
        board, frames, _ = read_trace(ROOT / f'{BASE+i}.jsonl.gz')
        agents = {role: Seat(board) for role in (Busy, Guarded)}
        for role, agent in agents.items():
            agent.policy = role
        taken = Counter()
        events = []
        for frame in frames:
            events.extend(frame['delta'])
            state, hero = frame['state'], frame['hero']
            ref = frame['results']['sites']['move']
            if state['turnNumber'] < 10:
                continue
            if state['trades'] and hero != state['currentPlayer']:
                kind = 'reply'
            elif (not state['trades'] and hero == state['currentPlayer']
                  and ref['type'] == 'proposeTrade'):
                kind = 'opening' if not taken[state['turnNumber']] else 'retry'
                taken[state['turnNumber']] += 1
            else:
                continue
            if taken[kind] >= 5:
                continue
            taken[kind] += 1
            for role, agent in agents.items():
                action = agent.decide(state, hero, events)
                answer = action['type']
                if answer == 'proposeTrade' and action.get('counterTo') is not None:
                    answer = 'counter'
                    parent = next(t for t in state['trades'] if t['tradeId'] == action['counterTo'])
                    if parent['offering'] != action['requesting'] or sum(action['offering'].values()) != 1:
                        raise ValueError('Counter changed proved payment')
                counts[kind, role.__name__, answer] += 1
    print('filtered prompts', counts)


if __name__ == '__main__':
    public()
    prompts()
