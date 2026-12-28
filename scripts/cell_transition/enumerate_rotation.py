"""Independent finite-time checks of half-open windows and sample accounting."""
from itertools import combinations_with_replacement, combinations
import json

from pn5_rotation import split, overlap


def check():
    intervals=probes=0
    for n in range(1,8):
        for left in range(1<<n):
            for right in range(1<<n):
                def missing(mask):
                    return [[i,i+1] for i in range(n) if not (mask>>i)&1]
                got=overlap(0,n,[(0,n,missing(left)),(0,n,missing(right))])
                expected=dict(neither_ms=n-(left|right).bit_count(),
                    old_only_ms=(left&~right).bit_count(),new_only_ms=(right&~left).bit_count(),
                    both_ms=(left&right).bit_count(),union_ms=(left|right).bit_count(),elapsed_ms=n)
                if got!=expected:
                    raise ArithmeticError((n,left,right,expected,got))
                intervals+=1
    for n in range(2,6):
        points=list(combinations_with_replacement(range(n+1),4))
        for size in range(3):
            for rows in combinations(points,size):
                for pivot in range(1,n):
                    halves=(set(range(pivot)),set(range(pivot,n)))
                    first,second=([t for t in rows if set(t)<=half] for half in halves)
                    times=sorted({0,n}|{t[2] for t in first+second})
                    gap=max(b-a for a,b in zip(times,times[1:]))
                    for bound in (gap-1,gap):
                        if bound<1:
                            continue
                        got=split(rows,0,pivot,n,bound)
                        expected=dict(pre=len(first),post=len(second),largest_gap_ms=gap,
                                      satisfied=bool(first and second and gap<=bound))
                        if got!=expected:
                            raise ArithmeticError((n,pivot,rows,bound,expected,got))
                        probes+=1
    return dict(schema="local-pn5-rotation-finite-checks-v1",integer_timing_only=True,
                masks_n1_to_7=intervals,zero_to_two_samples_n2_to_5=probes,total=intervals+probes)


if __name__=="__main__":
    print(json.dumps(check(),sort_keys=True,indent=2))
