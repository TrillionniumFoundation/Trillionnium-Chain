"""Build once in local tmpfs, then start one fresh reader process per layout."""
import argparse
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from matrix import HERE,CONFIGS,name


def main():
    p=argparse.ArgumentParser()
    p.add_argument("out",type=Path)
    p.add_argument("--temp",type=Path,default=Path("/dev/shm"))
    a=p.parse_args()
    a.out.mkdir()
    with TemporaryDirectory(dir=a.temp) as d:
        root=Path(d)/"sites"
        subprocess.run([sys.executable,"-B",HERE/"build.py",root],check=True)
        shutil.copyfile(root/"publication.json",a.out/"publication.json")
        for c in CONFIGS:
            dst=a.out/(name(c)+".json")
            subprocess.run([sys.executable,"-B",HERE/"read.py",root,name(c),dst],check=True)
            print(name(c),dst.stat().st_size,flush=True)


if __name__=="__main__":
    main()
