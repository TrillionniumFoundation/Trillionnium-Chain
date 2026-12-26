"""Finite legal-state model. No SQLite, sockets, private material or service data."""
import json
from itertools import product


def invariant(condition):
    if not condition:
        raise ValueError('legal-state transition failed')


def canonical(phase):
    h,q = divmod(phase,2)
    return (2,)*max(0,h-16)+(1,)*min(16,h)+(0,)*q


def rebuild(rows):
    return (sum(v in (1,2) for v in rows), rows.count(0))


def step(rows,counts):
    h,q = counts
    if q==0:
        reference = rows+(0,)
        updated = rows+(0,)
        maintained = (h,1)
    else:
        invariant(rows[-1]==0)
        reference = tuple(2 if i<=h+1-16 and v==1 else v
                          for i,v in enumerate(rows[:-1]+(1,),1))
        updated = list(rows)
        updated[-1] = 1
        if h+1>16:
            idx = h+1-16-1
            invariant(updated[idx]==1)
            updated[idx] = 2
        updated = tuple(updated)
        maintained = (h+1,0)
    invariant(reference==updated and rebuild(reference)==maintained)
    return updated,maintained


def enumerate_legal(maximum=33):
    phases=range(2*maximum+1)
    states=transitions=finishes=retirements=0
    for a,b in product(phases,repeat=2):
        state=(canonical(a),canonical(b))
        summary=(divmod(a,2),divmod(b,2))
        invariant(tuple(map(rebuild,state))==summary)
        states+=1
        for s,phase in enumerate((a,b)):
            if phase==2*maximum:
                continue
            original=(state,summary)
            rows,counts=step(state[s],summary[s])
            invariant(rows==canonical(phase+1) and counts==divmod(phase+1,2))
            after=list(state)
            after[s]=rows
            rebuilt=tuple(map(rebuild,after))
            invariant(after[1-s]==state[1-s] and rebuilt[1-s]==summary[1-s])
            invariant(rebuilt[s]==counts)
            # A rollback in this abstract model is the identity on the original tuple.
            invariant(original==(state,summary))
            transitions+=1
            finishes+=phase%2
            retirements+=int(phase%2==1 and phase//2>=16)
    return {'sessions':2,'max_completed_each':maximum,'states':states,
            'committed_edges':transitions,'finishes':finishes,'retirements':retirements}


if __name__=='__main__':
    print(json.dumps(enumerate_legal(),indent=2))
