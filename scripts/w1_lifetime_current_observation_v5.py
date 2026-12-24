#!/usr/bin/env python3
"""Exact current W1 V5 Store/lock transition; immutable V4 history stays historical."""
from __future__ import annotations
import argparse,hashlib,json,gzip,io,stat,tomllib,tempfile
from pathlib import Path
from contextlib import contextmanager
from types import ModuleType,FunctionType
ROOT=Path(__file__).resolve().parents[1]
PRIOR="scripts/w1_lifetime_current_observation_v4.py"
PRIOR_SHA='3a7d53175c0bcfa9df0fae54882c22b047c83e54e4a0d7a348256deb8c8d2b46'
PRIOR_TRANSITION_SHA='53ff8937241e02cddfcc31429b95f35cb86dd2d5dd68842985553a602a50e0db'
TRANSITION="config/pon/w1-lifetime-current-lock-transition-v5.json"
TRANSITION_SHA='82714bf4ac6735397d0a6ddccfee01acd61f523a8118d330c61d0de5ccc82205'
LOCK="trillionnium/Cargo.lock"
OLD="tests/fixtures/w1-lifetime-current-v4-lock-d0d9/Cargo.lock"
STORE="trillionnium/crates/trnm-pon-node/src/store.rs"
STORE_FIXTURE="config/pon/pq128-v5-historical-event-source-fixture/store.rs.gz"
STORE_MANIFEST="config/pon/pq128-v5-historical-event-source-fixture/manifest.json"
STORE_MANIFEST_SHA='70ec6a0f2137b8b1dca79f1bca172b13b8ee6315cdf41ae3ff2afbbb56c4e38b'
STORE_OLD_ID={'bytes': 403945, 'sha256': 'ee9fa2d36ce33021803888625154079550634a7ba528c055547db1474d8ab4eb', 'git_blob': 'efcc0e603583556eabb3879375307c9b2235afb7'}
STORE_CURRENT_ID={'bytes': 405273, 'sha256': '46b7f87cd3e5e0dff021aaa48fa9f328ce8cda5c68e774e51c7099cfef156a85', 'git_blob': 'f9717da87e7323b6be119c8a4886aaf43c9a6c46'}
CRYPTO_CARGO="trillionnium/crates/trnm-crypto-primitives/Cargo.toml"
CRYPTO_OLD_FIXTURE="tests/fixtures/pq-root-register-current-v5-a85ac/crypto-primitives-Cargo.toml"
CRYPTO_OLD_ID={'bytes': 1164, 'sha256': '9dfa9b531417acf49ba2ae8150f7d932c7bd1abf4b02137dab9fb45bbf301dd7', 'git_blob': '11414504f89edfe84eb0aab6a363bad9593cf5fe'}
CRYPTO_CURRENT_ID={'bytes': 1475, 'sha256': '4fca192b152328f744bb7292ec53d5e6f37b9298d291e0d56b3c9d5c96fa5c8b', 'git_blob': 'baa0c33724cd74ac86e7b3553f5ed57683d09753'}
OLD_ID={'bytes': 42774, 'sha256': '1dc203690b40add73f5cb5a518d4a539af5394e2fe71d8371823947017d40af2', 'git_blob': 'd48cfec61085e31989fe9198e8e013182d430e03'}
CURRENT_ID={'bytes': 42774, 'sha256': '1dc203690b40add73f5cb5a518d4a539af5394e2fe71d8371823947017d40af2', 'git_blob': 'd48cfec61085e31989fe9198e8e013182d430e03'}
SCHEMA="TRNM-W1-LIFETIME-CURRENT-OBSERVATION5"
QUALIFICATION={"production_activation":False,"consensus_admission":False,
 "whole_chain_post_quantum_qualified":False,"actual_lifetime_failure_bound":None,
 "coverage_exhaustiveness_proved":False,"composition_theorem_instantiated":False}
def require(ok,message):
 if not ok:raise ValueError(message)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def identity(raw):return {"bytes":len(raw),"sha256":sha(raw),"git_blob":hashlib.sha1(b"blob "+str(len(raw)).encode("ascii")+b"\0"+raw).hexdigest()}
def prior_reader(root):
 local=Path(__file__).absolute().with_name(Path(PRIOR).name);require(stat.S_ISREG(local.lstat().st_mode) and not local.is_symlink(),"V4 reader nonregular")
 raw=local.read_bytes();require(sha(raw)==PRIOR_SHA,"V4 reader bytes changed")
 v4=ModuleType("_w1_v4_prior_immutable");v4.__file__=str(Path(root)/PRIOR);exec(compile(raw,PRIOR,"exec"),v4.__dict__)
 v3,v2=v4.prior_reader(root)
 require(v2.read_regular(root,PRIOR,len(raw))==raw and v4.TRANSITION_SHA==PRIOR_TRANSITION_SHA and v4.CURRENT_ID==OLD_ID and v4.STORE_CURRENT_ID==STORE_OLD_ID and v4.QUALIFICATION==QUALIFICATION,"immutable V4 prior reader/source authority differs")
 return v4,v3,v2
