"""Journal Ack/append AAPCS64 entry using the caller's actual Rust slice extents.

The fixed Hepta compiler and the shared bounded direct API remain unchanged.
Only f0's external wrapper is emitted by this explicit Chain profile. Every
verified Core body and every other public wrapper must match a separately
retained object emitted by the original one-MiB profile.
"""
from __future__ import annotations
import hashlib,json,os,struct,tempfile
from pathlib import Path
from hia.platform.worker_clock_aarch64_v1 import static_build as support
from hia.platform.worker_process_aarch64_v1 import elf_binding as elf

ROOT=Path(__file__).resolve().parents[3]
SELF="hia/platform/worker_journal_ack_append_aarch64_v1/borrowed_extents.py"
TARGET="aarch64-unknown-linux-gnu"
PROFILE="trnm.worker-journal-ack-append.aarch64-rust-slice-extent.v1"
REFERENCE_PROFILE="hepta.hia.program.direct-linux-aarch64-borrowed-bytes-main-reference.v1"
ISIZE_MAX=(1<<63)-1
ERROR_FLAG=1<<31
ABI_EXTENT,ABI_NULL,ABI_ADDRESS,ABI_ALIAS=1,2,3,4
FIXED_COMPILER_FILES={
 "hia_machine_aarch64_elf.py":(7648,"5de61dd4d97d902708392a7916686b7ae02548c9b688ee20f07fa79f77fae30c"),
 "hia_machine_aarch64_direct.py":(12232,"3dc939414a1c69e5db69a818123e89389b4b3d51eb739443f05fd25f8c52ecf0"),
 "hia_program_aarch64_direct.py":(45197,"d21bd17a3d06a4d94c2ef3208afa6227aaae0d56e62f0d7325ca3b333ef3d95c"),
 "hia_native_aarch64_byte_abi.py":(6132,"41df0bc9d50f92d08e1f30b301924ce8d13d2e4cbc099e7bab49bd01380aa43a"),
 "hia_core_api.py":(26192,"fb097d6cfbe509554b8a011c327f698e047629d77e74f0e9307604bf03d976d8"),
}
need,identity,read,jb=support.need,support.identity,support.read,support.jb

def entry_contract():
 return {
  "schema":"trnm.worker-journal-ack-append.actual-rust-slices.v1",
  "entry":"f0","arguments":["input_pointer","input_length","output_pointer","output_length","scratch_pointer","scratch_length"],
  "loans":["readbuf","mutbuf","mutbuf"],"return":"u32",
  "extent_source":"each synchronous caller-provided pointer/length pair",
  "length_representation":"Rust slices require each byte extent <= isize::MAX",
  "length_representation_max":ISIZE_MAX,"fixed_business_input_cap":None,
  "nonempty_null_rejected":True,"unsigned_address_wrap_rejected":True,
  "all_nonempty_pairs_with_a_mutable_range_must_be_disjoint":True,
  "empty_ranges_do_not_access_their_pointer":True,
  "core_status_preserved_as_u32":True,
  "guard_statuses":{"extent":ERROR_FLAG|ABI_EXTENT,"null":ERROR_FLAG|ABI_NULL,
                    "address":ERROR_FLAG|ABI_ADDRESS,"alias":ERROR_FLAG|ABI_ALIAS},
  "rejected_calls_enter_core":False,"rejected_calls_touch_caller_memory":False,
  "pointer_provenance_or_allocation_liveness_proved":False,
  "caller_obligations":["live allocations of the actual declared extents for the entire call",
                        "exclusive mutable borrows and no concurrent mutation of readonly input",
                        "LP64 Linux AArch64 synchronous AAPCS64 call"],
 }

def declared_sources(api,compiler):
 from hepta import hia_program_aarch64_direct as backend
 compiler=Path(compiler).resolve(strict=True)
 need(Path(backend.__file__).resolve()==compiler/"hepta/hia_program_aarch64_direct.py","fixed AArch64 backend origin")
 need(api.HIA_ROOT==ROOT/"hia" and Path(api.__file__).resolve()==ROOT/"hia/tools/direct_target.py","unchanged shared API origin")
 for name,sha in support.API_SOURCE_PINS.items():
  need(read(ROOT/name)[1]["sha256"]==sha,"unchanged shared direct API source: "+name)
 for name,(size,sha) in FIXED_COMPILER_FILES.items():
  raw,pin=read(compiler/"hepta"/name)
  need(len(raw)==size and pin["sha256"]==sha,"unchanged fixed compiler source: "+name)
 compiler_sources=dict(backend._declared_source_identity())
 for name,sha in compiler_sources.items():
  need(read(compiler/"hepta"/name)[1]["sha256"]==sha,"actual declared compiler source: "+name)
 own=read(ROOT/SELF)[1];need(own["mode"]==0o644,"entry source mode")
 return {"compiler":compiler_sources,"entry":{SELF:own},"entry_contract":entry_contract(),
         "scope":"exact declared source files in a trusted fresh Python process; not loaded-memory attestation"}

