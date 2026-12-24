#!/usr/bin/env python3
"""Source-bound immutable images for the real Worker shared native process owner."""
import argparse,hashlib,json,os,stat,struct,subprocess,sys
from pathlib import Path
PREFIX="hia/platform/worker_native_owner_composition_v1/"
NATIVE="trillionnium/crates/trnm-worker-agent/native/"
REQUIRED=tuple([
 "config/hia-migration-additions-v2.json",
 "hia/components.json",
 "hia/platform/bench/main_build.py",
 "hia/platform/build.py",
 "hia/platform/worker_child_snapshot/abi.json",
 "hia/platform/worker_child_snapshot/adapter_linux_x64.S",
 "hia/platform/worker_child_snapshot/authoring/generate_emitter.py",
 "hia/platform/worker_child_snapshot/build.py",
 "hia/platform/worker_child_snapshot/contract.py",
 "hia/platform/worker_child_snapshot/emitter.hepta",
 "hia/platform/worker_child_snapshot/task_name.hepta",
 "hia/platform/worker_descendant_reap/README.md",
 "hia/platform/worker_descendant_reap/abi.json",
 "hia/platform/worker_descendant_reap/adapter_linux_x64.S",
 "hia/platform/worker_descendant_reap/authoring/generate_emitter.py",
 "hia/platform/worker_descendant_reap/build.py",
 "hia/platform/worker_descendant_reap/contract.py",
 "hia/platform/worker_descendant_reap/emitter.hepta",
 "hia/platform/worker_native_owner_composition_v1/CONTRACT.md",
 "hia/platform/worker_native_owner_composition_v1/generate_lossless_emitter.py",
 "hia/platform/worker_native_owner_composition_v1/reap_lossless_emitter.hepta",
 "hia/platform/worker_native_owner_composition_v1/reap_lossless_linux_x64.S",
 "hia/platform/worker_native_owner_composition_v1/static_build.py",
 "hia/platform/worker_proc_identity/abi.json",
 "hia/platform/worker_proc_identity/adapter_linux_x64.S",
 "hia/platform/worker_proc_identity/authoring/generate_emitter.py",
 "hia/platform/worker_proc_identity/build.py",
 "hia/platform/worker_proc_identity/emitter.hepta",
 "hia/platform/worker_subreaper_install/README.md",
 "hia/platform/worker_subreaper_install/abi.json",
 "hia/platform/worker_subreaper_install/adapter_linux_x64.S",
 "hia/platform/worker_subreaper_install/authoring/generate_emitter.py",
 "hia/platform/worker_subreaper_install/build.py",
 "hia/platform/worker_subreaper_install/emitter.hepta",
 "hia/platform/worker_subreaper_install/libc_profile.py",
 "hia/platform/worker_subreaper_shared/README.md",
 "hia/platform/worker_subreaper_shared/adapter_linux_x64.S",
 "hia/platform/worker_subreaper_shared/authoring/generate_emitter.py",
 "hia/platform/worker_subreaper_shared/build.py",
 "hia/platform/worker_subreaper_shared/contract.py",
 "hia/platform/worker_subreaper_shared/controls.py",
 "hia/platform/worker_subreaper_shared/emitter.hepta",
 "hia/platform/worker_subreaper_shared/normal.py",
 "hia/platform/worker_subreaper_shared/original.py",
 "hia/platform/worker_subreaper_shared/qualify.py",
 "hia/platform/worker_subreaper_shared/rust_reference.rs",
 "hia/platform/worker_subreaper_shared/verification.py",
 "hia/platform/worker_subreaper_shared/worker_subreaper_shared.h",
 "hia/qualification/compiler-binding.json",
 "hia/src/codec/json_primitives.hepta",
 "hia/src/worker_agent/audit_metadata_normalize.hepta",
 "hia/src/worker_agent/proc_children.hepta",
 "hia/src/worker_agent/proc_identity.hepta",
 "hia/tests/native_support.py",
 "hia/toolchain.lock.json",
 "hia/tools/toolchain.py",
 "trillionnium/Cargo.lock",
 "trillionnium/Cargo.toml",
 "trillionnium/crates/trnm-worker-agent/Cargo.toml",
 "trillionnium/crates/trnm-worker-agent/build.rs",
 "trillionnium/crates/trnm-worker-agent/build_worker_native_owner.rs",
 "trillionnium/crates/trnm-worker-agent/src/command_runtime_exec.rs",
 "trillionnium/crates/trnm-worker-agent/src/command_runtime_native_owner.rs",
 "hia/tests/rust_worker_native_owner_composition.rs",
 "trillionnium/crates/trnm-worker-agent/src/command_runtime_pidfd_hia_tests.rs",
 "trillionnium/crates/trnm-worker-agent/src/command_runtime_waitid_hia.rs",
 "trillionnium/crates/trnm-worker-agent/src/main.rs"
])
COMPILER_SHA256="87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"
REAP_IMAGES={
 "cleanup-errno":"fb38165163008fb98a7e7fb600a14d7503474ff783ed2ae77ad39d47fe905e57",
 "construction-errno":"92b637b635c43eff71bd1b4c111745d66c8672b57c137dedeef1c841addb3482",
}
def need(value,message):
 if not value:raise ValueError(message)
