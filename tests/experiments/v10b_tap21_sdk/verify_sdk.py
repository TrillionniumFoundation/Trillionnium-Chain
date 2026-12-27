"""Verify the stored V10b TAP 21 SDK observations against the original executable receipts."""
from collections import Counter
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

HERE=Path(__file__).resolve().parent
HEAD="7f00287d4b0a1a6af9bc55d33b002afc1de5556c"
UPSTREAM="15064ca640222edba024af9f13191fa5dbad3825"
PIN="9dab55f57c74c3cad24c323bacbbd04be4705ba6eb0d92e920b1fc4837ed5079"
BASE="trillionnium/crates/trnm-crypto-primitives/tests/"
RUNNER=BASE+"independent_backend/tuf_sdk_differential.py"
FIXTURE=BASE+"fixtures/pq/tuf_tap21_mldsa65_v1.json"


def need(ok,key):
    if not ok:
        raise ValueError(key)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read(p):
    return json.loads(p.read_bytes())


def upstream(folder):
    folder=folder.resolve()
    def git(*args):
        return subprocess.check_output(["git","--no-replace-objects",*args],cwd=folder,timeout=60)
    need(git("rev-parse","HEAD").decode().strip()==UPSTREAM,"SDK version")
    records=git("ls-tree","-rz","--full-tree","HEAD","--","securesystemslib")
    items={}
    for entry in filter(None,records.split(b"\0")):
        fields,name=entry.decode().split("\t")
        path=folder/name
        mode,kind,identity=fields.split()
        need(kind=="blob" and mode in ["100644","100755"] and path.resolve()==path and path.is_file(),
             "source type")
        b=path.read_bytes()
        need(hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()==identity,"imported bytes")
        items[name]=sha(b)
    need({str(p.relative_to(folder))for p in (folder/"securesystemslib").rglob("*")
          if p.is_file()or p.is_symlink()}==set(items),"source set")
    return items


def verify_cases(obs):
    need(len(obs)==132 and len({(r["backend"],r["case"])for r in obs})==132,"case roster")
    tally=Counter()
    for r in obs:
        actual=r["accepted"] if r["backend"]=="sdk"else r["observed"][0]["accepted"]
        need(type(actual)is bool and actual is r["expected"],"observed result")
        if r["backend"]=="rust":
            need(r["observed"]==[dict(accepted=actual)],"single adapter response")
        tally[r["backend"],actual]+=1
    need(tally=={("sdk",True):42,("sdk",False):24,("rust",True):37,("rust",False):29},"per-side outcomes")
    return {side:dict(accepted=tally[side,True],declined=tally[side,False])for side in ("rust","sdk")}


def check(source=None,sdk=None):
    e=read(HERE/"environment.json")
    need(e["pin"]==PIN and e["cryptography"]=="50.0.2" and e["head"]==HEAD and not e["production"]
         and e["exact_full_python_environment"] is False,"single wheel")
    if source:
        for path,stamp in e["fixtures"].items():
            need(sha((source/path).read_bytes())==stamp,"candidate input")
        need("cryptography==50.0.2 \\\n    --hash=sha256:"+PIN in
             (source/"scripts/ci/model-runtime-current-cpu-v2-requirements.txt").read_text(),"wheel pin")
    items=upstream(sdk)if sdk else None
    profiles={}
    for variant in ["dev","release"]:
        path=HERE/(variant+".json")
        r=read(path)
        v=read(HERE.parent/"v10b_mldsa_identity"/path.name)
        summary={k:q for k,q in r.items()if k not in ("observations","imported_sdk_modules")}
        need(sha(path.read_bytes())==e[variant]["original_report"] and e[variant]["exit"]==0 and
             sha((json.dumps(summary,sort_keys=True)+"\n").encode())==e[variant]["stdout"],"receipt bytes")
        need(v["binary"]==r["oracle_sha256"] and v["commit"]==HEAD and
             v["resolved"].endswith("ml-dsa@0.1.3"),"binary match")
        need(r["schema"]=="trnm.pq.tuf-sdk-differential.v1" and r["result"]=="PASS" and
             not r["full_tuf_updater_qualified"] and not r["production_activation"] and
             "not registered by default" in r["sdk_generic_key_dispatch"],"scope")
        need(r["sdk_verifications"]==r["rust_verifications"]==66 and r["positive_metadata_pairs"]==18,
             "coverage")
        need(r["fixture_sha256"]==e["fixtures"][FIXTURE] and r["runner_sha256"]==e["fixtures"][RUNNER]
             and r["backend"]==dict(sdk="1.5.1",cryptography="50.0.2",openssl=e["openssl"],
                                  extension_sha256=e["extension"]),"sources")
        need(r["upstream"]["commit"]==UPSTREAM and r["upstream"]["files"]==46 and
             len(r["imported_sdk_modules"])==34,"SDK checkout")
        if items is not None:
            need(sha(json.dumps(items,sort_keys=True).encode())==r["upstream"]["source_sha256"],"SDK subtree")
            for name,digest in r["imported_sdk_modules"].items():
                stem=name.replace(".","/")
                choices=[items[f]for f in (stem+".py",stem+"/__init__.py")if f in items]
                need(choices==[digest],"loaded module")
        totals=verify_cases(r["observations"])
        profiles[variant]={k:q for k,q in r.items()if k not in ("elapsed_seconds","oracle_sha256")}
    need(profiles["dev"]==profiles["release"],"same cases and outputs")
    return dict(cases_per_profile=132,outcomes=totals,distinct_positive_pairs=18,
                production=False,full_updater=False,qualification="HOLD_NO_GO")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source",type=Path)
    p.add_argument("--sdk",type=Path)
    a=p.parse_args()
    print(json.dumps(check(a.source,a.sdk),sort_keys=True))