def emit_entry(emitter,fn):
 from hepta.hia_program_aarch64_direct import _normalize,_prologue
 need(fn["name"]=="f0" and [p["type"] for p in fn["params"]]==["readbuf","mutbuf","mutbuf"] and fn["returns"]==["u32"],"exact original f0 signature")
 code=emitter.c;begin=len(code.data);frame=64;input_slot=-64;result_slot=-8
 _prologue(code,frame)
 for index in range(6):
  code.mov_rr("x9","x"+str(index));code.store("x29",input_slot+index*8,"x9")
 failures={status:emitter.label("actual_slice_reject_"+str(status)) for status in (ABI_EXTENT,ABI_NULL,ABI_ADDRESS,ABI_ALIAS)}
 def load(word,register):code.load(register,"x29",input_slot+word*8)
 ranges=((0,False),(2,True),(4,True))
 for word,_mutable in ranges:
  load(word+1,"x10");code.mov_imm("x11",ISIZE_MAX);code.cmp("x10","x11");code.jcc("a",failures[ABI_EXTENT])
  load(word,"x9");empty=emitter.label("actual_slice_empty")
  code.test("x10","x10");code.jcc("e",empty)
  code.test("x9","x9");code.jcc("e",failures[ABI_NULL])
  code.add("x9","x10");code.jcc("b",failures[ABI_ADDRESS]);code.label(empty)
 for index,(left,left_mutable) in enumerate(ranges):
  for right,right_mutable in ranges[index+1:]:
   need(left_mutable or right_mutable,"this exact three-loan ABI has no read/read pair")
   separate=emitter.label("actual_slice_disjoint")
   load(left+1,"x10");code.test("x10","x10");code.jcc("e",separate)
   load(right+1,"x11");code.test("x11","x11");code.jcc("e",separate)
   load(left,"x9");code.add("x9","x10");load(right,"x10");code.cmp("x9","x10");code.jcc("be",separate)
   code.add("x10","x11");load(left,"x9");code.cmp("x10","x9");code.jcc("be",separate)
   code.jmp(failures[ABI_ALIAS]);code.label(separate)
 code.lea("x0","x29",input_slot);code.lea("x1","x29",result_slot)
 code.call(emitter.function_symbol(fn["name"]));code.load("x0","x29",result_slot)
 _normalize(code,"x0","u32");code.leave();code.ret()
 for status,label in failures.items():
  code.label(label);code.mov_imm("x0",ERROR_FLAG|status);code.leave();code.ret()
 emitter.symbols.append({"name":"f0","offset":begin,"size":len(code.data)-begin,"global":True})
 emitter.exports.append("f0")

def emit_image(program):
 from hepta import hia_program_aarch64_direct as backend
 from hepta.hia_program import VerifiedProgram,verify_program
 from hepta.object_symbols import inspect_object_symbols
 need(isinstance(program,VerifiedProgram) and program.structured_bytes is None,"primitive verified Core required")
 checked=verify_program(program)
 need(checked.canonical_bytes==program.canonical_bytes and checked.input_sha256==program.input_sha256,"independent Core identity")
 document=checked.as_dict()
 need(document["schema"]=="hepta.hia.program.v8" and "exports" not in document,"original primitive Core schema and exports")
 need(document["functions"][0]["name"]=="f0","f0 must be the first original function")
 class ActualSliceEmitter(backend._Emitter):
  def wrapper(self,fn):
   if fn["name"]=="f0":emit_entry(self,fn)
   else:super().wrapper(fn)
 emitter=ActualSliceEmitter(document,checked.scalar_entrypoints)
 text,obj=emitter.render()
 need(0<len(text)<=backend.MAX_TEXT_BYTES and len(obj)<=backend.MAX_ARTIFACT_BYTES,"retained artifact limits")
 exports=tuple(sorted(emitter.exports));inventory=inspect_object_symbols(obj,"ELF64",183)
 need(inventory["defined"]==frozenset(exports) and inventory["undefined"]<=backend.IMPORTS,"closed original import/export ABI")
 return {"object":obj,"text":text,"exports":exports,"frames":tuple(emitter.frames),
         "core_sha256":checked.sha256,"input_sha256":checked.input_sha256,
         "inventory":{key:sorted(value) for key,value in inventory.items()}}

