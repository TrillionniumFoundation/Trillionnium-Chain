#!/usr/bin/env python3
"""Exact current V7 root correspondence; sole reviewed current lock transition."""
import argparse,hashlib,json,sys,tomllib,tempfile
from pathlib import Path
from contextlib import contextmanager
import pq_root_dependency_register as frozen
import pq_root_dependency_register_current_v6 as predecessor
from pq_source_reader import SourceReadError,read_regular
SCHEMA="trnm-pq-root-register-current-result-v7"
MAP_SCHEMA="trnm-pq-root-source-correspondence-current-v7"
DEFAULT_MAP="config/pon/pq-root-source-correspondence-current-v7.json"
EXPECTED_MAP_SHA256='011f1d01cc48ac604f8a537fcbd0e2a0cb1dd1aa1deb979c52b4dc32ec27e10a'
EXPECTED_CURRENT_FILES_SHA256='e232300dc8aaa3e502fcd02640e60f3a90586863716c10e65429d6b273d5381b'
FROZEN_MANIFEST_SHA256=predecessor.FROZEN_MANIFEST_SHA256
FROZEN_IDENTITY=predecessor.FROZEN_IDENTITY
QUALIFICATION=predecessor.QUALIFICATION
CHANGED=frozenset(("trillionnium/Cargo.lock",))
LOCK=next(iter(CHANGED))
OLD_LOCK_FIXTURE="tests/fixtures/w1-lifetime-current-v4-lock-d0d9/Cargo.lock"
OLD_LOCK_ID={'bytes': 42774, 'sha256': '1dc203690b40add73f5cb5a518d4a539af5394e2fe71d8371823947017d40af2', 'git_blob': 'd48cfec61085e31989fe9198e8e013182d430e03'}
CURRENT_LOCK_ID={'bytes': 42774, 'sha256': '7e8cca8e3ffefe3892a2e896f5d518b9fce22ecbf696e54a6ea9b757e78a03ae', 'git_blob': '6427d6a15c34747ca49768ef271b6fd102e67e4f'}
MAX_BYTES=frozen.MAX_BYTES
def sha(data):return hashlib.sha256(data).hexdigest()
def canonical(value):return json.dumps(value,sort_keys=True,separators=(",",":")).encode()
def identity(raw):return {"bytes":len(raw),"sha256":sha(raw),"git_blob":hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()}
def metadata(root):
 map_raw=read_regular(root,DEFAULT_MAP,MAX_BYTES);frozen.require(sha(map_raw)==EXPECTED_MAP_SHA256,"V7 root current map reviewed identity differs")
 m=frozen.strict_json(map_raw);frozen.fields(m,("schema","status","frozen_register","previous_correspondence","current_source_files_sha256","current_source_snapshot_sha256","reviewed_transition","qualification"),"current root V7 map")
 frozen.require(m["schema"]==MAP_SCHEMA and m["status"]=="HOLD","wrong current root V7 namespace")
 frozen.exact(m["frozen_register"],FROZEN_IDENTITY,"frozen root identity");frozen.exact(m["qualification"],QUALIFICATION,"qualification")
 prior_raw=read_regular(root,predecessor.DEFAULT_MAP,MAX_BYTES);frozen.require(sha(prior_raw)==predecessor.EXPECTED_MAP_SHA256,"immutable prior root V6 correspondence differs")
 prior=frozen.strict_json(prior_raw);frozen.exact(prior["frozen_register"],FROZEN_IDENTITY,"prior root V6 frozen identity");frozen.exact(prior["qualification"],QUALIFICATION,"prior root V6 qualification")
 frozen.require(prior["schema"]==predecessor.MAP_SCHEMA and prior["status"]=="HOLD" and prior["current_source_snapshot_sha256"]==predecessor.EXPECTED_CURRENT_FILES_SHA256 and sha(canonical(prior["current_source_files_sha256"]))==predecessor.EXPECTED_CURRENT_FILES_SHA256,"prior root V6 historical snapshot differs")
 frozen.exact(m["previous_correspondence"],{"path":predecessor.DEFAULT_MAP,"sha256":predecessor.EXPECTED_MAP_SHA256,"source_snapshot_sha256":predecessor.EXPECTED_CURRENT_FILES_SHA256},"prior V6 map identity")
 before,after=prior["current_source_files_sha256"],m["current_source_files_sha256"]
 frozen.require(set(before)==set(after)==set(frozen.SOURCE_PATHS) and len(after)==46 and sha(canonical(after))==m["current_source_snapshot_sha256"]==EXPECTED_CURRENT_FILES_SHA256,"V7 exact current46 source roster/snapshot differs")
 transition=m["reviewed_transition"];frozen.fields(transition,("changed_paths","unchanged_path_count","prior_source_records_are_current_acceptance","source_revision_bound"),"V7 root transition")
 frozen.require({p for p in after if after[p]!=before[p]}==CHANGED==set(transition["changed_paths"]) and transition["unchanged_path_count"]==45 and transition["prior_source_records_are_current_acceptance"] is False and transition["source_revision_bound"] is False,"V7 root current sole lock transition differs")
 old=read_regular(root,OLD_LOCK_FIXTURE,MAX_BYTES);cur=read_regular(root,LOCK,MAX_BYTES)
 frozen.exact(identity(old),OLD_LOCK_ID,"V7 historical exact shared V6 lock");frozen.exact(identity(cur),CURRENT_LOCK_ID,"V7 current exact lock")
 frozen.exact(transition["changed_paths"][LOCK],{"previous":OLD_LOCK_ID,"current":CURRENT_LOCK_ID},"V7 exact lock transition identity")
 a,b=tomllib.loads(old.decode()),tomllib.loads(cur.decode());x=[z for z in a["package"] if z["name"]=="serde_json" and z["version"]=="1.0.149"];y=[z for z in b["package"] if z["name"]=="serde_json" and z["version"]=="1.0.157"]
 frozen.require(len(x)==len(y)==1 and set(x[0])==set(y[0]) and all(x[0][k]==y[0][k] for k in x[0] if k not in ("version","checksum")),"V7 exact serde security package transition differs")
 a["package"][a["package"].index(x[0])]=y[0];frozen.require(a==b,"V7 root unreviewed lock dependency graph difference")
 return m,prior,map_raw,prior_raw,old,cur
