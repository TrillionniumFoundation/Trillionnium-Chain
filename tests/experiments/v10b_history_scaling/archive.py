"""Pack or restore the six raw JSON files as independent digest-checked text records."""
import argparse
from base64 import b64decode,b64encode
from pathlib import Path
import zlib

from run import check,digest

HERE=Path(__file__).resolve().parent
NAMES=("history-64.json","history-256.json")+tuple(f"sample-{i}.json" for i in range(4))
MAX=200_000


def encode(data):
    check(0<len(data)<MAX,"raw length")
    text=b64encode(zlib.compress(data,9))
    header=f"zlib-base64-v1 {len(data)} {digest(data)}\n".encode()
    return header+b"".join(text[i:i+100]+b"\n" for i in range(0,len(text),100))


def decode(record):
    check(len(record)<60_000 and record.endswith(b"\n"),"size and framing")
    header,*lines=record.splitlines()
    codec,length,tag=header.split()
    check(codec==b"zlib-base64-v1" and 0<int(length)<MAX,"record metadata")
    obj=zlib.decompressobj()
    data=obj.decompress(b64decode(b"".join(lines),validate=True),int(length)+1)
    check(obj.eof and not obj.unconsumed_tail and not obj.unused_data and
          int(length)==len(data) and tag==digest(data).encode(),"complete original data")
    return data


def read(path):
    text=path.with_suffix(".z64")
    if path.name in NAMES and text.is_file():
        check(not path.exists(),"ambiguous input")
        return decode(text.read_bytes())
    return path.read_bytes()


def convert(src,dst,restore):
    dst.mkdir(parents=True,exist_ok=False)
    for name in NAMES:
        raw=src/name
        if restore:
            data=decode(raw.with_suffix(".z64").read_bytes())
            (dst/name).write_bytes(data)
        else:
            data=raw.read_bytes()
            record=encode(data)
            p=(dst/name).with_suffix(".z64")
            p.write_bytes(record)
            check(decode(p.read_bytes())==data,"byte-exact round trip")
    (dst/"receipt.json").write_bytes((src/"receipt.json").read_bytes())


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source",type=Path)
    parser.add_argument("destination",type=Path)
    parser.add_argument("--restore",action="store_true")
    args=parser.parse_args()
    convert(args.source,args.destination,args.restore)