def object_functions(raw):
 ep=elf.elf_parts(raw)
 need(ep["header"][0]==1 and ep["header"][9]==0,"relocatable object without loaded segments")
 need(ep["names"].count(".text")==1 and all(s[1]!=11 for s in ep["sections"]),"one static text and no dynamic symbol table")
 text_index=ep["names"].index(".text");text=ep["section"](text_index)
 need([(i,s[2]) for i,s in enumerate(ep["sections"]) if s[2]&2]==[(text_index,6)],"only original RX allocation")
 rows=[s for s in ep["symbols"] if s["index"]>0 and s["type"]==2]
 need(len({s["name"] for s in rows})==len(rows) and rows,"unique complete function roster")
 funcs={s["name"]:s for s in rows};cursor=0
 for s in sorted(rows,key=lambda s:s["value"]):
  need(s["index"]==text_index and s["bind"] in (0,1) and s["other"]==(2 if s["bind"]==0 else 0) and s["size"]>0 and s["value"]==cursor and s["size"]%4==0,"complete original local-hidden/public-default function partition")
  cursor+=s["size"]
 need(cursor==len(text),"complete function byte coverage")
 relocations={}
 for r in ep["relocations"]:
  need(r["target_section"]==text_index and r["type"]==283 and r["addend"]==0 and r["offset"]%4==0,"original CALL26-only relocations")
  need(r["offset"] not in relocations and 0<=r["offset"]<=len(text)-4,"unique relocation offset")
  need(struct.unpack_from("<I",text,r["offset"])[0]==0x94000000,"unmodified CALL26 placeholder")
  target=r["symbol"]
  if target["index"]>0:
   need(target["name"] in funcs and target==funcs[target["name"]],"complete internal relocation target")
  else:need(target["bind"]==1 and target["type"]==0,"original external import declaration")
  relocations[r["offset"]]={"name":target["name"],"bind":target["bind"],"type":target["type"],"other":target["other"],
                           "defined":target["index"]>0,"relocation_type":r["type"],"addend":r["addend"]}
 return ep,text,funcs,relocations

def preserve_core_and_helpers(reference,current):
 old,old_text,old_fn,old_rel=object_functions(reference)
 new,new_text,new_fn,new_rel=object_functions(current)
 need(set(old_fn)==set(new_fn) and "f0" in old_fn,"exact original function names")
 before=old_fn["f0"];after=new_fn["f0"]
 need(before["value"]==after["value"] and before["bind"]==after["bind"]==1,"unchanged Core/wrapper boundary")
 limit=before["value"]
 need(old_text[:limit]==new_text[:limit],"every original Core instruction retained")
 old_globals=sorted(s["name"] for s in old["symbols"] if s["bind"]==1 and s["index"]>0)
 new_globals=sorted(s["name"] for s in new["symbols"] if s["bind"]==1 and s["index"]>0)
 old_imports=sorted(s["name"] for s in old["symbols"] if s["name"] and s["bind"]==1 and s["index"]==0)
 new_imports=sorted(s["name"] for s in new["symbols"] if s["name"] and s["bind"]==1 and s["index"]==0)
 need(old_globals==new_globals and old_imports==new_imports,"unchanged complete public definitions and imports")
 proof=[]
 def calls(rows,symbol):
  return [{"offset":offset-symbol["value"],**value} for offset,value in sorted(rows.items())
          if symbol["value"]<=offset<symbol["value"]+symbol["size"]]
 for name,s in sorted(old_fn.items()):
  t=new_fn[name]
  need({k:s[k] for k in ("name","bind","type","other","index")}=={k:t[k] for k in ("name","bind","type","other","index")},"function symbol attributes")
  if name=="f0":
   need(s["value"]==limit and t["value"]==limit,"sole explicit external wrapper")
   continue
  old_body=old_text[s["value"]:s["value"]+s["size"]];new_body=new_text[t["value"]:t["value"]+t["size"]]
  need(s["size"]==t["size"] and old_body==new_body,"entire unchanged Core/helper function: "+name)
  need(calls(old_rel,s)==calls(new_rel,t),"every unchanged function relocation: "+name)
  if s["bind"]==0:
   need(name.startswith("__hia_aarch64_fn_") and s["value"]<limit and t["value"]==s["value"],"all private Core coordinates retained")
  else:need(s["value"]>limit and t["value"]>limit,"all other scalar wrappers remain after f0")
  proof.append({"name":name,"bind":s["bind"],"before_offset":s["value"],"after_offset":t["value"],
                "body":identity(old_body),"relocations":calls(old_rel,s)})
 old_entry_calls=calls(old_rel,before);new_entry_calls=calls(new_rel,after)
 need(len(old_entry_calls)==len(new_entry_calls)==1 and
      {k:v for k,v in old_entry_calls[0].items() if k!="offset"}=={k:v for k,v in new_entry_calls[0].items() if k!="offset"} and
      old_entry_calls[0]["name"]=="__hia_aarch64_fn_0","f0 still calls the sole original internal Core entry")
 return {"schema":"trnm.worker-journal-ack-append.actual-slice-preservation.v1",
         "reference":identity(reference),"current":identity(current),
         "core_prefix":identity(old_text[:limit]),"core_prefix_bytes":limit,
         "sole_replaced_function":"f0","reference_entry_bytes":before["size"],"actual_slice_entry_bytes":after["size"],
         "defined":old_globals,"undefined":old_imports,"unchanged_functions":proof,
         "full_text_partition_checked":True,"all_nonentry_instructions_and_relocation_targets_unchanged":True}

