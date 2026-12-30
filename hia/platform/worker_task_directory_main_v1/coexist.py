"""Finite current successor for the retained child parser plus task enumeration.

The old publisher and caller hash remain unchanged. This module validates the
real b542 caller and the complete reversible task-directory delta, then binds
the actual current source union and uses the original callable emission and
literal 37-row Rust-loader format. It never runs a historical publisher in a
projected checkout and never changes another module's ROOT or globals.
"""
from __future__ import annotations
import argparse,json,re,traceback
from pathlib import Path
from . import contract as c,publish
from .native_build import save
from hia.platform.worker_proc_children_consumer_v1 import publish as old

def child_sources(context):
 root,head=context[:2]
 c.require(old.ROOT==root and Path(old.__file__).resolve()==root/old.PREFIX/"publish.py","genuine current retained module")
 names=old.loader_sources(c.read(root/old.LOADER)[0])
 c.require(len(names)==37 and set(names)<=set(c.SOURCES),"all original child sources in the new current union")
 c.task_directory_caller_contract(c.read(root/old.CALLER)[0])
 prior=c.git(root,"show",c.BASE+":"+old.CALLER)
 receipt=old.caller_contract(prior)
 c.require(receipt=={"original_child_scan_sha256":old.CHILD_SCAN_SHA256,"original_ownership_sha256":old.OWNERSHIP_SHA256},"real parent retains original scan and ownership")
 # The new scan must remain outside the old publication domain.
 refused=False
 try:old.caller_contract(c.read(root/old.CALLER)[0])
 except ValueError:refused=True
 c.require(refused,"new directory selector must not be mislabeled as the old exact scan")
 return names

def render_child_files(snapshot,archive):
 names=old.SOURCES
 sources={n:{k:snapshot["sources"][n][k] for k in ("bytes","sha256")} for n in names}
 old.inspect_archive(archive)
 return {old.NATIVE+old.MANIFEST:old.manifest_bytes(sources,archive),old.NATIVE+old.HEX:archive.hex().encode()}

def _verify_child(context):
 root,head=context[:2];before=c.capture(context);child_sources(context)
 raw=c.read(root/old.NATIVE/old.HEX)[0]
 c.require(len(raw)==old.ARCHIVE["bytes"]*2 and re.fullmatch(rb"[0-9a-f]+",raw) is not None,"complete original child archive")
 files=render_child_files(before,bytes.fromhex(raw.decode()));states={}
 for name,value in files.items():
  actual,row=c.read(root/name)
  c.require(actual==value and row["mode"]==0o644,"current child publication")
  oid=__import__("hashlib").sha1(b"blob "+str(len(actual)).encode()+b"\0"+actual).hexdigest()
  c.require(c.git(root,"ls-tree","-z",head,"--",name)==("100644 blob "+oid+"\t"+name+"\0").encode(),"committed current child output")
  states[name]=row
 c.unchanged(context,before)
 c.require(all(c.read(root/n)[1]==s for n,s in states.items()),"child output physical interval")
 return {"sources":{n:{k:before["sources"][n][k] for k in ("bytes","sha256")} for n in c.SOURCES},
 "source_modes":{n:before["sources"][n]["mode"] for n in c.SOURCES},
 "outputs":{n:c.identity(v) for n,v in files.items()},"output_modes":{n:0o644 for n in files},
 "native":old.inspect_archive(bytes.fromhex(raw.decode())),"original_loader_source_count":37,
 "original_current_reader_accepts_new_scan":False,"finite_source_parent":c.BASE,"source_state":before,"head":head,"source_epoch":c.SOURCE_EPOCH,
 "committed_sources_verified":True,"committed_outputs_verified":True,"ordinary_worker_execution_claimed":False,
 "native_execution_repeated_by_this_verifier":False}

