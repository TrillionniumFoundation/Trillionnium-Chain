#!/usr/bin/env python3
"""Exact current W1 V6 lock-only security source transition; V5 historical."""
from __future__ import annotations
import argparse,hashlib,json,stat,tomllib,tempfile,sys
from pathlib import Path
from contextlib import contextmanager
from types import ModuleType,FunctionType
ROOT=Path(__file__).resolve().parents[1]
PRIOR="scripts/w1_lifetime_current_observation_v5.py"
PRIOR_SHA='f8770b4d8838e961f113b6cffdd93aac0fd846dd37cc186131fce25f418aab10'
PRIOR_TRANSITION_SHA='82714bf4ac6735397d0a6ddccfee01acd61f523a8118d330c61d0de5ccc82205'
TRANSITION="config/pon/w1-lifetime-current-lock-transition-v6.json"
TRANSITION_SHA='16506dd6b9dd876134f83b1ee89153db33e5069c4b9a70998e6354636982ad23'
LOCK="trillionnium/Cargo.lock"
OLD="tests/fixtures/w1-lifetime-current-v4-lock-d0d9/Cargo.lock"
OLD_ID={'bytes': 42774, 'sha256': '1dc203690b40add73f5cb5a518d4a539af5394e2fe71d8371823947017d40af2', 'git_blob': 'd48cfec61085e31989fe9198e8e013182d430e03'}
CURRENT_ID={'bytes': 42774, 'sha256': '7e8cca8e3ffefe3892a2e896f5d518b9fce22ecbf696e54a6ea9b757e78a03ae', 'git_blob': '6427d6a15c34747ca49768ef271b6fd102e67e4f'}
SCHEMA="TRNM-W1-LIFETIME-CURRENT-OBSERVATION6"
QUALIFICATION={"production_activation":False,"consensus_admission":False,"whole_chain_post_quantum_qualified":False,"actual_lifetime_failure_bound":None,"coverage_exhaustiveness_proved":False,"composition_theorem_instantiated":False}
def require(ok,message):
 if not ok:raise ValueError(message)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def identity(raw):return {"bytes":len(raw),"sha256":sha(raw),"git_blob":hashlib.sha1(b"blob "+str(len(raw)).encode("ascii")+b"\0"+raw).hexdigest()}
def prior_reader(root):
 local=Path(__file__).absolute().with_name(Path(PRIOR).name);require(stat.S_ISREG(local.lstat().st_mode) and not local.is_symlink(),"V5 reader nonregular")
 raw=local.read_bytes();require(sha(raw)==PRIOR_SHA,"V5 immutable reader bytes differ")
 v5=ModuleType("_w1_v5_prior_immutable");v5.__file__=str(Path(root)/PRIOR);exec(compile(raw,PRIOR,"exec"),v5.__dict__)
 v4,v3,v2=v5.prior_reader(root)
 require(v2.read_regular(root,PRIOR,len(raw))==raw and v5.TRANSITION_SHA==PRIOR_TRANSITION_SHA and v5.CURRENT_ID==OLD_ID and v5.QUALIFICATION==QUALIFICATION,"immutable V5 prior source/qualification authority differs")
 return v5,v4,v3,v2
def transition(root,v5,v2):
 read=v2.read_regular;raw=read(root,TRANSITION,128*1024);require(sha(raw)==TRANSITION_SHA,"unreviewed V6 exact security lock transition")
 doc=json.loads(raw);require(doc["schema"]=="TRNM-W1-LIFETIME-CURRENT-LOCK-TRANSITION6" and doc["prior_observation_is_current_acceptance"] is False and doc["previous_reader_sha256"]==PRIOR_SHA and doc["previous_lock_transition_sha256"]==PRIOR_TRANSITION_SHA,"V6 exact predecessor authority differs")
 old=read(root,OLD,OLD_ID["bytes"]);cur=read(root,LOCK,CURRENT_ID["bytes"])
 require(identity(old)==OLD_ID and identity(cur)==CURRENT_ID and doc["previous"]["sha256"]==OLD_ID["sha256"] and doc["current"]["sha256"]==CURRENT_ID["sha256"],"V6 exact historical/current lock identity differs")
 v5.exact_edits(old,cur,doc["exact_byte_edits"],"V6 lock")
 a,b=tomllib.loads(old.decode()),tomllib.loads(cur.decode());edit=doc["exact_package_version_transition"]
 rows=[p for p in a["package"] if p["name"]=="serde_json" and p["version"]=="1.0.149"]
 require(len(rows)==1 and edit["package"]=="serde_json" and rows[0]==edit["previous"] and edit["current"]["version"]=="1.0.157" and set(edit["previous"])==set(edit["current"]) and all(edit["previous"][k]==edit["current"][k] for k in edit["previous"] if k not in ("version","checksum")),"exact V6 serde security package version transition differs")
 a["package"][a["package"].index(rows[0])]=edit["current"];require(a==b,"V6 unreviewed parsed dependency graph difference")
 prior_raw=read(root,v5.TRANSITION,128*1024);require(sha(prior_raw)==PRIOR_TRANSITION_SHA,"V5 prior map differs")
 prior=json.loads(prior_raw);require(doc["store_transition"]==prior["store_transition"] and doc["crypto_cargo_transition"]==prior["crypto_cargo_transition"],"reviewed prior owner source transitions changed")
 return doc,old,cur
