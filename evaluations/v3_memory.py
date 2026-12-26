"""Optional local arena adapter for the tested V2 incremental observation cache."""
from .goal_auctionv22 import Candidate as Frozen
from .hexbridge.agent import Seat
from .v2memory import ObservationCache as Prefix


def hooks(policy):
    return tuple(vars(base)['observe_openhex'] for base in policy.__mro__
                 if 'observe_openhex' in vars(base))


def support(policy):
    return (isinstance(policy,type) and issubclass(policy,Frozen)
            and hooks(policy)==hooks(Frozen))


class CachedSeat(Seat):
    """Recreate each bot, preserving only an observer's validated evidence prefix."""
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self.prefix = Prefix()
        self.wrapper = None
        self.observer = None

    def decide(self,d,hero,events,**kwargs):
        policy = self.policy
        if not support(policy):
            self.prefix.clear()
            return super().decide(d,hero,events,**kwargs)
        if self.observer!=hero or self.wrapper is None or self.wrapper.__base__ is not policy:
            self.observer = hero
            prefix = self.prefix = Prefix()
            class Cached(policy):
                def observe_openhex(bot,game,events):
                    bot._observed = bot._hand_memory = prefix.observe(game,bot.color,events)
                    bot._messages = events
            self.wrapper = Cached
        self.policy = self.wrapper
        try:
            return super().decide(d,hero,events,**kwargs)
        finally:
            self.policy = policy
