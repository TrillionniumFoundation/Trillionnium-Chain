"""Public-method corpus, derived from retained typed Value cases plus input variants."""
import json
from hia.platform.pq_tuf.cases import cases as presign_cases
def cases():
    rows=[]
    negative={"empty","all-atoms","unicode-control","nested","last-duplicate-wins",
        "last-duplicate-float-refused","scheme-before-integer-0","float-0",
        "early-float-before-limit","bytes-plain-0","values-wide-0"}
    for original in presign_cases():
        name=original["name"]
        variants=["good"]
        if name in negative:variants+=["empty","short","long","flip","zero","wrong-key","wrong-value","raw-message"]
        rows.append({"name":name,"request_hex":original["request_hex"],"variants":variants})
    assert len(rows)==206
    return rows
def canonical_bytes():
    return b"".join(json.dumps(row,sort_keys=True,separators=(",",":")).encode()+b"\n" for row in cases())
