#!/usr/bin/env python3
"""Emit the unchanged thirty ordinary Worker decision programs for Linux AArch64."""
from pathlib import Path
import argparse,hashlib,importlib.util,json,os,platform,sys,traceback
ROOT=Path(__file__).resolve().parents[3]
PLATFORM="hia/platform/worker_decisions_aarch64_v2/"
RETAINED_PLATFORM="hia/platform/worker_decisions_aarch64_v1/"
BOUNDARY="trillionnium/crates/trnm-worker-task-state-boundary/"
TARGET="aarch64-unknown-linux-gnu"
TOOLCHAIN="62649f3b05e84ef1309837de52958ca6df8fb923"
sys.path.insert(0,str(ROOT))
from hia.platform.worker_clock_aarch64_v1 import static_build as support
from hia.platform.worker_profiles_successor_v6 import decisions_producer as original
from hia.platform.worker_registry_current_v1 import arm_history as source_history
from hia.platform.worker_decisions_aarch64_v1 import borrowed_extents
need,identity,read,jb,put,reference=support.need,support.identity,support.read,support.jb,support.put,support.reference
ENTRIES=original.ENTRIES
need(len(ENTRIES)==30 and len({x[2] for x in ENTRIES})==30,"complete original thirty decisions")
EXTRA=(
 PLATFORM+"static_build.py",PLATFORM+"CONTRACT.md",PLATFORM+"source_history.py",PLATFORM+"source_history.json",
 "hia/tests/test_worker_arm_current_source_history.py",
 *(RETAINED_PLATFORM+name for name in ("static_build.py","elf_binding.py","abi_check.c","CONTRACT.md","source_history.py","borrowed_extents.py")),
 BOUNDARY+"decisions_direct_build.rs",BOUNDARY+"clock_direct_build.rs",
 "hia/platform/worker_clock_aarch64_v1/static_build.py",
 "hia/platform/worker_process_aarch64_v1/elf_binding.py",
)
def source_map(root,*,with_history=False):
 need(root==ROOT and original.ROOT==ROOT,"producer source root differs")
 retained,history=source_history.current_sources(root,original)
 from hia.platform.worker_shell_leaf_aarch64_v1 import static_build as leaf
 need(leaf.ROOT==root,"selected leaf publication belongs to another checkout")
 leaf_sources=leaf.sources();prefix=BOUNDARY+"native/shell_leaf_aarch64_v1/"
 manifest_raw=read(root/(prefix+"shell_leaf_manifest.json"))[0];manifest=json.loads(manifest_raw)
 encoded=read(root/(prefix+"shell_leaf_archive.hex"))[0];archive=bytes.fromhex(encoded.decode())
 need(manifest["schema"]=="trnm.worker-shell-leaf-aarch64.static.v1" and manifest["sources"]==leaf_sources
      and manifest["target"]==TARGET and manifest["profile"]=="aarch64-direct"
      and manifest["toolchain_commit"]==TOOLCHAIN and manifest["symbol"]==leaf.SYMBOL
      and manifest["archive"]==identity(archive),"current separate leaf publication is stale")
 need(read(root/(prefix+"shell_leaf_binding.rs"))[0]==leaf.binding(manifest,manifest_raw,encoded,archive),
      "exact generated separate leaf binding differs")
 leaf_inputs=set(leaf_sources)|{prefix+name for name in ("shell_leaf_manifest.json","shell_leaf_binding.rs","shell_leaf_archive.hex")}
 values={name:read(root/name)[1] for name in sorted(set(retained)|set(EXTRA)|set(support.API_SOURCE_PINS)|leaf_inputs)}
 for name,pin in retained.items():
  need({k:values[name][k] for k in ("bytes","sha256")}==pin,"original decisions source closure differs")
 for name,sha in support.API_SOURCE_PINS.items():need(values[name]["sha256"]==sha,"fixed direct toolchain API")
 return (values,history) if with_history else values
def module(path,name):
 spec=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
def initialize_toolchain(root,compiler,commands):
 need(root==ROOT and compiler is not None,"explicit fixed source-composition toolchain required")
 for name,sha in support.API_SOURCE_PINS.items():need(read(root/name)[1]["sha256"]==sha,"fixed direct toolchain source before initialization")
 sys.path.insert(0,str(root/"hia/tools"))
 api=module(root/"hia/tools/direct_target.py","worker_decisions_direct_target")
 pin,raw=api._direct_target_contract(TARGET)
 need(pin["revision"]==TOOLCHAIN and Path(api._stock_toolchain.__file__).resolve()==root/"hia/tools/toolchain.py","fixed original composition toolchain")
 previous=support.subprocess.run;support.subprocess.run=commands.logged
 try:compiler_root,state=api._direct_target_checkout(pin,compiler)
 finally:support.subprocess.run=previous
 need(compiler_root==Path(compiler).resolve(strict=True) and state["dirty"]=="","fixed clean composition checkout")
 for name,sha in support.API_SOURCE_PINS.items():need(read(root/name)[1]["sha256"]==sha,"direct toolchain source changed during initialization")
 return api,{"revision":state["revision"],"tree":state["tree"],"dirty":state["dirty"],"target_lock":identity(raw),"actual_package_origin_checked":True}