def _build_child(context,compiler,output):
 root,head=context[:2];compiler,output=map(Path,(compiler,output))
 c.fresh_output(output,context);before=c.capture(context);names=child_sources(context)
 c.require(output.is_absolute() and output.resolve()==output and not output.exists() and not output.is_relative_to(root),"fresh external child output")
 compiler_before=c.read(compiler)[1];c.require({k:compiler_before[k] for k in ("bytes","sha256")}==c.COMPILER,"pinned child compiler")
 output.mkdir(mode=0o700)
 report={"schema":"trnm.worker-task-directory-main.current-child-publication.v1","status":"FAIL","head":head,"source_before":before,"installed":False,"ordinary_worker_executed":False,"original_publisher_unchanged":True}
 try:
  c.require(old.native.ROOT==root,"original callable belongs to the actual current root")
  built=old.native.build(output/"native",compiler=compiler,root=root)
  c.require(built["status"]=="PASS_STATIC_BUILD" and built["original_declarations_sha256"]==old.native.ORIGINAL_DECLARATIONS,"original callable native production")
  for name,pin in built["source_map"].items():c.require(name in c.SOURCES and pin=={k:before["sources"][name][k] for k in ("bytes","sha256")},"complete original callable input: "+name)
  archive=c.read(output/"native"/old.native.ARCHIVE)[0];files=render_child_files(before,archive);rows={}
  for name,raw in files.items():
   path=output/"publication"/name;path.parent.mkdir(parents=True,exist_ok=True);rows[name]=save(path,raw)
   c.require(c.read(path)[0]==raw and c.read(path)[1]["mode"]==0o644,"child candidate readback")
  c.unchanged(context,before);c.require(c.read(compiler)[1]==compiler_before,"child compiler interval")
  report.update(status="PASS_CURRENT_CHILD_PUBLICATION_WITH_FINITE_TASK_DIRECTORY_RELATION",source_after=c.capture(context),candidates=rows,
   native=old.inspect_archive(archive),original_loader_source_count=len(names),
   original_receipt={"path":str(output/"native/result.json"),**c.identity(c.read(output/"native/result.json")[0])})
  return report
 except BaseException:
  report["error"]=traceback.format_exc();raise
 finally:save(output/"report.json",c.encoded(report))

def verify_child(root,head,baseline_root,source_parent_root,incoming_root,publication_parent_root,subreaper_root,
 *,bounded_root,arm_child_root,subreaper_parent_root,node_parent_root,predecessor_root):
 return _verify_child(c.context_arguments(root,head,baseline_root,source_parent_root,incoming_root,publication_parent_root,subreaper_root,
 bounded_root=bounded_root,arm_child_root=arm_child_root,subreaper_parent_root=subreaper_parent_root,
 node_parent_root=node_parent_root,predecessor_root=predecessor_root))

def verify_existing(root,head,baseline_root,source_parent_root,incoming_root,publication_parent_root,subreaper_root,
 *,bounded_root,arm_child_root,subreaper_parent_root,node_parent_root,predecessor_root):
 """The shared publication reader consumes exactly the two current child files."""
 return verify_child(root,head,baseline_root,source_parent_root,incoming_root,publication_parent_root,subreaper_root,
 bounded_root=bounded_root,arm_child_root=arm_child_root,subreaper_parent_root=subreaper_parent_root,
 node_parent_root=node_parent_root,predecessor_root=predecessor_root)

def verify_composition(context):
 before=c.capture(context)
 directory=publish._verify(context);child=_verify_child(context)
 c.require(not set(directory["outputs"])&set(child["outputs"]),"independent directory/child outputs")
 c.unchanged(context,before)
 return {"directory":directory,"child":child,"source_state":before,"file_count":5,"native_archive_count":2,
 "whole_worker_qualified":False,"physical_aarch64":False,"ordinary_worker_execution_claimed":False,
 "production_activation":False}

def build_child(root,head,baseline_root,source_parent_root,incoming_root,publication_parent_root,subreaper_root,
 output,compiler,*,bounded_root,arm_child_root,subreaper_parent_root,node_parent_root,predecessor_root):
 return _build_child(c.context_arguments(root,head,baseline_root,source_parent_root,incoming_root,publication_parent_root,subreaper_root,
 bounded_root=bounded_root,arm_child_root=arm_child_root,subreaper_parent_root=subreaper_parent_root,
 node_parent_root=node_parent_root,predecessor_root=predecessor_root),compiler,output)

def main():
 parser=argparse.ArgumentParser(description=__doc__);c.add_source_arguments(parser)
 for key in ("compiler","output"):parser.add_argument("--"+key,required=True,type=Path)
 a=parser.parse_args();r=_build_child(c.arguments_from_cli(a),a.compiler,a.output)
 print(json.dumps({"status":r["status"],"output":str(a.output)}))
if __name__=="__main__":main()

def composition_binding(value):
 c.require(type(value)is dict and set(value)=={"directory","child","source_state","file_count","native_archive_count",
 "whole_worker_qualified","physical_aarch64","ordinary_worker_execution_claimed","production_activation"},"complete current composition")
 result=__import__("copy").deepcopy(value)
 result["source_state"]=c.binding_snapshot(value["source_state"])
 for key in ("directory","child"):
  result[key]["source_state"]=c.binding_snapshot(value[key]["source_state"])
 return result
def same_composition(left,right):
 return c.same(composition_binding(left),composition_binding(right))
