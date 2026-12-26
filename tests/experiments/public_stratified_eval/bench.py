"""Optional local timing. This does not run a model or time any network I/O."""
from fractions import Fraction as F
import json
import platform
from statistics import median
from time import process_time_ns
import tracemalloc
from paired_cost import Stream, StopLaw, Law, BIAS, adjusted_ratio, first_winning_count


def measure(f, repetitions):
    elapsed=[]
    for _ in range(3):
        before=process_time_ns()
        for _ in range(repetitions):
            f()
        elapsed.append((process_time_ns()-before)/repetitions)
    tracemalloc.start()
    f()
    peak=tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    return dict(median_cpu_microseconds=round(median(elapsed)/1000,1),
                traced_peak_bytes=peak)


def main():
    results={}
    for method,n,gap,r in (('independent',256,2,F(1)),
                           ('paired',512,8,F(1)),('screen_equal',512,8,F(1)),
                           ('focus_equal',512,1,F(1)),('focus_bound',512,1,adjusted_ratio(BIAS))):
        # Alternating nonzero signs avoid early acceptance.
        seq=tuple((1 if (i//gap)%2 else -1) if not i%gap else 0 for i in range(n))
        def online():
            x=Stream(r)
            for v in seq:
                x.update(v)
            if x.passed:
                raise ArithmeticError('unexpected crossing in workload')
        law=Law(F(3,4),F())
        def count():
            first_winning_count.cache_clear()
            StopLaw(*law.nonzero(method),r).at(n)
        results[method]=dict(observations=n,nonzero=n//gap,
                             streaming=measure(online,24),
                             exact_probability_enumerator=measure(count,1))
    return dict(version=platform.python_version(),implementation=platform.python_implementation(),
                scope='Illustrative kernel costs only. Timing depends on host.',results=results)


if __name__=='__main__':
    print(json.dumps(main(),sort_keys=True,indent=2))
