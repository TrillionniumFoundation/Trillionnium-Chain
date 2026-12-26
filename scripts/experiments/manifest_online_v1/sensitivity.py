"""Post-run sensitivity to one additional fixed charge on a change of layout."""
from fractions import Fraction
import json
from pathlib import Path

from online import PANELS, require

FEES = (0, 16384, 65536, 131072, 262144, 1048576)


def measure(rows):
    out = {}
    for panel in PANELS:
        part = [r for r in rows if r["panel"] == panel]
        require(len(part) == 18, "missing panel")
        require(all(r["fixed"] == r["paid"]["six"] for r in part), "fixed comparison changed")
        require(all(r["lead"] == r["fixed"] - r["paid"]["leader"] for r in part), "lead")
        margins = [Fraction(r["lead"], r["changes"]["leader"]) for r in part if r["lead"] > 0]
        wins = [sum(r["lead"] > cost*r["changes"]["leader"] for r in part) for cost in FEES]
        changes = [r["changes"]["leader"] for r in part]
        out[panel] = dict(changes=[min(changes), max(changes)], leaders=sum(sum(r["leaders"].values())
                            for r in part), wins=wins, min_positive=min(margins, default=None))
    return out


if __name__ == "__main__":
    data = json.loads(Path(__file__).with_name("scores.json").read_bytes())
    stats = measure(data)
    for k, s in stats.items():
        print(k, s)
    require([s["wins"] for s in stats.values()] == [[3,3,3,3,3,0], [18,18,16,15,15,9],
                                                      [0]*6, [0]*6], "sensitivity results")
