from unittest import TestCase
from unittest.mock import patch
from catanatron import Color,Game
from catanatron.models.player import Player
import numpy as np
from evaluations import goal_v3snake as s, v3_pick as p


class PickTests(TestCase):
    def test_logit_and_symmetric_fit(self):
        x=np.eye(len(p.KEYS))[:2]
        self.assertTrue(np.isfinite(p.logprobs(np.array([1000.,-1000.]))).all())
        np.testing.assert_allclose(p.fit([(x,0,None),(x,1,None)]),0.)
        w=p.fit([(x,0,None)])
        self.assertGreater(w[0],w[1])
        self.assertAlmostEqual(np.exp(p.logprobs(x@w)).sum(),1.)

    def test_deterministic_public_draft_and_fallback(self):
        game=Game([Player(c) for c in Color],seed=173)
        for i in range(16):
            hero=game.state.current_color()
            acts=game.playable_actions
            orig=s.Champion(hero).decide(game,acts)
            choice=s.Candidate(hero).decide(game,acts)
            self.assertIn(choice,acts)
            if i in (0,2,4):
                with patch.object(s,'monotonic',side_effect=[0.,2.]):
                    self.assertEqual(s.Candidate(hero).decide(game,acts),orig)
                game.state.development_listdeck.reverse()
                self.assertEqual(s.Candidate(hero).decide(game,acts),choice)
            else:
                self.assertEqual(choice,orig)
            game.execute(choice)

    def test_column_draws_follow_physical_locations(self):
        from types import SimpleNamespace
        g=Game([Player(c) for c in Color],seed=78)
        tiles=list(g.state.board.map.land_tiles.values())
        old=s.physical_columns(tiles)
        new=s.physical_columns([SimpleNamespace(id=t.id,nodes={r:(n+1)%54
                                for r,n in reversed(list(t.nodes.items()))}) for t in reversed(tiles)])
        self.assertEqual(old,new[1:]+new[:1])
        self.assertEqual(old,list(range(54)))

    def test_replies_choose_only_remaining_nodes(self):
        g=Game([Player(c) for c in Color],seed=78)
        state=g.state
        hero=state.current_color()
        draft=s.LearnedDraft(state.board,hero,state.players)
        node=min(draft.available)
        surviving=draft.return_options(node)
        self.assertEqual(len(surviving),14)
        self.assertTrue(all(n in draft.available-draft.excludes[node] for n,_ in surviving))
        self.assertEqual(surviving,draft.return_options(node))
