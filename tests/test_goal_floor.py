from unittest import TestCase
from catanatron import Game,Color
from bots.practice import Normal
from evaluations.goal_floor import profile,fragile,alternative,Access


class DraftFloor(TestCase):
    def test_weak_pairs_can_improve_without_losing_access(self):
        s=Game([Normal(c) for c in Color],seed=102).state
        draft=Access(s,s.colors[-1])
        pairs=[(i,j) for i in draft.legal for j in draft.legal-draft.exclude[i]]
        weak=min(pairs,key=lambda p:profile(draft,*p))
        choice=alternative(draft,*weak)
        self.assertFalse(fragile(*profile(draft,*choice)))
        self.assertNotIn(choice[1],draft.exclude[choice[0]])
        draft.homes=[choice[0]]
        self.assertEqual(alternative(draft,*choice),choice)

    def test_return_pick_keeps_first_settlement(self):
        s=Game([Normal(c) for c in Color],seed=1104).state
        draft=Access(s,s.colors[-1])
        draft.homes=[1]
        b=next(iter(draft.legal-draft.exclude[1]))
        self.assertEqual(alternative(draft,1,b)[0],1)
