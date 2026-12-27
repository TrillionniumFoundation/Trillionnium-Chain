"""Offline validation for recorded counters and raw timing dimensions. No CUDA imports."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

HERE=Path(__file__).resolve().parent
REF="5f60901e4b0cbe35dbbd1634f44aaa368630e3a5edf238ec8d67b476611dd801"
CAPTURE="b0767757d296060f832ee68a4929145904facb0db687c17ab878bd4e166e7f34"


def check(test,reason):
    if not test:
        raise ValueError(reason)


def digest(b):
    return sha256(b).hexdigest()


def reference():
    blob=(HERE/"reference.json").read_bytes()
    check(digest(blob)==REF,"CPU reference changed")
    expected=json.loads(blob)
    check(digest((HERE/"mapped.py").read_bytes())==expected["source"],"device program changed")
    return expected


def compare(raw,ref,pinned=False):
    data=json.loads(raw)
    if pinned:
        check(digest(raw)==CAPTURE,"archived device receipt changed")
        check((data["gpu"],data["torch"])==("Tesla T4","2.14.1+cu130"),"archive platform")
    check(set(data)=={"engine","gpu","torch","results","elapsed"} and data["engine"]=="cuda","report")
    check(all(type(data[k]) is str and data[k] for k in ("gpu","torch")),"device labels")
    check(set(data["results"])==set(ref["results"]),"profiles")
    rows=steps=measured=0
    for kind,cases in ref["results"].items():
        actual=data["results"][kind]
        check(type(actual) is list and len(actual)==len(cases)==24,kind+" cases")
        for i,(obs,expected) in enumerate(zip(actual,cases)):
            label=f"{kind} row {i} {expected[:4]}"
            check(type(obs) is list and len(obs)==6 and obs[:4]==expected[:4] and
                  all(type(x) is int for x in obs[:3]),label+" identities")
            check(type(obs[4]) is list and len(obs[4])==3,label+" transfer policies")
            for j,metrics in enumerate(obs[4]):
                check(type(metrics) is list and len(metrics)==6 and all(type(x) is int for x in metrics),
                      label+" counter types")
                check(metrics==expected[4][j],f"{label} policy {j} expected {expected[4][j]}, got {metrics}")
            check(type(obs[5]) is list and len(obs[5])==3,label+" timer series")
            for times in obs[5]:
                check(type(times) is list and len(times)==7 and all(type(t) is int and t>0 for t in times),
                      label+" timer samples")
                steps+=len(times)
                measured+=sum(times)
            rows+=1
    check(type(data["elapsed"]) is int and measured<data["elapsed"],"elapsed bound")
    check((rows,steps)==(48,1008),"total rows and calls")
    return dict(rows=rows,counters=rows*18,timed_calls=steps,sample_sum_ns=measured,
                elapsed_ns=data["elapsed"],archive=pinned)


if __name__=="__main__":
    q=argparse.ArgumentParser()
    m=q.add_mutually_exclusive_group()
    m.add_argument("receipt",nargs="?",type=Path)
    m.add_argument("--reference-only",action="store_true")
    a=q.parse_args()
    ref=reference()
    if a.reference_only:
        from reference import generate
        check(generate()==ref,"CPU regeneration")
        print("PASS freshly regenerated 48 rows, 144 policies, 864 counters")
    else:
        saved=HERE/"mapped.json"
        path=a.receipt or saved
        print("PASS",json.dumps(compare(path.read_bytes(),ref,path.resolve()==saved.resolve())))
