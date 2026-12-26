"""Check action, target and search parity on complete archived prefixes."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from importlib import import_module
from time import perf_counter

import numpy as np
from .hexbridge.agent import Seat
from .v2stress import BASE, ROOT, read_trace
from .v3_memory import CachedSeat, support


def compare(job):
    policy,index = job
    cls = import_module('evaluations.goal_'+policy).Candidate
    if not support(cls):
        raise ValueError('Unsupported observation hooks')
    board,frames,_ = read_trace(ROOT/f'{BASE+index}.jsonl.gz')
    actors = [seat(board,'expert') for seat in (Seat,CachedSeat)]
    for seat in actors:
        seat.policy = cls
    events = []
    times = [[],[]]
    for j,frame in enumerate(frames):
        events.extend(frame['delta'])
        moves = [None,None]
        for i in ((0,1) if (index+j)%2 else (1,0)):
            start = perf_counter()
            moves[i] = actors[i].decide(frame['state'],frame['hero'],events)
            times[i].append((perf_counter()-start)*1000)
        if (moves[0]!=moves[1] or actors[0].target!=actors[1].target
                or actors[0].search_stats!=actors[1].search_stats):
            raise ValueError((policy,index,j,'inconsistent prefix'))
    return times


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('policy')
    p.add_argument('--start',type=int,default=0)
    p.add_argument('--count',type=int,default=4)
    p.add_argument('--workers',type=int,default=1)
    args=p.parse_args()
    jobs=[(args.policy,i) for i in range(args.start,args.start+args.count)]
    with ProcessPoolExecutor(args.workers) as pool:
        data = list(pool.map(compare,jobs))
    for i in (0,1):
        ms = np.concatenate([t[i] for t in data])
        print(('original','cached')[i],len(ms),round(sum(ms)/1000,3),
              np.round(np.percentile(ms,[50,95,99,100]),3))
