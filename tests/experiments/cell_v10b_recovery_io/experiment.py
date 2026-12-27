"""Prepare public file inputs, run an isolated local worker and compare every final byte."""
import argparse
import base64
import hashlib
from itertools import combinations
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import zlib

HERE = Path(__file__).resolve().parent
SIBLINGS = HERE.parent
if not (SIBLINGS/"cell_v10b_passive_replica").is_dir():
    SIBLINGS = HERE.parents[1]/"Chain/tests/experiments"
OWNER = "4f16bc3f30dc244baa3dd1bd1ec9e58de63e50c1b0fa7eed07d60cc0c6d697ed"
RETAINED = (9,10,11,12,3,2,0,4)
RUNS = ("forward","reverse","memory")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def expect(ok,reason):
    if not ok:
        raise ValueError(reason)


def inputs(path):
    src = path/"cell_v10b_passive_replica"
    raw = (src/"owner.json").read_bytes()
    expect(sha(raw) == OWNER,"public inventory")
    inventory = json.loads(raw)["inventory"]
    streams = []
    for s in range(6):
        name = f"s{s}"
        b = (src/"objects"/(name+".txt")).read_bytes()
        zipped = base64.b64decode(b,validate=True)
        stream = zlib.decompress(zipped)
        expect(inventory[name] == [len(stream),sha(stream),len(zipped),sha(zipped),len(b),sha(b)],
               "public stream")
        streams.append(stream)
    rows = []
    for _ in range(13):
        header = streams[0][:76]
        n = int.from_bytes(header[40:44],"big")
        w = (n+3)//4+81
        row = [v[:w] for v in streams]
        expect(header[:4] == b"CRS1" and all(
            v[:76] == header and v[76] == s and int.from_bytes(v[77:81],"big") == w-81
            for s,v in enumerate(row)), "canonical extents")
        rows.append(row)
        streams = [v[w:] for v in streams]
    expect(not any(streams), "consumed")
    return rows


def cases():
    for size in (1,2):
        for ids in combinations(range(6),size):
            for mode in ("packed","full","loose"):
                yield mode,list(ids),None
            if size == 2:
                yield "again",list(ids),None
                survivors = [s for s in range(6) if s not in ids]
                for extra in (None,survivors[sum(ids)%4]):
                    for mode in ("rescan","merge","hold"):
                        yield mode,list(ids),extra


def local(path,all_rows,case,trace):
    mode,lost,extra = case
    rows = all_rows if mode == "full" else [all_rows[i] for i in RETAINED]
    pins = [[sha(v) for v in r] for r in rows]
    widths = [len(v[0]) for v in rows]
    def files(s,final):
        if mode in ("packed","full"):
            yield f"stream{s}",b"".join(r[s] for r in rows)
        else:
            kind = "new" if final and s == extra else "item"
            for i,r in enumerate(rows):
                yield f"{kind}{s}_{i}",r[s]

    with TemporaryDirectory(dir=path) as scratch:
        tmp = Path(scratch)
        for s in range(6):
            if s not in lost:
                for name,data in files(s,False):
                    (tmp/name).write_bytes(data)
        raw = json.dumps([mode,lost,extra,widths,pins,trace]).encode()
        receipt = subprocess.run([sys.executable,"-I","-B",str(HERE/"repair.py")],cwd=tmp,
                                 input=raw,stdout=subprocess.PIPE,check=True)
        result = json.loads(receipt.stdout)
        # The first copy of a later omitted label stays untouched, outside
        # the eligible set. Only the separately written replacement qualifies.
        for s in range(6):
            for name,data in files(s,True):
                expect((tmp/name).read_bytes() == data,("final file",case,name))
        retained = sum(p.stat().st_blocks*512 for p in tmp.iterdir())
        return [*case,*result,retained]


def run(args):
    rows = inputs(args.experiments)
    args.out.mkdir(exist_ok=False)
    selected = list(cases())
    for token in RUNS:
        sequence = selected[::-1] if token == "reverse" else selected
        results = [local(args.temp,rows,c,token=="memory") for c in sequence]
        output = {"run":token,"python":sys.version.split()[0],"platform":sys.platform,
                  "worker_sha256":sha((HERE/"repair.py").read_bytes()),
                  "driver_sha256":sha(Path(__file__).read_bytes()),
                  "inputs":OWNER,"rows":results}
        (args.out/(token+".json")).write_text(json.dumps(output,separators=(",",":"))+"\n")
        print(token,len(results),flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--experiments",type=Path,default=SIBLINGS)
    p.add_argument("--temp",type=Path,default=None)
    p.add_argument("--out",type=Path,required=True)
    run(p.parse_args())
