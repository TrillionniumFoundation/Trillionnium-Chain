"""Exact configuration refusals and nonexecuted ELF controls for current profiles."""
from __future__ import annotations
import json,os,struct
from pathlib import Path
from unittest.mock import patch
from . import common
from . import qualification_common as q
from hia.platform.worker_journal_write.contract import elf
CARGO_FAILURES={
 "task_lock":(b"requires --features worker-task-lock-candidate",b"unsupported Worker task-lock"),
 "ack_append":(b"requires --features worker-task-state-candidate",b"unsupported Worker Ack append"),
 "log_append":(b"requires --features worker-task-state-candidate",b"unsupported Worker Log append profile"),
 "ingress_flush_update":(b"requires --features worker-task-state-candidate",b"unsupported Worker ingress update profile"),
}
SOURCE_FAILURES={
 "task_lock":b"native Worker task-lock source/artifact identity differs",
 "ack_append":b"native Worker Ack append source/artifact identity differs",
 "log_append":b"native Worker Log append source/artifact identity differs",
 "ingress_flush_update":b"native ingress input identity differs",
}
HIA_INPUTS={
 "task_lock":"hia/src/worker_agent/task_lock_path.hepta",
 "ack_append":"hia/src/worker_agent/journal_ack_record_encode.hepta",
 "log_append":"hia/src/worker_agent/journal_log_record_encode.hepta",
 "ingress_flush_update":"hia/platform/worker_ingress_flush_update/update.hepta",
}
def copy_source(root,expected):
 for name,wanted in sorted(expected.items()):
  path=Path(name)
  q.require(name and not path.is_absolute() and all(part not in ("",".","..") for part in path.parts),"Unsafe copied source")
  raw=q.read(q.ROOT/name);q.require(q.identity(raw)==wanted,"Copied source changed")
  common.write(root/name,raw)