def emit(root,out,compiler,commands):
 api,source_toolchain=initialize_toolchain(root,compiler,commands)
 before,history=source_map(root,with_history=True)
 rows=[]
 for index,(role,source,symbol) in enumerate(ENTRIES):
  folder=out/("%02d"%index);folder.mkdir();raw_source=read(root/source)[0]
  previous=support.subprocess.run;support.subprocess.run=commands.logged
  try:
   receipt,core,reference_receipt=borrowed_extents.build(api,root/source,folder/"program.o",folder/"bounded-reference.o",compiler)
  finally:support.subprocess.run=previous
  (folder/"program.o").chmod(0o644);(folder/"bounded-reference.o").chmod(0o644);raw,pin=read(folder/"program.o")
  need(receipt["artifact_bytes"]==len(raw) and receipt["artifact_sha256"]==pin["sha256"],"direct artifact receipt")
  need(receipt["chain_migration"]["source_sha256"]==identity(raw_source)["sha256"],"unchanged original decision program")
  for name,value in (("receipt.json",receipt),("core.json",core),("bounded-reference-receipt.json",reference_receipt)):put(folder/name,jb(value))
  rows.append({"index":index,"role":role,"source":source,"symbol":symbol,"source_identity":identity(raw_source),"directory":folder.name,"object":read(folder/"program.o")[1],"receipt":read(folder/"receipt.json")[1],"core":read(folder/"core.json")[1],"bounded_reference_object":read(folder/"bounded-reference.o")[1],"bounded_reference_receipt":read(folder/"bounded-reference-receipt.json")[1]})
 need(source_map(root)==before,"source changed during thirty-program emission")
 return {"schema":"trnm.worker-decisions-aarch64.direct-emission.v1","status":"THIRTY_ORIGINAL_DECISIONS_EMITTED_NOT_EXECUTED","target":TARGET,"profile":"aarch64-direct","entry_profile":borrowed_extents.PROFILE,"sources":before,"original_consumer_history":history,"source_toolchain":source_toolchain,"programs":rows,"commands":commands.rows,"self_hosted":False,"target_components_executed":False,"research_targets":[]}
def binding_text(sources,manifest,encoded,archive):
 lines=["// Generated from the unchanged thirty HIA decision programs for AArch64.",
  'pub const TARGET: &str = "aarch64-unknown-linux-gnu";','pub const PROFILE: &str = "aarch64-direct";',
  'pub const TOOLCHAIN_COMMIT: &str = "'+TOOLCHAIN+'";',"pub const OBJECT_COUNT: usize = 30;"]
 for label,raw in (("MANIFEST",manifest),("ARCHIVE_HEX",encoded),("ARCHIVE",archive)):
  lines.extend(["pub const "+label+"_BYTES: usize = "+str(len(raw))+";",'pub const '+label+'_SHA256: &str = "'+identity(raw)["sha256"]+'";'])
 lines.append("pub const SOURCES: &[(&str, usize, u32, &str)] = &[")
 for name,row in sorted(sources.items()):
  lines.append("    ("+json.dumps(name)+", "+str(row["bytes"])+", 0o"+format(row["mode"],"o")+', "'+row["sha256"]+'"),')
 lines.append("];")
 return ("\n".join(lines)+"\n").encode()
