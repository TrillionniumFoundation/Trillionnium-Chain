"""Directly enumerate predictions, never using the route-by-expert weight table."""
from fractions import Fraction
from itertools import product
import json
from allocate import mapping
from source_rows import check


def sweep():
    cases = 0
    ties = 0
    improvement = 0
    for y1,y2 in product((0,1),repeat=2):
        rows = [dict(file="a",label=y1),dict(file="a",label=y1),dict(file="b",label=y2)]

        def accuracy(p):
            return (int(p[0]==y1)+int(p[1]==y1)+2*int(p[2]==y2))

        for pair in product(tuple(product((0,1),repeat=3)),repeat=2):
            uniform = max(map(accuracy,pair))
            for routes in product(range(3),repeat=3):
                actual = mapping(rows,pair,routes)
                values = {}
                for pick in product(range(2),repeat=3):
                    p = [pair[pick[r]][i] for i,r in enumerate(routes)]
                    values[pick] = accuracy(p)
                optimum = max(values.values())
                count = sum(v==optimum for v in values.values())
                check(optimum==values[tuple(actual["assign"])] and
                      Fraction(*actual["accuracy"])==Fraction(optimum,4) and
                      actual["ties"]==count and Fraction(*actual["best_score"])==Fraction(uniform,4),
                      "direct finite assignments")
                cases += 1
                ties += count>1
                improvement += optimum>uniform
    return dict(cases=cases,assignments=cases*8,tied=ties,strict_gain=improvement)


if __name__=="__main__":
    print(json.dumps(sweep(),sort_keys=True))
