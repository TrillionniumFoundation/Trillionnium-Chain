"""Seal model bytes and scope, without scoring any new candidates."""
import argparse
from pathlib import Path
import public_fit_quality_run as prev
import public_fit_quality_seal as old
import public_fit_scatter as scatter
from public_native_fit import HERE,require
from public_native_fit_run import sha

PLAN = "8a24638d253e512c9d1cf1739e9531e882d2b48d"
RULE = "8de4233992b489ebafa5aa3b33a8e46e8f55aeabe436f43a552e259546291908"


def setup():
    require(sha(HERE/"public_fit_scatter_protocol.md")==RULE,"procedure")
    lock,_,ridge,original,groups,_ = old.setup()
    require(old.serialize(lock).encode()==prev.LOCK.read_bytes() and sha(prev.LOCK)==prev.SEALED,"baseline")
    model,pooled,counts,timing = scatter.fit(groups["train"],ridge["candidate"])
    report,payload,verified = old.freeze(groups,original,model,pooled,counts)
    report.update(schema="file-scatter-integer-heads-v1",plan=PLAN,rule=RULE,reference=prev.SEALED,
                  code={n:sha(HERE/n) for n in ("public_fit_scatter.py","public_fit_scatter_seal.py",
                         "public_fit_scatter_run.py","public_fit_capacity.py","public_fit_quality_run.py")})
    return report,timing,payload,verified,ridge,groups


if __name__=="__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--times",type=Path,required=True)
    a = p.parse_args()
    report,timing,*_ = setup()
    with a.times.open("x") as stream:
        stream.write(old.serialize(timing))
    print(old.serialize(report),end="")
