"""Pack only the public parent and original child for separate file jobs."""
import argparse
from base64 import b64encode
import json
from pathlib import Path
import sys
import time
import zlib

from source_site import digest,describe,line,require

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"cell_matrix_switch"))
from catalog import catalog,command,compact,pieces


def pack(cases):
    versions = {}
    for stage,v in zip("PC","PD"):
        cmd = json.loads(command(cases,v,(),True))
        del cmd["members"],cmd["complete"]
        versions[stage] = compact(cmd)
    root = digest(b"MXR1"+b"".join(bytes.fromhex(digest(versions[s])) for s in "PC"))
    for s,v in zip("PC","PD"):
        meta = zlib.compress(versions[s],9)
        lanes = [bytearray() for _ in range(3)]
        for f,member in enumerate(cases[v][0]):
            old = pieces(cases["P"][0][f]["data"])
            for j,piece in enumerate(pieces(member["data"])):
                if s=="C" and piece==old[j]:
                    continue
                lanes[(f+j)%3].extend(bytes([f,j])+len(piece).to_bytes(2,"big")+piece)
        for i,lane in enumerate(lanes):
            m = meta[i*len(meta)//3:(i+1)*len(meta)//3]
            p = zlib.compress(lane,9)
            yield i,s,line(dict(i=i,v=s,root=root,m=b64encode(m).decode(),p=b64encode(p).decode()))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("out",type=Path)
    args = p.parse_args()
    utc,t = time.time_ns(),time.monotonic_ns()
    args.out.mkdir()
    cases = catalog()
    inputs = time.monotonic_ns()-t
    records = {}
    for i,v,b in pack(cases):
        name = f"{i}{v}.json"
        records[name] = describe(b,i,v)
        (args.out/name).write_bytes(b)
    report = dict(root=records["0P.json"]["root"],files=records,zlib=zlib.ZLIB_RUNTIME_VERSION,
                  generation_ns=inputs,elapsed_ns=time.monotonic_ns()-t,utc_ns=[utc,time.time_ns()])
    (args.out/"export.json").write_bytes(line(report))
    print(json.dumps(report,separators=(",",":")))


if __name__=="__main__":
    main()