def digest(raw):return hashlib.sha256(raw).hexdigest()
def read(path):
 path=Path(path);a=path.lstat()
 need(path.is_absolute() and path.resolve()==path and stat.S_ISREG(a.st_mode) and a.st_nlink==1,"regular unaliased source")
 raw=path.read_bytes();z=path.lstat()
 need((a.st_dev,a.st_ino,a.st_mode,a.st_nlink,a.st_size,a.st_mtime_ns,a.st_ctime_ns)==(z.st_dev,z.st_ino,z.st_mode,z.st_nlink,z.st_size,z.st_mtime_ns,z.st_ctime_ns),"source interval changed")
 return raw,{"bytes":len(raw),"sha256":digest(raw),"mode":stat.S_IMODE(a.st_mode)}
def put(path,raw):
 path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
 with path.open("xb") as f:f.write(raw)
 path.chmod(0o644);need(read(path)[0]==raw,"write readback")
 return {"path":str(path),**read(path)[1]}
def jb(obj):return (json.dumps(obj,indent=2,sort_keys=True)+"\n").encode()
def build(root,out,compiler):
 root=Path(root).resolve(strict=True);out=Path(out);compiler=Path(compiler).resolve(strict=True)
 need(not out.exists() and not out.is_symlink(),"new native output required")
 need(out.is_absolute() and not out.is_relative_to(root),"native output must be external")
 before={name:read(root/name)[1] for name in REQUIRED}
 compiler_raw,compiler_pin=read(compiler)
 need((len(compiler_raw),digest(compiler_raw))==(673903,COMPILER_SHA256),"actual HIA compiler differs")
 need(Path(os.environ["HIA_NATIVE_COMPILER"]).resolve()==compiler,"compiler environment differs")
 out.mkdir(parents=True)
 commands=[];real_run=subprocess.run
 def logged(argv,*args,**kwargs):
  index=len(commands);row={"argv":[os.fsdecode(x) for x in argv],"cwd":str(kwargs.get("cwd") or Path.cwd())};commands.append(row)
  result=error=None
  try:result=real_run(argv,*args,**kwargs);return result
  except BaseException as e:error=e;raise
  finally:
   value=result if result is not None else error;row["returncode"]=getattr(value,"returncode",None)
   for name in ("stdout","stderr"):
    raw=getattr(value,name,b"") or b""
    if isinstance(raw,str):raw=raw.encode()
    row[name]=put(out/f"command-{index:03d}.{name}.raw",raw)
   if "input" in kwargs:
    raw=kwargs["input"];raw=raw.encode() if isinstance(raw,str) else raw
    row["stdin"]=put(out/f"command-{index:03d}.stdin.raw",raw)
   if error:row["error"]={"type":type(error).__name__,"message":str(error)}
   row["record"]=put(out/f"command-{index:03d}.json",jb(row))
 def run(argv):
  value=logged([str(x) for x in argv],cwd=root,capture_output=True,timeout=120)
  need(value.returncode==0,(argv,value.returncode,value.stderr[-4096:]))
  return value
 subprocess.run=logged
 try:
  sys.path.insert(0,str(root));sys.dont_write_bytecode=True
  from hia.platform.worker_subreaper_shared import build as shared_builder
  from hia.platform.worker_descendant_reap import build as reap_builder
  from hia.platform.worker_native_owner_composition_v1 import generate_lossless_emitter as generator
  from hia.platform.worker_subreaper_install.libc_profile import current_profile,require_current
  from hia.tests.native_support import NativeModule
  selected=current_profile()
  shared_path,shared_proof=shared_builder.build(out/"shared")
  reap_path,reap_proof=reap_builder.build(out/"retained-reap")
  need(shared_proof["libc_profile"]==reap_proof["libc_profile"]==selected,"shared libc profile changed")
  for proof in (shared_proof,reap_proof):
   need(proof["status"]=="PASS","fresh native image construction failed")
   for name,sha in proof["source_inputs"].items():
    need("hia/"+name in before and before["hia/"+name]["sha256"]==sha,"unbound native dependency: "+name)
  adapter=generator.adapter();generated=generator.generate(adapter)
  need(read(root/PREFIX/"reap_lossless_emitter.hepta")[0]==generated,"checked-in emitter differs from exact adapter")
  prefix=generator.prefix(adapter)
  calls=[];variants={}
  with NativeModule(root/PREFIX/"reap_lossless_emitter.hepta",byte_exports=("f0",),backend="selfhost") as emitter:
   for profile in REAP_IMAGES:
    old=read(out/"retained-reap"/(profile+".elf"))[0]
    need(len(old)==193432,"retained reaper size")
    original_payload=old[16384:]
    expected=bytearray(prefix);struct.pack_into("<QQ",expected,96,len(old),len(old));expected=bytes(expected)+original_payload
    wire=struct.pack("<QQ",0,len(original_payload))+original_payload
    args=[wire,b"\xa5"*(len(expected)+17),b"retained-canary"]
    result=emitter.call("f0",args).require_returned()
    need((result.abi_status,result.value,result.arguments)==(0,len(expected),[wire,expected+b"\xa5"*17,b"retained-canary"]),"actual lossless HIA image differs")
    image=result.arguments[1][:len(expected)]
    need(digest(image)==REAP_IMAGES[profile] and image[16384:]==old[16384:],"complete lossless image identity")
    variants[profile]=put(out/(profile+"-reap.elf"),image)
    calls.append({"profile":profile,"status":result.status,"process_exit_code":result.returncode,"abi_status":result.abi_status,"value":result.value,"stderr":result.stderr,
                  "request":put(out/(profile+".emitter-input"),wire),
                  "complete_output":put(out/(profile+".emitter-output"),result.arguments[1])})
   receipt=emitter.receipt;document=emitter.document
   need(not receipt["claims"]["fallback_used"] and not receipt["claims"]["python_emitter_used"],"selfhost image emitter required")
   emitter_library=put(out/"lossless-emitter.so",emitter.library.read_bytes())
  records={};objects={}
  images={"shared":read(shared_path)[0],"reap":read(variants[selected["profile"]]["path"])[0]}
  symbols={"shared":"trnm_worker_subreaper_shared_image","reap":"trnm_worker_descendant_reap_image"}
  for kind,raw in images.items():
   image=out/(kind+"-image.elf");image_ref=put(image,raw)
   asm=out/(kind+"-image.S");symbol=symbols[kind]
   text=('.section .rodata.worker_owner_image,"a",@progbits\n.balign 16\n.global '+symbol+
         '\n.type '+symbol+',@object\n'+symbol+':\n.incbin '+json.dumps(str(image))+
         '\n.size '+symbol+',.-'+symbol+'\n.section .note.GNU-stack,"",@progbits\n')
   asm_ref=put(asm,text.encode());obj=out/("worker-owner-"+kind+"-image.o")
   run(["/usr/bin/x86_64-linux-gnu-as","--64","-o",obj,asm])
   reloc=run(["/usr/bin/x86_64-linux-gnu-readelf","-rW",obj])
   need(b"There are no relocations" in reloc.stdout,"image object relocation")
   data=out/(kind+".object-data")
   run(["/usr/bin/x86_64-linux-gnu-objcopy","--dump-section",".rodata.worker_owner_image="+str(data),obj])
   need(read(data)[0]==raw,"complete archive image section differs")
   object_pin=read(obj)[1];objects[obj.name]={"path":str(obj),**object_pin}
   records[kind]={"image":image_ref,"object":objects[obj.name],"symbol":symbol,"assembly":asm_ref,"image_bytes":len(raw),"image_sha256":digest(raw),
                  "object_contains_data_not_linked_executable_text":True}
  archive=out/"libtrnm_worker_native_owner.a"
  run(["/usr/bin/x86_64-linux-gnu-ar","crsD",archive,*[x["path"] for x in objects.values()]])
  roster=run(["/usr/bin/x86_64-linux-gnu-ar","t",archive]).stdout.decode().splitlines()
  need(roster==list(objects),"owner image archive roster differs")
  archive_raw,archive_pin=read(archive)
  need(before=={n:read(root/n)[1] for n in REQUIRED},"owner source changed during native construction")
  need(read(compiler)[0]==compiler_raw,"native compiler changed")
  require_current(selected)
  manifest={"schema":"trnm.worker-native-owner.static-build.v1","status":"PASS_STATIC_BUILD",
            "source_map":before,"compiler":compiler_pin,"members":roster,"objects":objects,"archive":archive_pin,
            "images":records,"libc_profile":selected,"shared_build":put(out/"shared-build-ref.json",jb(shared_proof)),
            "retained_reap_build":put(out/"retained-reap-build-ref.json",jb(reap_proof)),
            "lossless_emitter_receipt":put(out/"lossless-emitter-receipt.json",jb(receipt)),
            "lossless_emitter_document":put(out/"lossless-emitter-document.json",jb(document)),
            "lossless_emitter_library":emitter_library,"lossless_emitter_calls":calls,
            "variant_images":variants,"runtime_loader":"source-bound private W^X images",
            "shared_state_owner":"one process-wide native atomic Once, never reset",
            "native_semantic_image_source":"existing HIA-emitted PIC image; retained assembly-byte emitter",
            "debug_assertions_required":True,"actual_parent":None,"whole_worker_qualified":False,"commands":commands}
  manifest_raw=jb(manifest);manifest_ref=put(out/"worker_native_owner_manifest.json",manifest_raw)
  encoded=(archive_raw.hex()+"\n").encode();hex_ref=put(out/"worker_native_owner_archive.hex",encoded)
  lines=["// Source-bound native shared owner images; no runtime business proxy.",
         "pub const ARCHIVE_BYTES: u64 = "+str(len(archive_raw))+";",
         "pub const ARCHIVE_SHA256: &str = "+json.dumps(digest(archive_raw))+";",
         "pub const MANIFEST_BYTES: u64 = "+str(len(manifest_raw))+";",
         "pub const MANIFEST_SHA256: &str = "+json.dumps(digest(manifest_raw))+";",
         "pub const HEX_BYTES: u64 = "+str(len(encoded))+";",
         "pub const HEX_SHA256: &str = "+json.dumps(digest(encoded))+";",
         "pub const SHARED_IMAGE_SHA256: &str = "+json.dumps(digest(images["shared"]))+";",
         "pub const REAP_IMAGE_SHA256: &str = "+json.dumps(digest(images["reap"]))+";",
         "pub const SOURCES: &[(&str,u64,u32,&str)] = &["]
  for name,pin in sorted(before.items()):lines.append("    ("+json.dumps(name)+", "+str(pin["bytes"])+", "+str(pin["mode"])+", "+json.dumps(pin["sha256"])+"),")
  lines.extend(["];",""])
  binding_ref=put(out/"worker_native_owner_binding.rs","\n".join(lines).encode())
  result={"schema":"trnm.worker-native-owner.static-artifacts.v1","status":"PASS","source_map":before,"compiler":compiler_pin,
          "archive":{"path":str(archive),**archive_pin},"objects":objects,"images":records,"libc_profile":selected,
          "metadata":{NATIVE+Path(ref["path"]).name:ref for ref in (manifest_ref,hex_ref,binding_ref)},
          "commands":commands,"actual_parent":None,"whole_worker_qualified":False,"research_targets":[]}
  put(out/"result.json",jb(result));return result
 finally:subprocess.run=real_run
def main():
 parser=argparse.ArgumentParser(description=__doc__)
 parser.add_argument("--source-root",required=True);parser.add_argument("--output",required=True);parser.add_argument("--compiler",required=True)
 args=parser.parse_args();result=build(args.source_root,args.output,args.compiler)
 print(json.dumps({"status":result["status"],"archive":result["archive"],"metadata":result["metadata"]},sort_keys=True))
if __name__=="__main__":main()
