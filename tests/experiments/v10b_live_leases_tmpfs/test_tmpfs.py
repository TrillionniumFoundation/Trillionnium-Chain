"""Exercise receipt and medium guards without changing any native input."""
from copy import deepcopy
import json

import verify_tmpfs as q
import rejected
import diagnostic
import queue_bound
from verify_tmpfs import check,vp,HERE


def changed_receipts(folder):
    raw=rejected.restore(folder,"dense_leased")
    original=vp.v.prior.packed(folder/"dense_leased.json")
    for i in range(8):
        payload=json.loads(raw)
        t=payload["joining"]["tail"]
        meter=t["meters"][7]
        if i==0:
            meter[0][0]+=1
        if i==1:
            meter[1][2]=0
        if i==2:
            meter[0][4]-=1
        if i==3:
            meter[1][9]+=1
        if i==4:
            meter[4][vp.v.prior.FIELDS.index("atomic_calls")]-=1
        if i==5:
            t["progress"][1]["tag"]="bad"
        if i==6:
            t["trace"][-1][15]-=256
        if i==7:
            t["peak"]=2*1024*1024
        body=q.compact(payload)
        meta=deepcopy(original)
        meta["runs"][0]["stdout"]=vp.digest(body)
        try:
            diagnostic.case("dense_leased",body,meta)
        except ValueError:
            continue
        raise ValueError("inconsistent receipt "+str(i))


def changed_process(folder):
    info=json.loads((folder/"dense_leased-usage.json").read_bytes())
    meta=vp.v.prior.packed(folder/"dense_leased.json")
    for key,wrong in (("maximum_kib",2*1024*1024),("source","other"),("stdout","x"),("exit",1),("user_us",1)):
        altered=dict(info)
        altered[key]=wrong
        try:
            diagnostic.wait4(altered,meta)
        except ValueError:
            continue
        raise ValueError("changed child attached")


if __name__=="__main__":
    for trial,count in (("rejected_a",[[375,199620]]),("rejected_b",[[378,197528]])):
        results=rejected.verify(HERE/trial)
        check(results[1]["excess"]==count,"documented discrepancy")
    folder=HERE/"wait4"
    changed_process(folder)
    changed_receipts(folder)
    check(queue_bound.report()==(HERE/"queue_bound.json").read_bytes(),"conditional checks")
    print("replayed both rejected pairs and rejected thirteen changed receipts")