def finish(root,out,emission,emission_sha,commands,install,compiler):
 need(platform.system()=="Linux" and platform.machine()=="aarch64","actual Linux AArch64 completion required")
 api,source_toolchain=initialize_toolchain(root,compiler,commands)
 before,history=source_map(root,with_history=True);eraw=read(emission/"result.json")[0];need(identity(eraw)["sha256"]==emission_sha,"fixed actual emission result")
 emitted=json.loads(eraw)
 need(emitted["status"]=="THIRTY_ORIGINAL_DECISIONS_EMITTED_NOT_EXECUTED" and emitted["target"]==TARGET and emitted["sources"]==before,"complete original emitted source")
 need([(r["role"],r["source"],r["symbol"]) for r in emitted["programs"]]==list(ENTRIES),"original program ordering")
 proof=module(root/(RETAINED_PLATFORM+"elf_binding.py"),"worker_decisions_native_elf")
 commands.run(["/usr/bin/gcc","-std=c11","-Wall","-Wextra","-Werror","-c",str(root/(RETAINED_PLATFORM+"abi_check.c")),"-o",str(out/"abi-check.o")],root)
 records=[];receipts=[];projections=[];names=[]
 for row in emitted["programs"]:
  folder=emission/row["directory"]
  for field,name in (("object","program.o"),("receipt","receipt.json"),("core","core.json"),("bounded_reference_object","bounded-reference.o"),("bounded_reference_receipt","bounded-reference-receipt.json")):need(read(folder/name)[1]==row[field],"complete emitted "+field)
  raw=read(folder/"program.o")[0];rr=read(folder/"receipt.json")[0];cr=read(folder/"core.json")[0];receipt=json.loads(rr);core=json.loads(cr)
  reference_raw=read(folder/"bounded-reference.o")[0];reference_receipt_raw=read(folder/"bounded-reference-receipt.json")[0];reference_receipt=json.loads(reference_receipt_raw)
  entry_binding=borrowed_extents.verify_emission(raw,receipt,core,reference_raw,reference_receipt,api,compiler)
  need(receipt["profile"]==borrowed_extents.PROFILE,"actual Rust slice entry profile")
  need(receipt["ok"] is True and receipt["status"]=="native_emitted_not_executed" and receipt["target"]==TARGET,"actual direct receipt")
  need(receipt["artifact_sha256"]==identity(raw)["sha256"] and receipt["artifact_bytes"]==len(raw),"full emitted object identity")
  need(receipt["chain_migration"]["source_sha256"]==row["source_identity"]["sha256"] and identity(read(root/row["source"])[0])==row["source_identity"],"original decision source identity")
  claims=receipt["claims"]
  need(claims["direct_machine_code"] is True and all(claims[k] is False for k in ("fallback_used","self_hosted","external_linker_used","assembler_used","c_codegen_used","rust_codegen_used","llvm_codegen_used","llvm_ir_used","native_execution_qualified")),"direct compiler provenance")
  need(core["schema"]=="hepta.hia.program.v8","verified Core schema")
  export_binding=proof.checked_exports(proof.base.elf_parts(raw),row["role"])
  need(export_binding["defined"]==receipt["chain_migration"]["object_symbols"]["defined"],"complete original receipt and global definition roster")
  original_name="r%02d.o"%row["index"];renamed_name="n%02d.o"%row["index"];name="d%02d.o"%row["index"];put(out/original_name,raw)
  commands.run(["/usr/bin/objcopy","--redefine-sym","f0="+row["symbol"],str(out/original_name),str(out/renamed_name)],out)
  renamed=read(out/renamed_name)[0];entry_adaptation=proof.base.public_symbol_adaptation(raw,renamed,row["symbol"])
  commands.run(["/usr/bin/objcopy",*["--localize-symbol="+n for n in export_binding["helper_names"]],str(out/renamed_name),str(out/name)],out)
  body=read(out/name)[0];localization=proof.localize_helper_definitions(renamed,body,row["symbol"],row["role"]);parts=proof.base.elf_parts(body)
  adaptation={"entry_rename":entry_adaptation,"helper_localization":localization,"complete_original_text_and_relocation_targets_preserved":True}
  definitions=sorted(s["name"] for s in parts["symbols"] if s["bind"]==1 and s["index"]>0)
  imports=sorted({s["name"] for s in parts["symbols"] if s["bind"]==1 and s["index"]==0 and s["name"]})
  need(definitions==[row["symbol"]],"decision public export scope")
  import_binding=proof.checked_imports(parts,row["role"])
  need(imports==import_binding["undefined"]==receipt["chain_migration"]["object_symbols"]["undefined"],"complete original receipt and actual object import roster")
  text_index=parts["names"].index(".text");calls=parts["relocations"]
  need(all(x["target_section"]==text_index and x["type"]==283 and x["addend"]==0 for x in calls),"exact CALL26 relocation scope")
  original_output=receipt["output"];need(Path(original_output).name=="program.o","receipt output coordinate")
  projected=dict(receipt);projected["output"]="direct-emission/"+row["directory"]+"/program.o"
  need({k:v for k,v in projected.items() if k!="output"}=={k:v for k,v in receipt.items() if k!="output"},"output-only receipt projection")
  records.append({"index":row["index"],"role":row["role"],"source":row["source"],"symbol":row["symbol"],"source_identity":row["source_identity"],"member":name,"identity":identity(body),"original_object":identity(raw),"text_bytes":len(parts["section"](text_index)),"call26":len(calls),"defined":definitions,"original_export_binding":export_binding,"imports":imports,"import_binding":import_binding,"import_receipt_identity":identity(rr),"symbol_adaptation":adaptation,"actual_slice_entry_binding":entry_binding})
  reference_output=reference_receipt["output"];need(Path(reference_output).name=="bounded-reference.o","reference output coordinate")
  projected_reference=dict(reference_receipt);projected_reference["output"]="direct-emission/"+row["directory"]+"/bounded-reference.o"
  need({k:v for k,v in projected_reference.items() if k!="output"}=={k:v for k,v in reference_receipt.items() if k!="output"},"reference output-only projection")
  receipts.append({"role":row["role"],"receipt":projected,"original_receipt_identity":identity(rr),"core":identity(cr),"bounded_reference_receipt":projected_reference,"original_bounded_reference_receipt_identity":identity(reference_receipt_raw)})
  projections.append({"role":row["role"],"kind":"bounded_reference","field":"output","before":reference_output,"after":projected_reference["output"],"original_receipt":identity(reference_receipt_raw),"original_receipt_hex":reference_receipt_raw.hex(),"archival_receipt":identity(jb(projected_reference))})
  projections.append({"role":row["role"],"field":"output","before":original_output,"after":projected["output"],"original_receipt":identity(rr),"original_receipt_hex":rr.hex(),"archival_receipt":identity(jb(projected))});names.append(name)
 archive=out/"libtrnm_worker_decisions_aarch64.a"
 commands.run(["/usr/bin/ar","crsD",str(archive),*names],out);archive_raw=read(archive)[0];members=support.archive_members(archive_raw)
 need(list(members)==names and all(members[name]==read(out/name)[0] for name in names),"complete ordered thirty-object archive")
 need(source_map(root)==before,"source changed during native completion")
 manifest={"schema":"trnm.worker-decisions-aarch64.static-manifest.v1","target":TARGET,"profile":"aarch64-direct","entry_profile":borrowed_extents.PROFILE,"sources":before,"original_consumer_history":history,"source_toolchain":source_toolchain,"objects":records,"archive":identity(archive_raw),"archive_members":names,"native_object_count":30,"receipts":receipts,"self_hosted_compiler":False,"direct_machine_code":True,"original_programs_unchanged":True,"target_component_execution_qualified":False}
 manifest_raw=jb(manifest);compact=archive_raw.hex();encoded=("\n".join(compact[n:n+96] for n in range(0,len(compact),96))+"\n").encode()
 binding=binding_text(before,manifest_raw,encoded,archive_raw);metadata={}
 for name,data in (("worker_decisions_aarch64_manifest.json",manifest_raw),("worker_decisions_aarch64_archive.hex",encoded),("worker_decisions_aarch64_binding.rs",binding)):
  put(out/name,data);metadata[BOUNDARY+"native/"+name]=read(out/name)[1]
  if install:put(root/(BOUNDARY+"native/"+name),data)
 need(source_map(root)==before,"source changed while installing generated publication")
 return {"schema":"trnm.worker-decisions-aarch64.static-execution.v1","status":"THIRTY_NATIVE_DECISION_OBJECTS_BUILT_NOT_COMPONENT_QUALIFIED","target":TARGET,"native_host":{"system":platform.system(),"machine":platform.machine()},"source_map":before,"original_consumer_history":history,"source_toolchain":source_toolchain,"emission":reference(emission/"result.json"),"manifest":reference(out/"worker_decisions_aarch64_manifest.json"),"archive":reference(archive),"metadata":metadata,"installed":install,"receipt_output_projections":projections,"objects":records,"commands":commands.rows,"source_bytes_and_modes_unchanged":True,"self_hosted_compiler":False,"component_tests_executed":False,"whole_worker_qualified":False,"research_targets":[]}
