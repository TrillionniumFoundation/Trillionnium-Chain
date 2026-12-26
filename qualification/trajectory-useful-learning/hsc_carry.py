"""Compare HSC1 carry handling to all previously published bytes."""
from pathlib import Path
from time import perf_counter_ns
import json
import sys
import tempfile
import hsc
from hsc import ROOT,hgm


def build(repo,hepta,binary,dest):
    _,exe,info = hgm.compiler.pinned_source(repo.resolve(),hepta.resolve(),binary)
    source = (ROOT/"hsc_carry.hepta").read_bytes()
    lib,meta = hgm.compiler.build_kernel(source,exe,dest)
    return lib,dict(provenance=info,build=meta,source=hgm.digest(source))


def compare(repo,hepta,binary):
    cases = hsc.cases()
    prior = json.loads((ROOT/"hsc.json").read_bytes())
    with tempfile.TemporaryDirectory() as folder:
        start = perf_counter_ns()
        lib,meta = build(repo,hepta,binary,Path(folder))
        t = dict(build=perf_counter_ns()-start,calls={})
        result,t["worker"] = hgm.worker(lib,meta,[r[:3] for r in cases])
        matched = []
        for (k,x,n,status,body),(code,out,wall) in zip(cases,result,strict=True):
            hgm.require(status==code and body+b"\xa5"*(n-len(body))==out)
            hgm.require(hgm.digest(out)==prior["cases"][k]["buffer"])
            t["calls"][k] = wall
            matched.append(k)
        return dict(meta=meta,matched=matched,production=False,payment=False),t


if __name__=="__main__":
    a,b = compare(*map(Path,sys.argv[1:4]))
    Path(sys.argv[4]).write_text(json.dumps(b,sort_keys=True,indent=2)+"\n")
    print(json.dumps(a,sort_keys=True,indent=2))