def publish(image,output,recheck):
 from hepta.artifact_publication import publish_verified,verify_published,withdraw_own_link
 destination=Path(os.path.abspath(output))
 need(not destination.exists() and not destination.is_symlink() and destination.parent.is_dir()
      and destination.parent.resolve()==destination.parent,"fresh canonical object destination")
 with tempfile.TemporaryDirectory(prefix=".trnm-actual-slice-",dir=destination.parent) as temporary:
  stage=Path(temporary)/"program.o"
  with stage.open("xb") as stream:
   stream.write(image["object"]);stream.flush();os.fsync(stream.fileno())
  recheck();publication=publish_verified(stage,destination,image["object"])
  try:
   recheck();verify_published(stage,destination,image["object"])
  except BaseException:
   withdraw_own_link(stage,destination);raise
 return destination,publication

def build(api,source,output,reference_output,compiler):
 from hepta.hia_agent_assembly import assemble_program
 source=Path(source);compiler=Path(compiler).resolve(strict=True)
 baseline,baseline_core=api.build_direct_target_object(source,reference_output,target=TARGET,
                                                       byte_exports=("f0",),toolchain_root=compiler)
 reference=read(reference_output)[0]
 need(baseline["profile"]==REFERENCE_PROFILE and baseline["foreign_buffer_exports"]==[["f0",1<<20]],"retained bounded reference profile")
 pin,lock_raw=api._direct_target_contract(TARGET)
 _,compiler_before=api._direct_target_checkout(pin,compiler)
 sources=declared_sources(api,compiler);attempts=[]
 context=api._direct_target_audit_context();token=context.set(attempts)
 try:
  composed,inputs=api.compose_source(source);checked=assemble_program(composed);core=checked.as_dict()
  need(core==baseline_core and checked.sha256==baseline["core_sha256"]
       and checked.input_sha256==baseline["input_sha256"],"exact independently assembled original Core")
  need(sources["compiler"]==baseline["source_identity"],"same original compiler source closure")
  image=emit_image(checked);independent=emit_image(checked)
  need(image==independent,"independent full actual-slice re-emission")
  preservation=preserve_core_and_helpers(reference,image["object"])
  def recheck():
   need(declared_sources(api,compiler)==sources,"entry/compiler source changed during publication")
   for path,data in inputs:need(read(path)[0]==data,"original HIA dependency changed")
   need(read(reference_output)[0]==reference,"bounded reference object changed")
   need(api.DIRECT_TARGET_LOCK.read_bytes()==lock_raw,"shared direct lock changed")
  destination,publication=publish(image,output,recheck);recheck()
 finally:context.reset(token)
 need(not attempts,"external execution during actual-slice object emission")
 _,compiler_after=api._direct_target_checkout(pin,compiler)
 need(compiler_before==compiler_after,"fixed compiler state changed")
 need(read(destination)[0]==image["object"],"published actual-slice bytes changed")
 receipt=dict(baseline)
 receipt.update(schema="trnm.worker-journal-ack-append.actual-slice-direct-native.v1",
  profile=PROFILE,output=str(destination),artifact_bytes=publication["bytes"],artifact_sha256=publication["sha256"],
  object_sha256=identity(image["object"])["sha256"],machine_text_sha256=identity(image["text"])["sha256"],
  machine_text_bytes=len(image["text"]),implementation_sha256=identity(jb(sources))["sha256"],
  source_identity_scope="unchanged fixed compiler plus explicit Chain actual-slice entry",
  exports=list(image["exports"]),function_frames=dict(image["frames"]),
  foreign_buffer_exports=[["f0","actual Rust slice extents"]],
  binary_inventory=image["inventory"],entry_source_identity=sources,
  entry_contract=entry_contract(),external_abi="AAPCS64 six pointer/length words; actual Rust slice extents; u32 Core result or nonzero u32 guard status",
  bounded_reference={"object":identity(reference),"receipt":identity(jb(baseline)),"profile":baseline["profile"],
                     "core_sha256":baseline["core_sha256"],"input_sha256":baseline["input_sha256"]},
  entry_preservation=preservation)
 receipt["runtime_assumptions"]=list(baseline["runtime_assumptions"])+[
  "the explicit Chain entry consumes each actual Rust slice extent and returns u32",
  "isize::MAX is the Rust byte-slice representation boundary, not a workload size policy"]
 receipt["claims"]=dict(baseline["claims"],original_core_and_other_wrappers_preserved=True,
                         independent_actual_slice_object_reemitted=True,shared_bounded_api_modified=False)
 receipt["chain_migration"]=dict(baseline["chain_migration"],
  backend="aarch64-direct-rust-slice-extent",entry_profile=PROFILE,
  entry_source=read(ROOT/SELF)[1],bounded_reference_profile=REFERENCE_PROFILE,
  bounded_reference_api_unchanged=True,external_execution_attempts=attempts,
  object_symbols={"defined":image["inventory"]["defined"],"undefined":image["inventory"]["undefined"]})
 return receipt,core,baseline

