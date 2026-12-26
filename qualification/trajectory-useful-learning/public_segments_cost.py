"""Exercise the native store at every prefix and report exact logical file bytes."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from checkpoint_transport import ZERO,checkpoint_bytes,identity
from public_segments import Segments
from public_step import require


def size(p):
    return sum(f.stat().st_size for f in p.rglob("*") if f.is_file())


def metrics(client):
    return [client.staged,client.loads,client.journal_bytes,client.calls]


def measure(binary):
    scope,profile = [identity(["public segment test",x]) for x in ("local","profile")]
    rows,clock = [],[]
    with TemporaryDirectory(prefix="segment-cost-") as path:
        base = Path(path)
        client = Segments(binary,base,scope)
        client.register()
        current = None
        start = perf_counter_ns()
        for n in range(33):
            if n:
                target = checkpoint_bytes(scope,profile,n-1,current[640:] if current else ZERO,
                                          identity(["state",n]),identity(["event",n]))
                client.compare_and_advance(current,target)
                current = target
            if n not in (0,1,2,4,8,16,32):
                continue
            other = Segments(binary,base,scope)
            sample = perf_counter_ns()
            require(other.load(scope)==current,"exact cold native head")
            stamp = perf_counter_ns()
            k = size(base/"published")
            full = (n+1)*168+1461*n*(n+1)//2
            require(k==168*(n+1)+1461*n and size(base/"work")==0,"retained size")
            require(metrics(other)==[k,n+1,1461*n*(n+1)//2,n+1],"reconstruction counts")
            rows.append(dict(n=n,published=k,original_projected=full,
                             cold=metrics(other),writer_total=metrics(client)))
            clock.append(dict(n=n,cold_ns=stamp-sample,elapsed_ns=stamp-start))
    return rows,clock


if __name__=="__main__":
    data,times = measure(Path(sys.argv[1]).resolve())
    with Path(sys.argv[2]).open("x") as out:
        print(json.dumps(times,indent=2,sort_keys=True),file=out)
    print(json.dumps(data,indent=2,sort_keys=True))
