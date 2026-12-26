"""Run the retained readback programs in isolated Python processes. No native build."""
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys

HERE=Path(__file__).resolve().parent
BASE=HERE.parent
SNAPSHOT="97a8a44aab52f9aba2ae517cc6b86645174adc77"
EXTRA={"model_invariant_edit":"check.py","model_margin_edit":"review.py","model_joint_constraints":"confirm.py"}
STUDIES=("model_chain_replay","model_mixed_load","cell_v5_materialization","model_transfer_panel",
         "cell_joint_admission","paired_reader_recovery","cell_service_payment",*EXTRA)


def check(flag,label):
    if not flag:
        raise ValueError(label)


def digest(payload):
    return sha256(payload).hexdigest()


def compact(obj):
    return json.dumps(obj,sort_keys=True,separators=(",",":")).encode()


def render(obj):
    return (json.dumps(obj,sort_keys=True,indent=1)+"\n").encode()


def child(area,args):
    cmd=[sys.executable,"-B",*args]
    data=subprocess.check_output(cmd,cwd=BASE/area,env=dict(os.environ,GIT_NO_LAZY_FETCH="1",
                                         GIT_OPTIONAL_LOCKS="0",GIT_ALLOW_PROTOCOL=""))
    return json.loads(data)


def rebuild():
    fingerprints={}
    for area in STUDIES:
        if area=="cell_joint_admission":
            args=["audit.py","--compare","repeat"]
        else:
            args=[EXTRA.get(area,"verify.py")]
        data=child(area,args)
        if area in EXTRA:
            check(data==json.loads((BASE/area/"summary.json").read_bytes()),area)
        if area in ("cell_joint_admission","cell_v5_materialization"):
            check(data["status"]=="PASS",area)
        fingerprints[area]=digest(compact(data))
    # These routines build the exact anchors that the two original verifiers check.
    single=child("cell_v5_materialization",["-c",
        "from publisher import *\nprint(compact(materials(HISTORY)[2]).decode())"])
    pair=child("cell_joint_admission",["-c",
        'from delivery import *\nitems=assemble_inputs(inputs(None))\n'
        'print(compact([t["owner"]["pins"] for t in items]).decode())'])
    check(len(single)==4 and len(pair)==2,"packaging")
    return dict(verified_summaries=fingerprints,base=SNAPSHOT,continuous=single,paired=pair)


if __name__=="__main__":
    result=render(rebuild())
    if sys.argv[1:]==["--print"]:
        sys.stdout.buffer.write(result)
    else:
        check(len(sys.argv)==1 and result==(HERE/"bindings.json").read_bytes(),"readback mismatch")
        print("MATCH",digest(result))
