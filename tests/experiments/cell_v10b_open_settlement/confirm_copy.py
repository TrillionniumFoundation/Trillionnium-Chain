"""Read a complete, quiescent owner group without advancing or paying."""
from pathlib import Path
import argparse
import json
import subprocess
import time
from trial_open import clone,require,sha,short


def confirm(root,target,out):
    metadata=json.loads((root/"prepared.json").read_bytes())
    ack=(root/"history/ack.bin").read_bytes()
    require(metadata["ack"]==[len(ack),sha(ack)],"archived acknowledgements")
    proof=json.loads((root/"progress.json").read_bytes())
    binary=root/"read/test"
    require(proof["read"]["binary"]==sha(binary.read_bytes()),"native consumer")
    files=clone(root/"history",target)
    t=time.monotonic_ns()
    p=subprocess.run([binary.resolve(),"inspect"],cwd=target,stdout=subprocess.PIPE,check=True)
    elapsed=(time.monotonic_ns()-t)//1000
    r=json.loads(p.stdout)
    require(r["ledger"]==r["after"] and r["start"]==r["end"],"no observation writes")
    item=dict(source=proof["trace"]["execute"]["receipt"],copy=files,elapsed_us=elapsed,
              status=p.returncode,ledger=r["ledger"]["journal_root"],sequence=r["ledger"]["sequence"],
              readback=sha(short(r).encode()),binary=proof["read"]["binary"],
              script=sha(Path(__file__).read_bytes()))
    with out.open("xb") as f:
        f.write((short(item)+"\n").encode())
    print(short(item))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("work","target","out"):
        p.add_argument("--"+k,type=Path,required=True)
    args=p.parse_args()
    confirm(args.work,args.target,args.out)
