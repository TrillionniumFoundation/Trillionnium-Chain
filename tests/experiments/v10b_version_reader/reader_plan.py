"""Read-only experiment pins shared with the source-independent audit."""
from hashlib import sha256
import json
from pathlib import Path

HERE=Path(__file__).resolve().parent
COST=HERE.parent/"v10b_version_cost"
PRIOR=HERE.parent/"v10b_version_net"
PINS={
    HERE/"PLAN.md":"2dba35ff94423a8c59bd9ca354b533d7603c8add4ec899d5044714798bdbe435",
    COST/"cost_plan.py":"fe8c698529dfc68180daaddb97c6d3c6e9742fe4f6344f684b729304f979de31",
    COST/"measure_cost.py":"e39cc98e51e30b2249686cb3f9a44fe9e23e772f36850e3ec44d7423fba24a04",
    COST/"sample/profile.json":"79fa27ce870a1baac9bea0f7e1cff5bfed580c868354704e819934584fafcd2b",
    PRIOR/"evidence.json":"432742cd119593a9b325f8759c88a9acbfa1194a770fdeeace246438272669a5",
}
CASES=[("row",29),("full",29),("initial",29),("batch1",29),
       ("full",8),("batch1",8),("full",1),("batch1",1)]
NAMES=["old72","new72"]


def check(ok,message):
    if not ok:
        raise ValueError(message)


def encode(value):
    return (json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()


def pins():
    for path,digest in PINS.items():
        check(sha256(path.read_bytes()).hexdigest()==digest,"pin "+path.name)
    return {path.name:digest for path,digest in PINS.items()}


def prior():
    return json.loads((COST/"sample/profile.json").read_bytes())


def schedule(k):
    return [((k+i)%8,"BAAB" if i%2 else "ABBA") for i in range(8)]


def expected(mode):
    rows=prior()["shapes"]
    if mode=="row":
        return [[[1]*p,[1]*p] for p,_ in rows["full"]]
    return [[[p],q] for p,*q in rows[mode]]


def totals(mode):
    pairs=expected(mode)
    return [sum(len(v) for pair in pairs for v in pair),sum(sum(v) for pair in pairs for v in pair)]