def historical_store(root,read):
 raw=read(root,STORE_MANIFEST,32768);require(sha(raw)==STORE_MANIFEST_SHA,"historical V5 Store manifest differs")
 m=json.loads(raw);require(m["schema"]=="trnm-pq128-v5-historical-event-source-fixture.v1" and m["historical_only"] is True and m["original_git_parent"]=="d0d9d686315dc8e34ecb1440b63794c990d36ac1" and set(m["sources"])=={STORE},"historical exact Store fixture authority differs")
 row=m["sources"][STORE];require(row["decoded_original"]==STORE_OLD_ID and row["archive_path"]==STORE_FIXTURE,"historical exact Store identity differs")
 z=read(root,STORE_FIXTURE,2*1024*1024);require(identity(z)==row["archive"],"historical exact Store gzip differs")
 with gzip.GzipFile(fileobj=io.BytesIO(z)) as f:b=f.read(STORE_OLD_ID["bytes"]+1)
 require(identity(b)==STORE_OLD_ID,"historical decoded original Store differs");return b
def historical_crypto(root,read):
 b=read(root,CRYPTO_OLD_FIXTURE,CRYPTO_OLD_ID["bytes"])
 require(identity(b)==CRYPTO_OLD_ID,"historical exact W1 crypto Cargo fixture differs")
 return b
def exact_edits(old,current,edits,label):
 edited=old
 for e in edits:
  a,b=e["before"].encode("utf-8"),e["after"].encode("utf-8")
  require(a!=b and edited.count(a)==1,"unreviewed/ambiguous "+label+" byte edit");edited=edited.replace(a,b,1)
 require(edited==current,"unreviewed "+label+" byte difference")
def transition(root,v2):
 read=v2.read_regular;raw=read(root,TRANSITION,128*1024);require(sha(raw)==TRANSITION_SHA,"unreviewed V5 lock/source transition")
 doc=json.loads(raw);require(doc["schema"]=="TRNM-W1-LIFETIME-CURRENT-LOCK-TRANSITION5" and doc["prior_observation_is_current_acceptance"] is False and doc["previous_reader_sha256"]==PRIOR_SHA and doc["previous_lock_transition_sha256"]==PRIOR_TRANSITION_SHA,"V5 transition authority differs")
 old=read(root,OLD,OLD_ID["bytes"]);current=read(root,LOCK,CURRENT_ID["bytes"])
 require(identity(old)==OLD_ID and doc["previous"]["sha256"]==OLD_ID["sha256"],"historical V4 exact lock differs")
 require(identity(current)==CURRENT_ID and doc["current"]["sha256"]==CURRENT_ID["sha256"],"current V5 exact lock identity differs")
 exact_edits(old,current,doc["exact_byte_edits"],"V5 lock")
 a,b=tomllib.loads(old.decode()),tomllib.loads(current.decode());edit=doc["exact_package_version_transition"]
 if edit is not None:
  rows=[p for p in a["package"] if p["name"]==edit["package"] and p["version"]==edit["previous"]["version"]]
  require(len(rows)==1 and rows[0]==edit["previous"] and edit["package"]=="serde_json"
      and edit["previous"]["version"]=="1.0.149" and edit["current"]["version"]=="1.0.157"
      and all(edit["previous"][k]==edit["current"][k] for k in edit["previous"] if k not in ("version","checksum")),"exact reviewed serde_json security lock transition differs")
  a["package"][a["package"].index(rows[0])]=edit["current"]
 require(a==b,"unreviewed V5 parsed lock graph difference")
 old_store=historical_store(root,read);current_store=read(root,STORE,STORE_CURRENT_ID["bytes"])
 require(identity(current_store)==STORE_CURRENT_ID,"current V5 exact Store identity differs")
 st=doc["store_transition"];require(st["previous"]["sha256"]==STORE_OLD_ID["sha256"] and st["current"]==STORE_CURRENT_ID and st["prior_observation_is_current_acceptance"] is False,"V5 Store transition authority differs")
 exact_edits(old_store,current_store,st["exact_byte_edits"],"V5 Store")
 ct=doc["crypto_cargo_transition"];old_crypto=historical_crypto(root,read);current_crypto=read(root,CRYPTO_CARGO,CRYPTO_CURRENT_ID["bytes"])
 require(identity(old_crypto)==CRYPTO_OLD_ID and identity(current_crypto)==CRYPTO_CURRENT_ID
         and ct["previous"]["sha256"]==CRYPTO_OLD_ID["sha256"] and ct["current"]==CRYPTO_CURRENT_ID
         and ct["prior_observation_is_current_acceptance"] is False,"historical/current W1 crypto Cargo source identities differ")
 exact_edits(old_crypto,current_crypto,ct["exact_byte_edits"],"V5 crypto Cargo")
 a,b=tomllib.loads(old_crypto.decode()),tomllib.loads(current_crypto.decode())
 require("hia-pq-public-verify-native" not in a["features"] and "trnm-pq-public-verify-bridge" not in a["dependencies"],"old crypto Cargo optional bridge unexpectedly present")
 a["features"]["hia-pq-public-verify-native"]=["dep:trnm-pq-public-verify-bridge","trnm-pq-public-verify-bridge/selfhost-linux-x64-v1"]
 a["dependencies"]["trnm-pq-public-verify-bridge"]={"version":"=0.1.0","path":"../trnm-pq-public-verify-bridge","optional":True}
 require(a==b,"unreviewed W1 crypto Cargo parsed graph difference")
 return doc,old,current,old_store,current_store,old_crypto,current_crypto
