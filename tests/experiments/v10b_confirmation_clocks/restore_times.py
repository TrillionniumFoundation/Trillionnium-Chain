"""Independent children restore the original collectors, projections and pacing rule."""
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
from hashlib import sha256

HERE=Path(__file__).resolve().parent
PRIOR=HERE.parent/"v10b_identity_ledger"
for path,stamp in {
        PRIOR/"archive_reader.py":"12df9833521cf8c65ebf3893616cf644017c3807cb22c67a5921da3c0f25c3fd",
        PRIOR/"ledger.py":"ee0d66b7f38590757251de6e4600862fb69d1bd18cc2a504f1d4cc1604dbff68",
        PRIOR/"records"/"summary.json":"123ff56599314c7f39112455bc6719757b42864b24ebf2dc91e49613739ed2e0",
        HERE/"METHOD.md":"9dd4d824565c5903d3dee57d0355689700d1635cea1bcf95de548c6d95dcd6fd"
}.items():
    if sha256(path.read_bytes()).hexdigest()!=stamp:
        raise ValueError(path.name)
sys.path.insert(0,str(PRIOR))
from archive_reader import check,digest,compact,STUDIES,extract
from ledger import Book,cutoff,occupied,S


def make(key,repo,source):
    result=extract(key,repo,source)
    mod=sys.modules[STUDIES[key][1]]
    generated=mod.c.v.generate().decode()
    marks=["let started=ns(anchor);","let txs=transfers(&cfg,loaded(h-1)*size,count);","let bound=ns(anchor);",
           "let packet=source.make(","let ready=ns(anchor);","let active=ns(anchor);",
           "for depth in [5,6]","check_response(&peer,request,&view","let verified=ns(anchor);",
           "let committed=ns(anchor);"]
    cursor=generated.index("fn timeline(")
    for marker in marks:
        cursor=generated.index(marker,cursor)+len(marker)
    if key=="clock":
        return result
    path=repo/"tests/experiments/v10b_pacer_delivery/intervals.py"
    check(digest(path.read_bytes())=="456f9724767419c0440063f7a23332981a5fa462acde89624534368ca46de54e",
          "pacing helper")
    spec=importlib.util.spec_from_file_location("clock_pacer",path)
    pacer=importlib.util.module_from_spec(spec)
    sys.modules[spec.name]=pacer
    spec.loader.exec_module(pacer)
    e=mod.e
    check(digest(Path(e.__file__).read_bytes())=="c14b48b0ebeab35243aeb1e6aec81c404da277ecdeb0d47b21f00f7cb9a58391",
          "original reader projection")
    checker=e.m.cohort.load(source)
    all_rows=mod.c.collect(mod.HERE/"observations")
    reference=json.loads((mod.HERE/"summary.json").read_bytes())["trials"]
    for saved,row,r in zip(reference,all_rows[STUDIES[key][3]:],result["streams"],strict=True):
        x=row[4]
        trace=r["tail"]["trace"]
        n=r["n"]
        check(x["tail"]==r["tail"] and n==128,"same underlying records")
        members=e.members(x)
        stamps=pacer.Marks.from_rows(trace)
        r["cuts"]={}
        for seconds in (6,8):
            d=seconds*S
            data,=[z[-1] for z in saved["deadlines"] if z[0]==d and (len(z)==2 or z[1])]
            check(compact(e.exposure(x,d,members,True,checker))==compact(data),"same extended deadline")
            check(trace[-1][8]+d<r["tail"]["served"],"all obligations mature")
            if data.get("gamma_exceeded"):
                check(max(z[8]-z[7] for z in trace)>S,"original binding exceeded")
                r["cuts"][str(seconds)]=None
                continue
            doc,scheduled,stop=e.document(x,d,members,True)
            actual=checker(doc)
            check(actual["declared_contract_holds"] and actual["qualification"]=="HOLD_NO_GO" and
                  not actual["production_activation"] and actual["finite_trace_well_formed"],"finite projection")
            selected=pacer.greedy(stamps.ready,S,d)
            check(list(scheduled[:n])==[(h,e.m.T*h+d) for h in range(1,n+1)] and
                  scheduled[n:]==[(trace[i][0],n*e.m.T+stamps.ready[i]+d) for i in selected],
                  "selected actual task heights")
            floors=actual["floor_updates"][n:]
            check(len(floors)==len(selected)==data["paced_count"],"matures once")
            out=[]
            for rank,(i,step) in enumerate(zip(selected,floors,strict=True),1):
                z=trace[i]
                h=z[0]
                at=z[8]+d
                readers=e.live(members,at)
                check(step["score_floor"]==1+2*(n+rank) and step["task"]=="h"+str(h)
                      and step["time"]==n*e.m.T+at and sorted(readers)==sorted(set(step["active_nodes"])-{"source"})
                      and all(height>=n+rank for height in readers.values()),"original selected identities")
                out.append([h,n+rank,sorted(readers.values())])
            r["cuts"][str(seconds)]=out
    return result


def load(key,repo,source):
    command=[sys.executable,"-B",str(HERE/"restore_times.py"),key,str(repo),str(source)]
    return json.loads(subprocess.check_output(command))


if __name__=="__main__":
    sys.stdout.buffer.write(compact(make(sys.argv[1],Path(sys.argv[2]).resolve(),Path(sys.argv[3]).resolve())))
