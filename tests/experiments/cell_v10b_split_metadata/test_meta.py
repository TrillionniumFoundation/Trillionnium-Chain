"""Cross-check every ordered pair against the earlier full-metadata native experiment."""
import itertools
import json
from pathlib import Path
import statistics
import sys
import tempfile
import zlib
import bundle as b
from bundle import need
from receiver import retrieve

HERE=Path(__file__).resolve().parent
OLD=HERE.parent/"cell_v10b_striped_copy"
BASE=HERE.parent/"cell_v10b_passive_replica"
KEY="9b5b994c370716273b6896aca1bfb61538f7eedd08ea77d776a88329601ccd03"


def check():
    raw,offers=b.materialize(BASE)
    need(b.content_id(raw)==KEY and len(raw)==22890,"pinned source")
    data=(HERE/"receipt.json").read_bytes()
    receipt=json.loads(data)
    need(data==b.encode(receipt) and set(receipt)=={"key","trials"} and receipt["key"]==KEY,"receipt")
    refs=[json.loads((OLD/(k+".json")).read_bytes())for k in ["ascending","descending"]]
    sys.path.insert(0,str(OLD))
    import verify as prior
    need(prior.check(OLD)["complete"]==30,"verified control experiment")
    def original(k):
        if k=="owner.json":
            return (BASE/k).read_bytes()
        return zlib.decompress(b.unpack((BASE/"objects"/(k+".txt")).read_bytes()))
    def identify(k):
        return [len(original(k)),b.sha(original(k))]
    info={k:identify(k)for k in b.META}
    inventory=[b.descriptor(i,row)for i,row in enumerate(offers)]
    need([o["share"]for o in inventory]==[11447]*3,"padded halves")
    with tempfile.TemporaryDirectory()as tmp:
        folder=Path(tmp)
        for i,row in enumerate(offers):
            for name,obj in [("index",inventory[i]),("bundle",row)]:
                (folder/f"{i}.{name}").write_bytes(b.encode(obj))
            need(retrieve(folder,i,KEY)==(inventory[i],row)and b.join(KEY,[row])is None,"defer one")
    sizes=[]
    restore=[]
    for (i,j),r in zip(itertools.permutations(range(3),2),receipt["trials"],strict=True):
        ref=refs[int(i>j)]
        claims=[inventory[i],inventory[j]]
        sizes.append(sum(x["bytes"]for x in claims))
        need(set(r)=={"order","offers","build","metadata","steps"} and r["order"]==[i,j]
             and r["offers"]==claims and r["build"]==ref["build"]and r["metadata"]==info,"observations")
        files=b.join(KEY,[offers[i],offers[j]])
        names=sorted(b.slots(i)+b.slots(j))
        need(set(files)==set(b.META)|set(names)and all(files[k]==original(k)for k in files),"same bytes")
        goal="".join(k[-1]for k in names)
        expected=dict(ref["cases"])[goal]
        need(len(expected)==len(r["steps"])==4,"dispatch count")
        for (verb,digits,ns,obs),(a,x,_,original_record) in zip(r["steps"],expected,strict=True):
            need((verb,digits,obs)==(a,x,original_record) and type(ns)is int and ns>0,"same native result")
        restore.append(r["steps"][-1][2])
    return dict(control=len(raw),shares=sum(q["share"]for q in inventory),
                adverts=sum(len(b.encode(q))for q in inventory),bundles=sum(q["bytes"]for q in inventory),
                two=sorted(set(sizes)),restore_ns=[min(restore),statistics.median(restore),max(restore)],
                unique_cases=6,processes=24,public_discovery=False,production=False)


if __name__=="__main__":
    print(json.dumps(check(),sort_keys=True))
