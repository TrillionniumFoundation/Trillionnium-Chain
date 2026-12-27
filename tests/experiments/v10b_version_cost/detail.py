"""Report central phase times and adjacent direct comparisons in integer nanoseconds."""
from hashlib import sha256
from pathlib import Path
from statistics import median
import argparse
import json
import sys

from cost_plan import HERE,ARMS,encode,require
from check_cost import read
from proximity import read as nearby


def audit(folder):
    summary=read(folder)
    if folder.resolve()==(HERE/"sample").resolve():
        require(encode(summary)==(HERE/"summary.json").read_bytes(),"stored summary")
    data={}
    for key in ("first","reverse"):
        records=json.loads((folder/(key+".json")).read_bytes())
        groups={}
        for arm in ARMS:
            original,profile=records[arm]
            rows,calls=summary["sizes"][arm]
            parts=[round(median(v[j] for v in profile)) for j in range(2,17)]
            checks=round(median(v[9]/calls for v in profile)) if calls else None
            per_row=round(median((v[11]+v[12])/rows for v in profile)) if rows else None
            groups[arm]=dict(phases_ns=parts,parameter_check_ns_per_child_call=checks,
                             feature_check_and_execution_ns_per_child_row=per_row,
                             direct_wall_ns=sum(v[0] for v in original),direct_cpu_ns=sum(v[1] for v in original))
        data[key]=groups
    proximity=folder/"proximity.json"
    data["proximity"]=nearby(proximity)
    data["proximity_sha256"]=sha256(proximity.read_bytes()).hexdigest()
    return data


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("folder",nargs="?",type=Path,default=HERE/"sample")
    opts=cli.parse_args()
    sys.stdout.buffer.write(encode(audit(opts.folder)))
