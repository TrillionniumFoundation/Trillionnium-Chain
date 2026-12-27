"""Local file receiver with a separate cache for complete public control objects."""
from pathlib import Path
import json
import os
import sys
from time import process_time_ns

SWITCH = Path(__file__).resolve().parent.parent/"cell_matrix_switch"
sys.path.insert(0,str(SWITCH))
from local import take,send,descriptors,fetch,consume,inventory,put
from catalog import check,compact,h


def controls():
    items = sorted(Path("public").iterdir())
    return {p.name:p.stat().st_size+32 for p in items}


def remember(table, capacity, mode, key, body):
    charge = len(body)+32
    if charge>capacity:
        return 0
    if sum(table.values())+charge>capacity:
        check(len(table)==1,"only two selected declarations")
        prior, = table
        if mode=="larger" and table[prior]>charge:
            return 0
        (Path("public")/prior).unlink()
    put(Path("public")/key,body)
    return len(body)


def receive(limit, mode):
    envelope = take(sys.stdin.buffer)
    key, expected = envelope[:32],envelope[32:64]
    full,n = envelope[64:66]
    indices = list(envelope[66:])
    check(full in (0,1) and n==len(indices),"command")
    before = controls()
    hit = key.hex() in before
    if hit:
        body = (Path("public")/key.hex()).read_bytes()
    else:
        send(sys.stdout.buffer,b"C"+key)
        body = take(sys.stdin.buffer)
    check(h(body)==key,"immutable identity")
    owner = json.loads(body)
    cmd = dict(owner=owner.pop("owner"),members=indices,complete=bool(full),**owner)
    check(h(compact(cmd))==expected,"full command identity")
    files = descriptors(cmd)
    written = 0 if hit else remember(before,limit,mode,key.hex(),body)
    after = controls()
    check(max(sum(before.values()),sum(after.values()))<=limit,"capacity")
    meta = dict(before=before,after=after,hit=hit,command=expected.hex(),key=key.hex(),
                read=len(body)*hit,written=written)
    return cmd,files,meta


def main():
    start = process_time_ns()
    before = inventory()
    cmd,files,meta = receive(int(sys.argv[1]),sys.argv[2])
    stats = [fetch(i,files[i]) for i in cmd["members"]]
    spec = cmd["owner"]
    scan,typed,out = consume(files,spec) if cmd["complete"] else (None,None,None)
    record = dict(before=before,after=inventory(),members=stats,pin=spec["tcv2"],
                  scan=scan,typed=typed,composition=out,meta=meta,cpu=process_time_ns()-start)
    send(sys.stdout.buffer,b"X"+compact(record))


if __name__=="__main__":
    main()