@contextmanager
def historical_v5_root(root):
 v5,v4,v3,v2=prior_reader(root);doc,old,cur=transition(root,v5,v2)
 contract=json.loads(v2.read_regular(root,v2.CONTRACT,v2.MAX_BYTES));selected={x["path"] for x in contract["sources"]};require(len(selected)==20 and LOCK in selected,"V5 exact historical selected source roster differs")
 metadata={PRIOR,v5.PRIOR,v5.TRANSITION,v5.OLD,v5.STORE_FIXTURE,v5.STORE_MANIFEST,v5.CRYPTO_OLD_FIXTURE,v4.PRIOR,v4.TRANSITION,v4.OLD,v4.STORE_HELPER,v3.PRIOR,v3.TRANSITION,v3.OLD,v2.LEGACY,v2.CONTRACT,"config/pon/pq128-v3-historical-event-source-fixture/store.rs.gz","config/pon/pq128-v3-historical-event-source-fixture/manifest.json"}
 with tempfile.TemporaryDirectory(prefix="w1-v6-historical-v5-") as td:
  projected=Path(td);before={}
  for n in sorted(selected|metadata):
   data=old if n==LOCK else v2.read_regular(root,n,v2.MAX_BYTES)
   before[n]=data;p=projected/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data)
  require(all((projected/n).read_bytes()==z for n,z in before.items()),"historical V5 exact fixture materialization differs")
  yield projected
  require(all((projected/n).read_bytes()==z for n,z in before.items()),"historical V5 fixture interval differs")
def load(root):
 v5,v4,v3,v2=prior_reader(root);doc,old,cur=transition(root,v5,v2)
 with historical_v5_root(root) as projected:
  prior,legacy,contract,sources,pins,old_doc=v5.load(projected)
  require(len(sources)==20 and set(sources)==set(pins) and sources[LOCK]==old and pins[LOCK]==OLD_ID["sha256"] and old_doc["schema"]=="TRNM-W1-LIFETIME-CURRENT-LOCK-TRANSITION5","historical V5 exact 20-source proof differs")
 for n,b in sources.items():
  if n!=LOCK:require(v2.read_regular(root,n,v2.MAX_BYTES)==b,"current V6 unchanged selected source differs "+n)
 require(transition(root,v5,v2)==(doc,old,cur),"V6 source interval changed")
 actual,actual_pins=dict(sources),dict(pins);actual[LOCK]=cur;actual_pins[LOCK]=CURRENT_ID["sha256"]
 return prior,legacy,contract,actual,actual_pins,doc
def report(root=ROOT,raw=None):
 v5,v4,v3,v2=prior_reader(root);original=v3.report.__globals__;context=dict(original)
 context.update(load=load,SCHEMA=SCHEMA,TRANSITION=TRANSITION,TRANSITION_SHA=TRANSITION_SHA)
 build=FunctionType(v3.report.__code__,context,"current_v6_report",v3.report.__defaults__)
 result=build(root,raw);require(v3.report.__globals__ is original,"historical V3 report context changed")
 result["previous_store_transition"]=json.loads(v2.read_regular(root,v4.TRANSITION,128*1024))["store_transition"]
 result["current_source_transition"]=result["current_lock_transition"]["store_transition"]
 result["current_crypto_cargo_transition"]=result["current_lock_transition"]["crypto_cargo_transition"]
 require(result["schema"]==SCHEMA and result["qualification"]==QUALIFICATION,"V6 exact observation/qualification differs")
 return result
def main():
 ap=argparse.ArgumentParser(description=__doc__);ap.add_argument("--root",type=Path,default=ROOT);ap.add_argument("--input",type=Path);args=ap.parse_args()
 try:
  raw=None
  if args.input:
   _,legacy,_,_,_,_=load(args.root);require(not args.input.is_symlink(),"input symlink")
   with args.input.open("rb") as f:raw=legacy.strict_json(f.read(legacy.MAX_INPUT_BYTES+1))
  print(json.dumps(report(args.root,raw),indent=2,sort_keys=True,allow_nan=False))
 except (ValueError,OSError,KeyError,TypeError,RecursionError) as e:
  print(json.dumps({"schema":SCHEMA,"status":"REFUSED","error":str(e),"qualification":QUALIFICATION}),file=sys.stderr);return 2
 return 0
if __name__=="__main__":raise SystemExit(main())
