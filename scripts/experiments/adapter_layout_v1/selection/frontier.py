"""Pairwise, exact intersections of the nine affine batch-cost functions."""
from fractions import Fraction
import json

from dp_checker import HERE, analyze


def solve(runs):
    points = [(x["batch"],sum(Fraction(*v) for v in x["expectations"][2:])/2) for x in runs]
    answer = []
    for b,z in points:
        if any(t < z and t/d == z/b for d,t in points):
            continue
        lower = max([Fraction(0)]+[(z-t)/(t/d-z/b) for d,t in points if t/d>z/b])
        upper = min(((t-z)/(z/b-t/d) for d,t in points if t/d<z/b),default=None)
        if upper is None or lower <= upper:
            answer.append((b,lower,upper))
    return answer


if __name__ == "__main__":
    record = json.loads((HERE/"result.json").read_bytes())
    analyze(record)
    for b,lo,hi in solve(record["runs"]):
        print(b,float(lo),float(hi) if hi is not None else None)