def configuration_controls(commands,cargo,targets,base_env,script,produced,profiles):
 source_before=q.sources();script_before=q.file_identity(script)
 records=[]
 for profile in common.PROFILES:
  key,_=q.SELECTORS[profile]
  for kind,mode,value,diagnostic in (
   ("missing-feature","default","selfhost",CARGO_FAILURES[profile][0]),
   ("unknown-profile","feature-unselected","unknown",CARGO_FAILURES[profile][1])):
   selected=q.selected_environment(base_env,mode,Path(targets)/mode);selected[key]=value
   if profile=="log_append" and kind=="unknown-profile":selected[q.SELECTORS["ack_append"][0]]="selfhost"
   q.retained.rust_tools.check_cargo_context(q.WORKSPACE,selected)
   with patch.object(q.ack,"features",q.features):args=q.ack.cargo_argv(cargo,Path(targets)/mode,mode)
   observed=commands.run(profile+"-"+kind,args,env=selected,cwd=q.WORKSPACE,succeeds=False)
   q.require(observed.returncode!=0 and diagnostic in observed.stderr and not commands.records[-1]["timed_out"],
             "Ordinary Cargo selection refused for another reason")
   records.append({"profile":profile,"kind":kind,"status":"PASS","exit_code":observed.returncode,
                   "required_diagnostic":diagnostic.decode(),"actual_command":commands.records[-1]["directory"]})
 # Ordinary Log selection explicitly requires the same Ack owner.
 selected=q.selected_environment(base_env,"feature-unselected",Path(targets)/"feature-unselected")
 selected[q.SELECTORS["log_append"][0]]="selfhost"
 with patch.object(q.ack,"features",q.features):args=q.ack.cargo_argv(cargo,Path(targets)/"feature-unselected","feature-unselected")
 observed=commands.run("log-missing-shared-owner",args,env=selected,cwd=q.WORKSPACE,succeeds=False)
 diagnostic=b"native Worker Log append requires the shared Ack selfhost owner"
 q.require(observed.returncode!=0 and diagnostic in observed.stderr,"Log did not refuse missing shared Ack")
 records.append({"profile":"log_append","kind":"missing-shared-owner","status":"PASS",
                 "required_diagnostic":diagnostic.decode(),"actual_command":commands.records[-1]["directory"]})
 root=commands.output/"source-refusals";root.mkdir()
 copied=root/"source";copied.mkdir()
 expected=dict(source_before);copy_source(copied,expected)
 for name in (name for files in common.PUBLICATION.values() for name in files):
  rel=common.CURRENT_REL+"/"+name
  if rel not in expected:
   raw=q.read(q.ROOT/rel);common.write(copied/rel,raw);expected[rel]=q.identity(raw)
 crate=copied/common.BOUNDARY_REL
 for profile in common.PROFILES:
  key,_=q.SELECTORS[profile]
  selected={k:v for k,v in base_env.items() if not (k.startswith("TRNM_") and k.endswith("_PROFILE"))}
  selected.update({key:"selfhost","CARGO_MANIFEST_DIR":str(crate),"HOST":"x86_64-unknown-linux-gnu",
   "TARGET":"x86_64-unknown-linux-gnu","CARGO_CFG_TARGET_OS":"linux","CARGO_CFG_TARGET_ARCH":"x86_64",
   "CARGO_CFG_TARGET_ENDIAN":"little","CARGO_CFG_TARGET_POINTER_WIDTH":"64",
   "CARGO_FEATURE_TASK_LOCK_CANDIDATE":"1","CARGO_FEATURE_CANDIDATE":"1"})
  if profile=="log_append":selected[q.SELECTORS["ack_append"][0]]="selfhost"
  paths=[("hia",HIA_INPUTS[profile],SOURCE_FAILURES[profile]),
         ("archive",common.CURRENT_REL+"/"+profile+"_selfhost.hex",SOURCE_FAILURES[profile]),
         ("current-producer","hia/platform/worker_profiles_current_v1/"+profile+".py",SOURCE_FAILURES[profile]),
         ("current-adapter",common.BOUNDARY_REL+"/"+profile+"_current_build.rs",SOURCE_FAILURES[profile])]
  if profile in ("task_lock","ack_append"):
   paths.append(("linker-layout",common.CURRENT_REL+"/"+profile+"_sections.ld",SOURCE_FAILURES[profile]))
  if profile=="log_append":
   paths.extend((
    ("shared-ack-archive",common.CURRENT_REL+"/ack_append_selfhost.hex",SOURCE_FAILURES[profile]),
    ("shared-ack-layout",common.CURRENT_REL+"/ack_append_sections.ld",SOURCE_FAILURES[profile]),
    ("shared-ack-manifest",common.CURRENT_REL+"/ack_append_source.json",b"Log append shared Ack manifest identity differs")))
  if profile=="ingress_flush_update":
   paths.append(("generator","hia/platform/worker_ingress_flush_update/authoring/generate_update.py",SOURCE_FAILURES[profile]))
  for kind,name,diagnostic in paths:
   q.require(name in expected,"Mutation target is outside declared source/publication closure")
   path=copied/name;original=q.read(path);q.require(original,"Empty mutation target")
   changed=bytes([original[0]^1])+original[1:]
   case=root/(profile+"-"+kind);case.mkdir();common.write(case/"mutation.raw",changed)
   output=case/"out";output.mkdir();selected["OUT_DIR"]=str(output)
   path.write_bytes(changed)
   try:
    observed=commands.run(profile+"-stale-"+kind,[script],env=selected,cwd=crate,succeeds=False)
    q.require(observed.returncode!=0 and diagnostic in observed.stderr and not commands.records[-1]["timed_out"],
              "Current build script refused for another reason")
    q.require(not tuple(output.iterdir()) and q.read(path)==changed,"Stale input staged output or changed the refusal copy")
    records.append({"profile":profile,"kind":"stale-"+kind,"status":"PASS",
     "path":name,"original":q.identity(original),"mutation":q.identity(changed),"staged_outputs":[],
     "required_diagnostic":diagnostic.decode(),"actual_command":commands.records[-1]["directory"]})
   finally:
    path.write_bytes(original);q.require(q.read(path)==original,"Refusal copy restoration failed")
  output=root/(profile+"-unsupported-target");output.mkdir()
  selected.update(OUT_DIR=str(output),TARGET="aarch64-unknown-linux-gnu")
  observed=commands.run(profile+"-unsupported-target",[script],env=selected,cwd=crate,succeeds=False)
  diagnostic=b"requires x86_64-unknown-linux-gnu host and target"
  q.require(observed.returncode!=0 and diagnostic in observed.stderr and not tuple(output.iterdir())
            and not commands.records[-1]["timed_out"],"Unsupported target refusal changed")
  records.append({"profile":profile,"kind":"unsupported-target","status":"PASS","staged_outputs":[],
    "required_diagnostic":diagnostic.decode(),"actual_command":commands.records[-1]["directory"]})
 q.require({name:q.file_identity(copied/name) for name in expected}==expected,"Refusal copies did not restore exactly")
 q.require(q.sources()==source_before and q.file_identity(script)==script_before,"Refusal controls changed real source or script")
 result={"schema":"trnm.worker-current-four-profiles-refusals.v1","status":"PASS","cases":records,
         "all_four_profile_configuration_paths_checked":True,"copied_source_restored":True,
         "actual_source_and_build_script_unchanged":True,"mutated_products_executed":False,
         "ordinary_worker_executed_by_refusals":False}
 q.save(root/"result.json",result);return result
