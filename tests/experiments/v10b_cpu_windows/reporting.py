"""Effect of an unknown one-sided delay from a native progress event to its observation."""
import json
from itertools import combinations
from pathlib import Path
from window_math import check, peak, ceil

D = Path(__file__).resolve().parent


def least_delay(observed, limit, *, width=None, period=None):
    """Smallest maximum reporting delay compatible with a hidden peak at most limit."""
    check((width is None) != (period is None) and limit >= 0, "objective")
    last = max(observed)
    marks = sorted(observed)
    check(marks[0] == observed[0] == 0 and last >= 1, "origin")
    check(all(observed[a]<=observed[b] for a,b in zip(marks,marks[1:])), "observed chronology")
    if width:
        check(1 <= width <= last, "width")
    else:
        check(period >= 0, "period")
    def allowance(n):
        if n <= 0:
            return 0
        return limit*ceil(n,width) if width else limit+(n-1)*min(period,limit)
    delta,a,b = max((observed[j]-observed[i]-allowance(j-i),i,j)
                    for i,j in combinations(marks,2))
    delay = max(0,delta)
    hidden = [min(observed[k]+allowance(i-k) for k in marks) for i in range(last+1)]
    check(all(0 <= observed[k]-hidden[k] <= delay for k in marks), "one-sided bracket")
    check(all(a<=b for a,b in zip(hidden,hidden[1:])), "native chronology")
    check(peak(hidden,width,period) <= limit, "attainability")
    return dict(least_ns=delay,forcing_marks=[a,b] if delta>0 else None)


def collect():
    runs = json.loads((D/"records/windows.json").read_bytes())
    ns = 10**9
    out = {}
    for name in ["growth","interrupted"]:
        full = {height:t for height,t,cpu in runs[name]["samples"]}
        data = {}
        for label,points in [("including_start",full),
                             ("between_markers",{i-16:v-full[16] for i,v in full.items() if i>=16})]:
            data[label]=dict(first_height=0 if label=="including_start" else 16,
                        all_steps_at_most_6s=least_delay(points,6*ns,width=1),
                        all_six_at_most_60s=least_delay(points,60*ns,width=6),
                        all_carry_waits_at_most_6s=least_delay(points,16*ns,period=10*ns))
        out[name] = data
    return out


if __name__=="__main__":
    print(json.dumps(collect(),sort_keys=True,indent=2))
