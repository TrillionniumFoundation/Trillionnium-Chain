"""Necessary savings to clear each measured tmpfs queue, holding releases fixed."""
import argparse
import sys
import verify_tmpfs as q
import checkout_bound as algebra
import diagnostic
from verify_tmpfs import check,compact,HERE,ORDER


def solve(x):
    parts=q.reconcile.parts(x)
    ready,prefix=parts["release_and_initial"]
    rows=x["tail"]["trace"]
    fixed=[u+v for u,v in zip(parts["owner_residual"],parts["other_service"],strict=True)]
    units=[15*r[0]-8 for r in rows]
    inputs=(prefix,ready,fixed,parts["history"],units)
    check([t for t,j in algebra.finish(inputs,0)]==parts["end"],"every actual finish")
    out={}
    for base,clock in (("inclusion_due",parts["due"]),("inclusion_ready",ready)):
        for seconds in (6,8):
            due=[clock[i-6]+seconds*10**9 if i%16>=6 else None for i in range(len(rows))]
            result=algebra.minimum(inputs,due)
            witness=result["witness"]
            if witness:
                witness["first_height"]=rows[witness.pop("first")][0]
                witness["last_height"]=rows[witness.pop("last")][0]
            out[f"{base}_{seconds}"]=result
    return out


def report():
    data=diagnostic.read(HERE/"wait4")
    runs={k:q.costs.totals(x,m) for k,(x,m) in data.items()}
    old,new=(runs[k] for k in ORDER)
    t=old["native"]["verify_history_wall_ns"]-new["native"]["verify_history_wall_ns"]
    count=sum(new["projection_reads"])-sum(new["projection_checkouts"])
    check(count==1382240,"per-projection reduction")
    limits={key:solve(x) for key,(x,m) in data.items()}
    return compact(dict(observed_history_change_ns=t,normalization_units=count,conditional=limits))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--finite",action="store_true")
    if p.parse_args().finite:
        print(algebra.finite())
    else:
        sys.stdout.buffer.write(report())