def elf_controls(commands,produced,decision_native,clock_native,profile):
 """Inspect changed copies only. No mutant is passed to a process launcher."""
 directory=commands.output/"elf-controls";directory.mkdir()
 path=Path(profile["actual_worker_path"]);raw=q.read(path);before=q.identity(raw)
 baseline=q.inspect(path,produced,decision_native,clock_native,"all-current","ordinary")
 header,sections,symbols,_=elf(raw)
 records=[]
 def check(label,changed,offset,old,new,diagnostic,inspector):
  mutant=directory/(label+".elf");common.write(mutant,changed)
  try:inspector(mutant)
  except (ValueError,AssertionError) as error:
   q.require(str(error)==diagnostic,"ELF control refused for another reason: "+label)
   message=str(error)
  else:raise ValueError("Changed native ELF was accepted: "+label)
  records.append({"case":label,"status":"PASS","original":before,"mutant":q.identity(changed),
    "offset":offset,"before_hex":old.hex(),"after_hex":new.hex(),"diagnostic":message,"executed":False})
 def patch_bytes(label,offset,new,diagnostic,inspector):
  old=raw[offset:offset+len(new)]
  q.require(len(old)==len(new) and old!=new,"ELF control did not change exact bytes")
  check(label,raw[:offset]+new+raw[offset+len(new):],offset,old,new,diagnostic,inspector)
 def hide(symbol,diagnostic,inspector):
  indexes=[i for i,row in enumerate(symbols(".symtab")) if row["name"]==symbol and row["section"]]
  q.require(len(indexes)==1,"ELF control lacks one native symbol")
  patch_bytes("missing-"+symbol,sections[".symtab"]["offset"]+24*indexes[0],bytes(4),diagnostic,inspector)
 lock=lambda p:q.retained.inspect_image(p,Path(produced)/"task_lock/native",True)
 journal=lambda p:q.log.inspect_image(p,Path(produced)/"log_append",True,True)
 ingress=lambda p:q.ingress.inspect_image(p,Path(produced)/"ingress_flush_update",True)
 for symbol in q.retained.PUBLIC:hide(symbol,"Ordinary Worker native task-lock exports are absent",lock)
 hide("wtl_path_hia","Final genuine HIA path symbol missing",lock)
 for symbol in sorted(q.ack.static_build.DEFINITIONS|q.log.static_build.DEFINITIONS):
  hide(symbol,"Final static Ack symbol is not unique: "+symbol,journal)
 hide(q.ingress.static_build.SYMBOL,"Native ingress entry is missing or duplicated in Worker",ingress)
 # Full HIA text, including the helper tail, is checked independently of symbol presence.
 for label,section,diagnostic,inspector in (
  ("task-lock-image-tail",".wtl_lock_rx","Final task-lock consumer changed lock instructions or cache position",lock),
  ("task-lock-cache-tail",".wtl_lock_rw","Final task-lock consumer changed lock instructions or cache position",lock),
  ("ack-reader-tail",".wja_read_rx","Ack Worker reader image or cache layout changed",journal),
  ("ack-cache-tail",".wja_read_rw","Ack Worker reader image or cache layout changed",journal)):
  row=sections[section];offset=row["offset"]+row["bytes"]-1
  patch_bytes(label,offset,bytes([raw[offset]^1]),diagnostic,inspector)
 for category,module,objects,inspector,diagnostic in (
  ("ack",q.ack.static_build,Path(produced)/"log_append/ack/objects",journal,"Final static consumer changed native text: "),
  ("log",q.log.static_build,Path(produced)/"log_append/objects",journal,"Final consumer changed genuine Log instructions: ")):
  linked=symbols(".symtab")
  for member,_ in module.MEMBERS:
   _,original,original_symbols,_=elf(q.read(objects/member))
   entry=module.TEXT_ENTRIES[member]
   left=[row for row in linked if row["name"]==entry and row["section"]]
   right=[row for row in original_symbols(".symtab") if row["name"]==entry and row["section"]]
   q.require(len(left)==len(right)==1,"Native full-text control entry differs")
   address=left[0]["value"]-right[0]["value"]+original[".text"]["bytes"]-1
   owners=[row for row in sections.values() if row["flags"]==6 and row["address"]<=address<row["address"]+row["bytes"]]
   q.require(len(owners)==1,"Full-text control lacks one section")
   offset=owners[0]["offset"]+address-owners[0]["address"]
   patch_bytes(category+"-"+member+"-tail",offset,bytes([raw[offset]^1]),diagnostic+member,inspector)
 info=baseline["ingress"]["text"];address=info["text_address"]+info["code"]["bytes"]-1
 owners=[row for row in sections.values() if row["flags"]==6 and row["address"]<=address<row["address"]+row["bytes"]]
 q.require(len(owners)==1,"Ingress control lacks one section");offset=owners[0]["offset"]+address-owners[0]["address"]
 patch_bytes("ingress-complete-text-tail",offset,bytes([raw[offset]^1]),
             "Complete native ingress entry/helper machine code differs in Worker",ingress)
 full=lambda p:q.inspect(p,produced,decision_native,clock_native,"all-current","ordinary")
 for name,diagnostic,inspector in (
  ("task-lock-path","Final genuine HIA path instruction bytes differ",lock),
  ("task-lock-adapter","Complete TaskLock adapter text differs after actual relocation",full)):
  region=[row for row in baseline["current_profile_load_regions"] if row["region"]==name]
  q.require(len(region)==1,"Missing complete TaskLock text region")
  offset=region[0]["file_offset"]+region[0]["bytes"]-1
  patch_bytes(name+"-complete-tail",offset,bytes([raw[offset]^1]),diagnostic,inspector)
 region=[row for row in baseline["current_profile_load_regions"] if row["region"]==".wtl_lock_rx"]
 q.require(len(region)==1,"TaskLock actual load control lacks one region")
 region=region[0];new_offset=region["segment_file_offset"]+1
 q.require(new_offset+region["segment_file_bytes"]<=len(raw),"TaskLock mapping control exceeds file")
 patch_bytes("task-lock-actual-load-mapping",region["segment_header_offset"]+8,struct.pack("<Q",new_offset),
             "Native actual PT_LOAD bytes differ: .wtl_lock_rx",full)
 # Retain the established decisions/clock artifact-role controls without executing
 # changed images. Their three inputs are exact copies of this actual build.
 roles=directory/"decisions-roles"
 role_paths={
  "default/artifacts/worker-dev":Path(commands.output/"default/result.json"),
  "selfhost/artifacts/worker-dev":path,
  "selfhost/artifacts/trnm-worker-agent":Path(profile["actual_test_paths"]["trnm-worker-agent"])}
 default_report=json.loads(q.read(role_paths["default/artifacts/worker-dev"]))
 role_paths["default/artifacts/worker-dev"]=Path(default_report["actual_worker_path"])
 for name,original in role_paths.items():common.write(roles/name,q.read(original))
 existing=q.decisions.entry_role_controls(roles,decision_native,clock_native)
 q.require(q.read(path)==raw,"Actual combined Worker changed during ELF controls")
 result={"schema":"trnm.worker-current-four-profiles-elf-controls.v1","status":"PASS","baseline":baseline,
         "refusals":records,"retained_decisions_role_controls":existing,
         "actual_input_unchanged":True,"mutated_images_executed":False}
 q.save(directory/"result.json",result);return result
