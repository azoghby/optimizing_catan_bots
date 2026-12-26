"""One chance to save the first development recipe for self-funded opening growth."""
from collections import Counter
from time import monotonic

from catanatron import state_functions as sf
from catanatron.models.enums import ActionType as T

from bots.endgame import rates
from bots.land_strategy import DEVELOPMENT
from .goal_v3expand import Choice, Frozen, funded, production, projects, score, targets
from .goal_v3patient import threat
from .hexbridge.position import bundle
from .hexbridge.replay import BUILD_COSTS


def first_chance(events, name, hand, limit=7):
    """Release forever after any eligible-sized draw recipe survived our turn."""
    cards = Counter()
    homes = rolls = ends = 0
    for e in events:
        kind, who = e['type'], e.get('player')
        if who == name:
            if kind == 'setupSettlementPlaced':
                homes += 1
            elif kind == 'diceRolled':
                rolls += 1
            elif kind == 'turnEnded':
                if sum(cards.values()) < limit and all(h >= n for h,n in zip(bundle(cards), DEVELOPMENT)):
                    return False
                ends += 1
            elif kind in ('devCardBought', 'cityBuilt', 'settlementBuilt'):
                return False
            elif kind in BUILD_COSTS:
                cards.subtract(BUILD_COSTS[kind])
            elif kind == 'setupResourcesGranted':
                cards.update(e['resources'])
            elif kind == 'resourcesDiscarded':
                cards.subtract(e['resources'])
            elif kind in ('bankTradeExecuted','tradeExecuted'):
                cards.subtract(e['offering'])
                cards.update(e['requesting'])
        if kind == 'tradeExecuted' and e['partner'] == name:
            cards.subtract(e['requesting'])
            cards.update(e['offering'])
        elif kind == 'resourcesProduced':
            cards.update(e['production'].get(name,{}))
        elif kind == 'monopolyPlayed':
            cards[e['resource']] -= e.get('collected',{}).get(name,0)
        elif kind == 'resourceStolen' and name in (who,e['target']):
            if not e.get('resource'):
                return False
            cards[e['resource']] += 1 if who == name else -1
        if any(v < 0 for v in cards.values()):
            return False
    return homes == 2 and 1 <= rolls <= 4 and ends == rolls-1 and bundle(cards) == tuple(hand)


def pause(s, hero, actions, events, deadline):
    if (s.is_initial_build_phase or s.current_color() != hero or s.colors[s.current_turn_index] != hero
            or not sf.player_has_rolled(s, hero) or sf.get_visible_victory_points(s,hero) != 2
            or sf.get_dev_cards_in_hand(s,hero) or sf.get_played_dev_cards(s,hero)
            or threat(s,hero) or monotonic() >= deadline):
        return
    end = next((a for a in actions if a.action_type == T.END_TURN), None)
    if not end or not any(a.action_type == T.BUY_DEVELOPMENT_CARD for a in actions):
        return
    hand = tuple(sf.get_player_freqdeck(s,hero))
    bank = tuple(s.resource_freqdeck)
    prices = rates(s.board,hero)
    if (sum(hand) >= s.discard_limit or not first_chance(events, hero.name.lower(), hand, s.discard_limit)
            or any(c != DEVELOPMENT and funded(hand,bank,prices,c) for c in projects(s,hero))):
        return
    best = {}
    for t in sorted(targets(s,hero), key=lambda x: -x.pips*x.safety):
        best.setdefault(t.cost,t)
    if not best:
        return
    law = production(s.board,hero)
    args = s.discard_limit, prices, tuple(best.values()), deadline, 0.
    save = score(law, hand, bank, *args)
    if save is None or save < 1.5:
        return
    left = tuple(h-d for h,d in zip(hand,DEVELOPMENT))
    stock = tuple(b+d for b,d in zip(bank,DEVELOPMENT))
    draw = score(law, left, stock, *args)
    if draw is not None and save-draw >= 1.5 and monotonic() < deadline:
        return Choice(end,None,save,draw)


class Candidate(Frozen):
    LABEL = 'Auction V3 first funded opening draw'

    def decide(self, game, playable_actions):
        move = super().decide(game, playable_actions)
        if (game.vps_to_win == 10 and len(game.state.colors) == 4
                and move.action_type == T.BUY_DEVELOPMENT_CARD):
            change = pause(game.state,self.color,playable_actions,
                           getattr(self,'_messages',None) or (),monotonic()+.04)
            if change:
                return change.action
        return move
