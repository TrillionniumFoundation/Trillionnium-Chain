"""Measure local publication and fresh-reader workloads on public data."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from fixtures import HERE,SIBLINGS,prepare,expect,SIZES


def main(args):
    args.out.mkdir(exist_ok=False)
    paths = [HERE/"fixtures.py",HERE/"reader.py",HERE/"measure.py",
             HERE.parent/"cell_v10b_dynamic_reads/run.py",
             HERE.parent/"cell_v10b_recovery_io/experiment.py",
             HERE.parent/"cell_v10b_recovery_io/repair.py"]
    pins = {p.name:sha256(p.read_bytes()).hexdigest() for p in paths}
    for size in SIZES:
        with TemporaryDirectory(dir=args.temp) as d:
            root = Path(d)/"data"
            outputs,space = prepare(args.experiments,root,size)
            doc = dict(python=sys.version.split()[0],size=size,scripts=pins,space=space,outputs=outputs)
            for order in ("forward","reverse"):
                raw = subprocess.check_output([sys.executable,"-I","-B",str(HERE/"reader.py"),
                                               str(size),order],cwd=root)
                rows = json.loads(raw)
                for record in rows:
                    expect(record.pop()==outputs[record[2]],"same requested bytes")
                doc[order] = rows
            buf = json.dumps(doc,separators=(",",":"))+"\n"
            (args.out/f"{size}.json").write_text(buf)
            print(size,len(rows)*2,len(buf),flush=True)


if __name__=="__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--experiments",type=Path,default=SIBLINGS)
    p.add_argument("--temp",type=Path)
    main(p.parse_args())