@contextmanager
def historical_v6_root(root):
 m,prior,map_raw,prior_raw,old,cur=metadata(root)
 paths=set(frozen.SOURCE_PATHS)|{frozen.DEFAULT_MANIFEST,predecessor.DEFAULT_MAP,predecessor.predecessor.DEFAULT_MAP,predecessor.predecessor.predecessor.DEFAULT_MAP}
 with tempfile.TemporaryDirectory(prefix="pq-root-v7-historical-v6-") as temp:
  dest=Path(temp);before={}
  for n in sorted(paths):
   z=old if n==LOCK else read_regular(root,n,MAX_BYTES);before[n]=z
   p=dest/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(z)
  frozen.require(all((dest/n).read_bytes()==z for n,z in before.items()),"historical root V6 exact fixture materialization differs")
  yield dest
  frozen.require(all((dest/n).read_bytes()==z for n,z in before.items()),"historical root V6 fixture interval changed")
def inspect(root):
 root=Path(root)
 try:
  m,prior,map_raw,prior_raw,old,cur=metadata(root)
  with historical_v6_root(root) as dest:
   result=predecessor.inspect(dest);frozen.require(result["source_files_sha256"]==prior["current_source_files_sha256"] and result["schema"]==predecessor.SCHEMA and result["actual_lifetime_failure_bound"] is None,"historical V6 exact root source proof differs")
  observed={}
  for n,h in sorted(m["current_source_files_sha256"].items()):
   z=read_regular(root,n,MAX_BYTES);observed[n]=sha(z);frozen.require(observed[n]==h,"V7 current root source differs "+n)
  frozen.require(metadata(root)==(m,prior,map_raw,prior_raw,old,cur),"V7 root source/metadata interval changed")
  result.update({"schema":SCHEMA,"manifest_sha256":FROZEN_MANIFEST_SHA256,"source_files_checked":True,"source_binding_scope":"declared-root-component-files-only","frozen_register":FROZEN_IDENTITY,"source_files_sha256":observed,"current_source_correspondence":{"schema":MAP_SCHEMA,"map_sha256":EXPECTED_MAP_SHA256,"source_snapshot_sha256":EXPECTED_CURRENT_FILES_SHA256,"reviewed_changed_paths":[LOCK],"source_files_checked":True,"source_revision_bound":False},"note":"Current declared bytes only; prior V6 root source history and security lock source transition retained separately. No theorem, deployment, cryptographic or Git revision qualification."})
  return result
 except (SourceReadError,frozen.BudgetError,KeyError,TypeError,ValueError) as error:raise frozen.RegisterError(str(error)) from error
def main():
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument("--root",type=Path,default=Path(__file__).resolve().parents[2]);args=parser.parse_args()
 try:value=inspect(args.root)
 except (frozen.RegisterError,OSError,ValueError) as error:print(json.dumps({"schema":SCHEMA,"status":"REFUSE","reason":str(error)},sort_keys=True),file=sys.stderr);return 2
 print(json.dumps(value,sort_keys=True));return 0
if __name__=="__main__":sys.exit(main())
