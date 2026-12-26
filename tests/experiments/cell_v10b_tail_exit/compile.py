"""One disposable public build with an explicit test-child exit boundary."""
import argparse
import os
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
PREFIX = Path(os.environ.get("CELL_PRE_COPY",HERE.parent/"cell_v10b_pre_copy"))
sys.path.insert(0,str(PREFIX))
import prepare


def build(root,work):
    prepare.require(prepare.sha((PREFIX/"prepare.py").read_bytes())==
                    "051b3b97e7fb1fe41b630050dbfbc97a5f63d5e9d8f83063c9ab2460b1d0e43c",
                    "known public copy procedure")
    prepare.HERE = HERE
    prepare.build(root,work)


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--candidate",type=Path,required=True)
    p.add_argument("--work",type=Path,required=True)
    args = p.parse_args()
    build(args.candidate.resolve(),args.work.resolve())
