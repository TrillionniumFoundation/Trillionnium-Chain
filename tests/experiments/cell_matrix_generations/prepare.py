"""Emit only the two requested public range-map datasets for file handoff."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
from matrix import name,CONFIGS
from build import build
from device import LAYOUTS,issue

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("out",type=Path)
    p.add_argument("--temp",type=Path,default=Path("/dev/shm"))
    args=p.parse_args()
    with TemporaryDirectory(dir=args.temp) as tmp:
        root=Path(tmp)/"public"
        build(root,[c for c in CONFIGS if name(c) in LAYOUTS])
        issue(root,args.out)