def main():
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument("operation",choices=("emit","finish"));parser.add_argument("--root",type=Path,required=True);parser.add_argument("--output",type=Path,required=True);parser.add_argument("--toolchain-root",type=Path);parser.add_argument("--emission",type=Path);parser.add_argument("--emission-sha256");parser.add_argument("--install",action="store_true");args=parser.parse_args()
 root=args.root.resolve(strict=True);out=args.output.absolute();need(not out.exists() and not out.is_symlink() and root not in out.parents,"fresh external output required");out.mkdir(parents=True);commands=support.Commands(out)
 result={"schema":"trnm.worker-decisions-aarch64.failed-execution.v1","status":"FAIL","operation":args.operation,"commands":commands.rows,"research_targets":[]}
 try:
  if args.operation=="emit":
   need(args.toolchain_root is not None and args.emission is None and not args.install,"explicit emission arguments");result=emit(root,out,args.toolchain_root,commands)
  else:
   need(args.emission is not None and isinstance(args.emission_sha256,str),"explicit native completion arguments");result=finish(root,out,args.emission.resolve(strict=True),args.emission_sha256,commands,args.install,args.toolchain_root)
 except BaseException:result["error"]=traceback.format_exc();raise
 finally:put(out/"result.json",jb(result),0o600)
 print(json.dumps({"status":result["status"],"result":reference(out/"result.json")},sort_keys=True),flush=True)
if __name__=="__main__":main()
