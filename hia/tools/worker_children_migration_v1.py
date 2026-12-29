"""Finite metadata authority for the published ordinary Worker child-list caller."""
from pathlib import Path
import copy
import hashlib
import json
import os
import re
import stat
import subprocess

ROOT=Path(__file__).resolve().parents[2]
OWNER="worker-agent/proc-children"
REGISTRY="config/hia-migration-additions-v2.json"
SIDECAR="config/hia-migration-worker-children-v1.json"
SIDECAR_IDENTITY={"bytes":6436,"sha256":"c74a2099a456583b2948bfe30141d02eab40901522b081031f45738dc07e1500"}
CP7="077571a9a85f6ef8901c62e782a8f1ff44a630c3"
CP7_TREE="c564b879f938ad7e91767b55751c879b9909f89a"
WORKER="92bb1ffc7bae2567ec53fc2da89fb618e920a473"
WORKER_TREE="e80f77025317dffda2c9063089aa94f8569b5d76"
SCOPE={"source_registration_only":True,"native_source_count_change":0,"native_foundation_count_change":0,"retired_package_count_change":0,"ordinary_worker_execution_qualified":False,"node_integration_complete":False,"whole_chain_native":False,"production_activation":False}
def need(ok,message):
 if not ok:raise ValueError("Worker child-list migration: "+message)
def encoded(value):return (json.dumps(value,sort_keys=True,indent=2)+"\n").encode()
def identity(raw):return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def unique(pairs):
 value=dict(pairs);need(len(value)==len(pairs),"duplicate JSON field");return value
def parse(raw):
 try:return json.loads(raw,object_pairs_hook=unique)
 except (UnicodeDecodeError,json.JSONDecodeError) as error:raise ValueError("Worker child-list migration: invalid JSON") from error
def file_state(value):return tuple(getattr(value,k) for k in ("st_dev","st_ino","st_mode","st_nlink","st_uid","st_gid","st_size","st_mtime_ns","st_ctime_ns"))
def read(root,name):
 path=root/name;need(path.resolve(strict=True)==path,"aliased source path")
 fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
 try:
  before=os.fstat(fd);need(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and before.st_size<=4<<20,"source type, links or extent")
  with os.fdopen(os.dup(fd),"rb") as stream:raw=stream.read()
  need(file_state(os.fstat(fd))==file_state(before) and file_state(path.lstat())==file_state(before) and len(raw)==before.st_size,"source changed during read")
  return raw,{**identity(raw),"mode":stat.S_IMODE(before.st_mode),"state":file_state(before)}
 finally:os.close(fd)
def git(root,*args):
 result=subprocess.run(["git","--no-replace-objects","--no-lazy-fetch",*args],cwd=root,env=dict(os.environ,GIT_OPTIONAL_LOCKS="0",GIT_NO_REPLACE_OBJECTS="1",GIT_NO_LAZY_FETCH="1"),capture_output=True,timeout=120)
 need(result.returncode==0,"genuine committed source unavailable: "+repr(args));return result.stdout

CALLERS=tuple(["hia/platform/worker_proc_children_consumer_v1/binding.rs","hia/platform/worker_proc_children_consumer_v1/coexist.py","hia/platform/worker_proc_children_consumer_v1/publish.py","hia/platform/worker_proc_children_consumer_v1/qualify.py","hia/platform/worker_proc_children_consumer_v1/CONTRACT.md","hia/tests/test_worker_proc_children_consumer.py","hia/tests/test_worker_proc_children_coexist.py","trillionnium/crates/trnm-worker-agent/Cargo.toml","trillionnium/crates/trnm-worker-agent/build.rs","trillionnium/crates/trnm-worker-agent/build_worker_proc_children.rs","trillionnium/crates/trnm-worker-agent/src/main.rs","trillionnium/crates/trnm-worker-agent/src/command_runtime_exec.rs","trillionnium/crates/trnm-worker-agent/src/command_runtime_proc_children_hia.rs","trillionnium/crates/trnm-worker-agent/src/command_runtime_proc_children_tests.rs"])
RETAINED=tuple(["hia/platform/worker_proc_children_callable_v1/CONTRACT.md","hia/platform/worker_proc_children_callable_v1/static_build.py","hia/platform/worker_proc_children_callable_v1/binding.rs","hia/platform/worker_proc_children_callable_v1/worker_proc_children.h","hia/tests/test_worker_proc_children_callable.py","hia/tests/c_worker_proc_children_callable.c","hia/tests/rust_worker_proc_children_callable.rs"])
EXTERNAL=tuple(name for name in CALLERS if name.startswith('trillionnium/'))
def array_span(text,start,key):
 decoder=json.JSONDecoder();i=start
 while text[i] in " \r\n\t":i+=1
 need(text[i]=="{","exact JSON object");i+=1
 while True:
  while text[i] in " \r\n\t":i+=1
  need(text[i]!="}","missing object field "+key)
  name,j=decoder.raw_decode(text,i);need(type(name) is str,"JSON key");i=j
  while text[i] in " \r\n\t":i+=1
  need(text[i]==":","JSON key/value separator");i+=1
  while text[i] in " \r\n\t":i+=1
  begin=i;_,end=decoder.raw_decode(text,i)
  if name==key:return begin,end
  i=end
  while text[i] in " \r\n\t":i+=1
  need(text[i]==",","missing object field "+key);i+=1
