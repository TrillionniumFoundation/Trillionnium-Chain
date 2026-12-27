"""Materialize only the declared public replay closure and check its offline records."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys

HERE=Path(__file__).resolve().parent
TOP=HERE.parent


def main(where):
    prior=json.loads((HERE/"public_inputs.json").read_bytes())
    for key,n,digest in prior:
        name=Path(key)
        if (name.is_absolute() or ".." in name.parts or not name.parts[0].startswith("cell_v10b_")
            or name.suffix not in (".py",".rs",".patch",".json",".txt")
            or len(name.parts) not in (2,3)
            or (len(name.parts)==3 and name.parts[1]!="records")):
            raise ValueError("unexpected relative input")
        f=TOP/name
        if f.is_symlink() or not f.resolve().is_relative_to(TOP) or not f.is_file():
            raise ValueError(key)
        b=f.read_bytes()
        if len(b)!=n or sha256(b).hexdigest()!=digest:
            raise ValueError("public source differs from measured revision "+key)
    where.mkdir(mode=0o700)
    for key,n,digest in prior:
        dest=where/key
        dest.parent.mkdir(parents=True,exist_ok=True)
        data=(TOP/key).read_bytes()
        if sha256(data).hexdigest()!=digest:
            raise ValueError(key)
        dest.write_bytes(data)
    target=where/HERE.name
    target.mkdir()
    for key in ("protocol.json","session.py","session.rs","check_session.py","public_inputs.json",
                "public_copy.py","records/metadata.json","records/boundaries.txt"):
        dest=target/key
        dest.parent.mkdir(exist_ok=True)
        dest.write_bytes((HERE/key).read_bytes())
    env={k:v for k,v in os.environ.items() if not k.startswith("CELL_") and k!="PYTHONPATH"}
    subprocess.run([sys.executable,"-B","check_session.py"],cwd=target,env=env,check=True)
    print("verified public sources",len(prior),"bytes",sum(r[1] for r in prior))
    print("staged experiment",target.name)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("new_directory",type=Path)
    main(p.parse_args().new_directory.resolve())