def verify_emission(raw,receipt,core,reference,reference_receipt,api,compiler):
 from hepta.hia_program import verify_program
 need(receipt["schema"]=="trnm.worker-journal-ack-append.actual-slice-direct-native.v1" and receipt["profile"]==PROFILE,"explicit actual-slice receipt")
 need(reference_receipt["profile"]==REFERENCE_PROFILE and reference_receipt["foreign_buffer_exports"]==[["f0",1<<20]],"original bounded reference receipt")
 need(identity(raw)=={"bytes":receipt["artifact_bytes"],"sha256":receipt["artifact_sha256"]},"full current object")
 need(identity(reference)=={"bytes":reference_receipt["artifact_bytes"],"sha256":reference_receipt["artifact_sha256"]},"full original reference object")
 expected_reference={"object":identity(reference),"receipt":identity(jb(reference_receipt)),"profile":REFERENCE_PROFILE,
                     "core_sha256":reference_receipt["core_sha256"],"input_sha256":reference_receipt["input_sha256"]}
 need(receipt["bounded_reference"]==expected_reference,"complete baseline receipt binding")
 checked=verify_program(core)
 need(checked.sha256==receipt["core_sha256"]==reference_receipt["core_sha256"],"unchanged independently verified Core")
 from hepta.hia_program_aarch64_direct import emit_program_aarch64_direct
 original_image=emit_program_aarch64_direct(checked,foreign_buffer_exports=(("f0",1<<20),))
 need(original_image.object_bytes==reference,"complete original fixed bounded reference re-emitted")
 sources=declared_sources(api,compiler)
 need(reference_receipt["source_identity"]==sources["compiler"],"same original compiler source identity")
 need(receipt["entry_source_identity"]==sources and receipt["implementation_sha256"]==identity(jb(sources))["sha256"],"complete entry/source identity")
 need(receipt["entry_contract"]==entry_contract(),"explicit extent contract")
 image=emit_image(checked)
 need(image["object"]==raw and image["core_sha256"]==receipt["core_sha256"],"complete native object from independently verified Core")
 proof=preserve_core_and_helpers(reference,raw)
 need(proof==receipt["entry_preservation"],"complete Core/helper preservation receipt")
 need(receipt["binary_inventory"]==image["inventory"],"complete emitted inventory")
 return {"profile":PROFILE,"entry_contract":entry_contract(),"bounded_reference":expected_reference,
         "preservation":proof,"complete_native_object_reemitted":True}
