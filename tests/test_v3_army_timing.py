from unittest import SkipTest, TestCase

try:
    from evaluations import v3_army_timing as study
except ModuleNotFoundError as exc:
    if exc.name not in ('openhex','numpy'):
        raise
    raise SkipTest(str(exc)) from exc


def replay(rounds):
    order = ['red','blue','white','orange']
    events = []
    for index,moves in enumerate(rounds):
        for move in moves:
            events.append(dict(type=move,player='red'))
        if index==len(rounds)-1:
            events.append(dict(type='gameWon',player='red'))
        else:
            events.extend(dict(type='turnEnded',player=c) for c in order)
    return dict(gameId='test',turnOrder=order,events=events)


BUY,PLAY,CLAIM = 'devCardBought','knightPlayed','largestArmyAwarded'


class ArmyTimingTests(TestCase):
    def test_no_card_identity_and_post_claim_censoring(self):
        d = replay([[BUY],[BUY,PLAY],[PLAY,BUY],[PLAY,CLAIM,BUY]])
        turns = study.public_turns(d)[::4]
        self.assertEqual([t.state for t in turns], ['quiet','quiet','close','close'])
        self.assertEqual([t.later for t in turns], ['knight','knight','award','ended'])
        self.assertEqual(study.totals(turns)['after_claim'],1)
        for e in d['events']:
            if e['type']==BUY:
                e['card']='victoryPoint'
        self.assertEqual(study.public_turns(d)[::4],turns)

    def test_ambiguous_unplayed_and_other_reveals(self):
        d = replay([[BUY],[],[BUY],[PLAY],[PLAY],[BUY,BUY],[PLAY]])
        turns = study.public_turns(d)[::4]
        self.assertEqual(study.totals(turns)['next_turn'],dict(unknown=1,mixed=3))
        d = replay([[BUY],['monopolyPlayed']])
        self.assertEqual(study.public_turns(d)[0].later,'other')

    def test_illegal_play_or_false_award(self):
        for d in (replay([[BUY,PLAY]]),replay([[BUY],[PLAY,CLAIM]])):
            with self.assertRaises(ValueError):
                study.public_turns(d)

    def test_owner_separate_and_exact_trailing_threshold(self):
        k = dict(a=4,b=3,c=2,d=1)
        self.assertEqual([study.race(k,'a',x) for x in k],['owner','close','two','far'])

    def test_match_excludes_same_game_and_scarce_donors(self):
        def turn(game,kind,buys,hand=0,n=13):
            return study.Turn(game,'red',n,kind,3,hand,buys)
        rows = [turn('a','far',1),turn('a','close',2),turn('b','close',0),
                turn('c','close',1,1),turn('d','close',1,n=14)]
        self.assertEqual(study.contrast(rows)['close'],.5)
        self.assertEqual(study.contrast(rows,True)['close'],0)
        self.assertEqual(study.contrast(rows,True,2)['turns'],0)
