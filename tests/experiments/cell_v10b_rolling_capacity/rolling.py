"""Exact four-period placement for a finite, fixed three-site size model."""
import argparse
from dataclasses import dataclass
from itertools import product
import json

# Byte counts only. Six persistent payload groups and one changing group
# per version. Two pieces per group and one control lane per version per site.
PIECE = 4_177
ITEM = PIECE + 35
LANE = 11_447
BASE = 2 * (96 + 88 + 90 + 3*PIECE)
SINGLE = BASE + 2*PIECE + LANE
OVERLAP = SINGLE + 2*PIECE + LANE
START = SINGLE + 14*35
CHANGE = 2*ITEM + LANE


@dataclass(frozen=True)
class Schedule:
    early: tuple
    gap: tuple
    stored: tuple
    incoming: tuple
    repeated: int

    def objective(self):
        return sum(self.incoming), max(self.stored)

    def within(self, limit):
        return all(x<=y for x,y in zip(self.stored+self.incoming, limit, strict=True))

    def row(self):
        return dict(early=self.early, gap=self.gap, stored_B=self.stored, in_B=self.incoming,
                    repeated_pieces=self.repeated)


def choices(kind, ready):
    """All useful schedules. 'return' reuses P's exact piece identities."""
    if kind not in ("new","return") or ready not in (1,2,3):
        raise ValueError("expected new or return and readiness 1, 2, or 3")
    fresh = kind=="new"
    for x1,x2,e1,e2 in product(range(3),range(3),range(2),range(2)):
        if e1>e2 or x1>x2 or (not fresh and x1):
            continue
        if ready>1 and (e1 or x1):
            continue
        if ready>2 and (e2 or (fresh and x2)):
            continue
        stored = (OVERLAP+PIECE*x1+LANE*e1, SINGLE+PIECE*x2+LANE*e2, OVERLAP)
        incoming = (CHANGE+ITEM*x1+LANE*e1,
                    LANE*(e2-e1) + (ITEM*(x2-x1) if fresh else 0),
                    LANE*(1-e2) + ITEM*(2-x2))
        yield Schedule((x1,e1),(x2,e2),stored,incoming,0 if fresh else 2-x2)


def site(kind, ready, limit):
    if len(limit)!=6 or any(v<0 for v in limit):
        raise ValueError("three storage and three incoming limits required")
    options = (s for s in choices(kind,ready) if s.within(limit))
    return min(options,key=Schedule.objective,default=None)


def total(items):
    return [sum(x) for x in zip(*items,strict=True)]


def plan(kind, ready, limits):
    """Three site-local ceilings, in stage order. Exclude the fixed P setup."""
    if len(limits)!=3:
        raise ValueError("exactly three sites")
    result = dict(grandchild=kind,ready=ready,limits=limits)
    selected = [site(kind,ready,c) for c in limits]
    if any(v is None for v in selected):
        return dict(result, feasible=False, blocked=[i for i,v in enumerate(selected) if v is None])
    incoming = total(r.incoming for r in selected)
    stored = total(r.stored for r in selected)
    count = sum(r.repeated for r in selected)
    return dict(result,feasible=True,sites=[x.row() for x in selected],
                incoming_B=incoming,stored_B=stored,peak_B=max(stored),
                max_site_B=max(max(x.stored) for x in selected),post_setup_B=sum(incoming),
                repeated_B=count*ITEM,repeated_extents_B=count*PIECE,zero_repeat=count==0)


def undecided(limit):
    """At stage 2 neither the label choice nor the new lane is known."""
    k1,k2,k3,b1,b2,b3=limit
    if min(k1,k3)<OVERLAP or k2<SINGLE or min(b1,b3)<CHANGE or b2<0:
        return None
    retained=min(2,(k2-SINGLE)//PIECE)
    return dict(held=retained, gap_B=SINGLE+retained*PIECE,
                if_new_B=CHANGE, if_return_B=LANE+(2-retained)*ITEM,
                worst_repeated_B=(2-retained)*ITEM)


def sample():
    # Rows give caps at PC, C and CG, then movement caps at the same stages.
    # In every sample P is provisioned separately.
    normal = (65212,45411,65212,19871,0,19871)
    keep = (65212,53765,65212,19871,0,11447)
    lane_first = (65212,56858,65212,19871,11447,8424)
    lane_later = (65212,56858,65212,19871,8424,11447)
    packed = (65212,56858,65212,19871,9935,9936)
    tight = (65212,65212,65212,24083,15659,0)
    expanded = (69389,65212,65212,24083,15659,0)
    return dict(
        initial_B=dict(storage_per_site=SINGLE,in_per_site=START,storage_all=3*SINGLE,in_all=3*START),
        unknown_until_due={str(k):undecided((65212,k,65212,19871,0,19871))
                           for k in (45411,49588,53765)},
        trials={
            "new_on_time":plan("new",3,[normal]*3),
            "return_evicted":plan("return",3,[normal]*3),
            "return_held":plan("return",3,[keep]*3),
            "return_one_piece":plan("return",2,[(65212,61035,65212,19871,11447,8424)]*3),
            "return_lane_first":plan("return",2,[lane_first]*3),
            "return_lane_later":plan("return",2,[lane_later]*3),
            "mixed_limits":plan("return",2,[lane_later,lane_first,keep]),
            "mixed_blocked":plan("return",2,[lane_later,packed,keep]),
            "separate_budgets":plan("new",2,[packed]*3),
            "earlier_extra_needed":plan("new",1,[tight]*3),
            "earlier_extra_paid":plan("new",1,[expanded]*3),
            "too_late":plan("new",2,[expanded]*3)
        })


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--kind",choices=("new","return"),default="return")
    p.add_argument("--ready",type=int,choices=(1,2,3),default=2)
    p.add_argument("--site",action="append",nargs=6,type=int,metavar=("K1","K2","K3","B1","B2","B3"))
    args=p.parse_args()
    print(json.dumps(plan(args.kind,args.ready,args.site) if args.site else sample(),
                     sort_keys=True,indent=2))
