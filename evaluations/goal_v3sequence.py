"""Use the development deck differently on the first two buys and the last point."""
from time import monotonic
from catanatron import state_functions as sf
from catanatron.models.enums import ActionType as T

from .goal_v3draw import Candidate as Finish
from .goal_v3expand import expand


class Candidate(Finish):
    LABEL='Auction V3 development sequence'

    def decide(self,game,playable_actions):
        move=super().decide(game,playable_actions)
        state=game.state
        if (move.action_type==T.BUY_DEVELOPMENT_CARD and game.vps_to_win==10
                and len(state.colors)==4 and sf.get_visible_victory_points(state,self.color)==2):
            number=1+sf.get_dev_cards_in_hand(state,self.color)+sf.get_played_dev_cards(state,self.color)
            if number in (1,2):
                change=expand(state,self.color,playable_actions,monotonic()+.04,number)
                if change:
                    return change.action
        return move