@contextmanager
def historical_v4_root(root):
 # Private temporary exact historical view solely for immutable V4 proof.
 # Read every nontransition source from actual current root with bounded
 # descriptor reader; no prior data replaces actual current source evidence.
 v4,v3,v2=prior_reader(root);doc,old,current,old_store,current_store,old_crypto,current_crypto=transition(root,v2)
 contract=json.loads(v2.read_regular(root,v2.CONTRACT,v2.MAX_BYTES))
 selected={x["path"] for x in contract["sources"]};require(len(selected)==20 and {LOCK,STORE,CRYPTO_CARGO}<=selected,"historical W1 selected source roster differs")
 metadata={PRIOR,v4.PRIOR,v4.TRANSITION,v4.OLD,v3.PRIOR,v3.TRANSITION,v3.OLD,v2.LEGACY,v2.CONTRACT,v4.STORE_HELPER,
 "config/pon/pq128-v3-historical-event-source-fixture/store.rs.gz","config/pon/pq128-v3-historical-event-source-fixture/manifest.json"}
 with tempfile.TemporaryDirectory(prefix="w1-v5-historical-v4-") as td:
  projected=Path(td);before={}
  for n in sorted(selected|metadata):
   if n==LOCK:b=old
   elif n==STORE:b=old_store
   elif n==CRYPTO_CARGO:b=old_crypto
   else:b=v2.read_regular(root,n,v2.MAX_BYTES)
   before[n]=b;p=projected/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b)
  require(all((projected/n).read_bytes()==b for n,b in before.items()),"historical V4 exact fixture materialization differs")
  yield projected
  require(all((projected/n).read_bytes()==b for n,b in before.items()),"historical V4 fixture interval changed")
def load(root):
 v4,v3,v2=prior_reader(root);doc,old,current,old_store,current_store,old_crypto,current_crypto=transition(root,v2)
 with historical_v4_root(root) as projected:
  prior,legacy,contract,sources,pins,old_doc=v4.load(projected)
  require(len(sources)==20 and set(sources)==set(pins) and sources[LOCK]==old and pins[LOCK]==OLD_ID["sha256"] and sources[STORE]==old_store and pins[STORE]==STORE_OLD_ID["sha256"] and sources[CRYPTO_CARGO]==old_crypto and pins[CRYPTO_CARGO]==CRYPTO_OLD_ID["sha256"] and old_doc["schema"]=="TRNM-W1-LIFETIME-CURRENT-LOCK-TRANSITION4","historical V4 exact twenty source proof differs")
 # Verify current all nontransition source bytes independently again.
 for n,b in sources.items():
  if n not in (LOCK,STORE,CRYPTO_CARGO):require(v2.read_regular(root,n,v2.MAX_BYTES)==b,"current V5 unchanged selected source differs "+n)
 require(transition(root,v2)==(doc,old,current,old_store,current_store,old_crypto,current_crypto),"current V5 lock/Store source interval changed")
 actual,actual_pins=dict(sources),dict(pins);actual[LOCK]=current;actual_pins[LOCK]=CURRENT_ID["sha256"];actual[STORE]=current_store;actual_pins[STORE]=STORE_CURRENT_ID["sha256"];actual[CRYPTO_CARGO]=current_crypto;actual_pins[CRYPTO_CARGO]=CRYPTO_CURRENT_ID["sha256"]
 return prior,legacy,contract,actual,actual_pins,doc
def report(root=ROOT,raw=None):
 v4,v3,v2=prior_reader(root);original=v3.report.__globals__;context=dict(original)
 context.update(load=load,SCHEMA=SCHEMA,TRANSITION=TRANSITION,TRANSITION_SHA=TRANSITION_SHA)
 build=FunctionType(v3.report.__code__,context,"current_v5_report",v3.report.__defaults__)
 result=build(root,raw);require(v3.report.__globals__ is original,"historical V3 report context changed")
 result["previous_store_transition"]=json.loads(v2.read_regular(root,v4.TRANSITION,128*1024))["store_transition"]
 result["current_source_transition"]=result["current_lock_transition"]["store_transition"]
 result["current_crypto_cargo_transition"]=result["current_lock_transition"]["crypto_cargo_transition"]
 require(result["schema"]==SCHEMA and result["qualification"]==QUALIFICATION,"V5 observation/qualification differs")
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
  import sys
  print(json.dumps({"schema":SCHEMA,"status":"REFUSED","error":str(e),"qualification":QUALIFICATION}),file=sys.stderr);return 2
 return 0
if __name__=="__main__":raise SystemExit(main())