def append_callers(raw,owner,added):
 text=raw.decode();start,_=array_span(text,0,"caller_extensions");begin,end=array_span(text,start,owner)
 need(text[begin]=="[" and text[end-1]=="]","exact caller list span")
 closing=text.rfind("\n",begin,end-1);need(closing>=begin,"existing multiline caller list")
 indent=text[closing+1:end-1];need(not indent.strip(),"actual closing indentation")
 prior=text[begin:end-1].rstrip()
 new=prior+"".join(",\n"+indent+"  "+json.dumps(name) for name in added)+"\n"+indent+"]"
 result=text[:begin]+new+text[end:]
 need(result[:begin]==text[:begin] and result[begin+len(new):]==text[end:],"all other registry bytes retained")
 return result.encode()

def validate_manifest(raw):
 value=parse(raw)
 need(identity(raw)==SIDECAR_IDENTITY and encoded(value)==raw,"exact canonical versioned relation")
 return validate_value(value)
def validate_value(value):
 need(type(value) is dict and set(value)=={"schema","component","base_registry","current_registry","retained_callers","caller_extensions","source_reference","scope"},"relation field roster")
 need(value["schema"]=="trnm.hia.migration.worker-children-callers.v1" and value["component"]==OWNER,"exact relation schema and owner")
 need(type(value["retained_callers"]) is list and value["retained_callers"]==list(RETAINED) and type(value["caller_extensions"]) is list and value["caller_extensions"]==list(CALLERS),"exact retained and additive caller order")
 need(encoded(value["scope"])==encoded(SCOPE),"source-only scope")
 base=value["base_registry"];current=value["current_registry"];reference=value["source_reference"]
 need(type(base) is dict and set(base)=={"commit","path","bytes","sha256","git_blob"} and base["commit"]==CP7 and base["path"]==REGISTRY,"genuine prior registry fields")
 need({k:base[k] for k in ("bytes","sha256")}=={"bytes":402569,"sha256":"de99d5a1fcb7a012fa0d0278def7e6efa0530ed07b87c84d0fad025450fd8386"} and type(base["bytes"]) is int and re.fullmatch("[0-9a-f]{40}",base["git_blob"] or "") is not None,"exact prior registry identity")
 need(encoded(current)==encoded({"path":REGISTRY,"bytes":403516,"sha256":"e6617a4bd6b6958d8da741aede2637bdff257fd6acf17eb07f2358d14f4cab78"}),"exact current registry identity")
 need(type(reference) is dict and set(reference)=={"commit","tree","paths"} and reference["commit"]==WORKER and reference["tree"]==WORKER_TREE and type(reference["paths"]) is dict and set(reference["paths"])==set(CALLERS),"exact genuine W source roster")
 for row in reference["paths"].values():
  need(type(row) is dict and set(row)=={"bytes","sha256","git_blob","git_mode"} and type(row["bytes"]) is int and 0<=row["bytes"]<=4<<20,"source identity fields")
  need(type(row["sha256"]) is str and re.fullmatch("[0-9a-f]{64}",row["sha256"]) is not None and type(row["git_blob"]) is str and re.fullmatch("[0-9a-f]{40}",row["git_blob"]) is not None and row["git_mode"] in ("100644","100755"),"source hash or Git mode")
 return value
def external_witnesses():
 return {OWNER:EXTERNAL}
def validate_relation(root=ROOT,extra=None):
 root=Path(root).absolute();need(root.resolve(strict=True)==root and root.is_dir(),"canonical current root")
 sidecar,side_state=read(root,SIDECAR);value=validate_manifest(sidecar)
 current,current_state=read(root,REGISTRY)
 need(identity(current)=={k:value["current_registry"][k] for k in ("bytes","sha256")},"actual current registry identity")
 need(git(root,"rev-parse",CP7+"^{tree}").decode().strip()==CP7_TREE and git(root,"rev-parse",WORKER+"^{tree}").decode().strip()==WORKER_TREE,"genuine CP7 and W trees")
 old=git(root,"show",CP7+":"+REGISTRY)
 need(identity(old)=={k:value["base_registry"][k] for k in ("bytes","sha256")} and git(root,"rev-parse",CP7+":"+REGISTRY).decode().strip()==value["base_registry"]["git_blob"],"actual CP7 prior registry")
 prior=parse(old);observed=parse(current)
 need(prior["caller_extensions"][OWNER]==list(RETAINED),"prior seven caller entries")
 expected=copy.deepcopy(prior);expected["caller_extensions"][OWNER].extend(CALLERS)
 need(encoded(observed)==encoded(expected) and append_callers(old,OWNER,CALLERS)==current,"complete registry differs beyond the exact fourteen caller append")
 if extra is not None:need(encoded(extra)==encoded(observed),"caller-supplied registry differs from actual bytes")
 entries={}
 for record in git(root,"ls-tree","-z",WORKER,"--",*CALLERS).split(b"\0"):
  if not record:continue
  fields,name=record.split(b"\t",1);mode,kind,oid=fields.decode().split()
  need(kind=="blob","genuine regular W source");entries[name.decode()]={"git_mode":mode,"git_blob":oid}
 need(set(entries)==set(CALLERS),"complete actual W tree roster")
 captured={SIDECAR:side_state,REGISTRY:current_state}
 for name in CALLERS:
  row=value["source_reference"]["paths"][name];need(entries[name]=={k:row[k] for k in ("git_mode","git_blob")},"actual W tree source identity: "+name)
  raw=git(root,"cat-file","blob",row["git_blob"]);physical,captured[name]=read(root,name)
  need(identity(raw)=={k:row[k] for k in ("bytes","sha256")} and physical==raw,"current caller is not genuine W source: "+name)
  need(captured[name]["mode"]==(0o755 if row["git_mode"]=="100755" else 0o644),"current caller source mode: "+name)
 need(all(read(root,name)[1]==before for name,before in captured.items()),"complete metadata/caller interval changed")
 return value
