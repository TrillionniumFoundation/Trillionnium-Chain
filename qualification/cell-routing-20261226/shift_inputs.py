"""Bind each public policy to a distinct assignment and the associated SDK outcome."""
from hashlib import sha256
from pathlib import Path
import json

from paired_public import digest,letters,measure,verified as teacher_sources
from shift_value import EPOCHS,METHODS,gains,need

PINS = [["span_rounded.json","90e5f0364e34ff6a5b445c3e5f9f195337a69a865bc1cc162e97b62b0077fc15"],["span_report.json","fac4a2ae2cafae43e021938bddc6e97556c538ab92d04f0c338c834dada3e194"],["span_many.json","b8660f6cf4c2b2edf66a61bb892d1bb50dbf70b8324b1e94725a4dac64ebf83e"]]


def verify(truth,students,plans,report,sdk):
    expected = {k.rsplit("_",1)[0]+"_"+str(p)+"_"+e
                for k in METHODS for p in (0,8,16) for e in EPOCHS}
    expected.update("kernel_"+e for e in EPOCHS)
    need(set(plans)==expected and digest({k:[v,v] for k,v in plans.items()})==
         report["plans"]==sdk["plans"] and sdk["audit"]==digest(report),"scope")
    records = {}
    actions = {}
    for key,p in sorted(plans.items()):
        need(type(p) is str and len(p)==512 and set(p)<=set("0123456789abcdef"),"plans")
        a = [int(t,16) for t in p]
        actions[key] = a
        counts = measure(a,truth)
        if key.startswith("kernel_"):
            row = report["results"][key]
        else:
            name,bits,period = key.split("_",2)
            row = report["results"][name+"_"+bits][period]
        need(counts==row["regular"]==row["strict"],"total")
        words = list(map(letters,a))
        need(digest([words,words])==row["plans"],"decision encoding")
        rec = records.setdefault(digest(words),dict(ids=[],executed=counts[:3]))
        rec["ids"].append(key)
    need(len(records)==31 and records==sdk["entries"],"distinct executions")
    need(actions["wide_0_full"]==students["7"]["ridge"] and
         actions["wide_0_without_q"]==students["5"]["ridge"],"original readouts")
    need(all(actions["wide_0_"+e]==actions["kernel_"+e] for e in EPOCHS),"parent")
    return gains(truth,actions)


def verified(root):
    truth,students,_,_ = teacher_sources(root)
    files = []
    for name,ident in PINS:
        payload = (Path(root)/name).read_bytes()
        need(sha256(payload).hexdigest()==ident,name)
        files.append(json.loads(payload))
    return verify(truth,students,*files)
