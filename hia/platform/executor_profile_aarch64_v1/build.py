"""Emit the original 48-function Profile with an explicit actual-slice ARM entry."""
from __future__ import annotations
import argparse,hashlib,json,os,re,stat,struct,subprocess,traceback
from pathlib import Path
from . import common,elf_binding,borrowed_extents
from .source_roster import SOURCES
ROOT=common.ROOT
PREFIX="hia/platform/executor_profile_aarch64_v1/"
SOURCE="hia/src/executor/profile.hepta"
SYMBOL="trnm_executor_profile_aarch64_hia_v1"
ARCHIVE_NAME="libtrnm_executor_profile_aarch64_v1.a"
INPUTS=SOURCES
require,identity,encoded,relative=common.require,common.identity,common.encoded,common.relative
file_state,read_file,capture,source_modes,fresh_output=common.file_state,common.read_file,common.capture,common.source_modes,common.fresh_output
SOURCE_PINS={'hia/platform/executor_profile_native_v1/log-compat-origin.json': '3e947d7135e9e388ba4414d5d10bd0038f73a2a9748a15f67176d620926a3523', 'hia/platform/executor_profile_native_v1/upstream-log-MIT.txt': 'decaa9a8c5474b7234118bf8cc83968d6fcfff049c3e498f9674fda09be417dc', 'hia/src/bench/logarithm.hepta': '91c1a032912e2ab39defdfd0c35b7c5a2ace3d8f2e667a4cddbaca231f77a73c', 'hia/src/bench/profile.hepta': '62cda29ed7fa450f19098f6ec07a0c6b9013a676b6c18df5e08d67163b01060f', 'hia/src/bench/workload.hepta': '8f5a2b5c819521a4e4a53336e547f6648f278d95a561cef68470b387083f76a3', 'hia/src/executor/profile.hepta': '289750460d79397cb92fbb0b74c50fdd527df58eef22bc8d54fcfd3bfc54ccf8', 'hia/src/math/binary64.hepta': 'c88559a356bf721ed4a124d9c88f232ef11a12d1a9669f0eb77b6f83022dd8e0'}
CORE_SHA256="ee6cfbf16fd99decbe0c46c737f646649792ffa360da9062d817370b992c7983"
LOADED=Path(__file__).read_bytes()

def archive_member(raw):
 require(raw[:8]==b"!<arch>\n","complete deterministic archive header")
 position=8;members=[]
 while position<len(raw):
  start=position;h=raw[position:position+60]
  require(len(h)==60 and h[58:]==b"\x60\n","complete archive member header")
  try:name=h[:16].decode("ascii").rstrip();size=int(h[48:58].strip())
  except (UnicodeError,ValueError)as e:raise ValueError("archive header encoding")from e
  require(h[16:28].strip()==b"0"and h[28:34].strip()==b"0"and h[34:40].strip()==b"0"and size>=0,"deterministic archive metadata")
  require(h[40:48].strip()in(b"0",b"644"),"canonical archive member mode")
  position+=60;body=raw[position:position+size];require(len(body)==size,"complete archive member")
  position+=size
  if size&1:require(raw[position:position+1]==b"\n","archive padding");position+=1
  members.append((name,start,body))
 require(position==len(raw)and [m[0]for m in members]==["/","profile.o/"],"exact two-member archive including GNU index")
 index=members[0][2];target=members[1][1]
 expected=struct.pack(">II",1,target)+SYMBOL.encode()+b"\0"
 if len(expected)&1:expected+=b"\0"
 require(index==expected,"complete GNU archive symbol index")
 return members[1][2]

def native_text(raw):
 return elf_binding.object_view(raw,adapted=True,public_name=SYMBOL)[1]

def inspect_archive(raw,expected):
 require(isinstance(expected,dict)and set(expected)>={"archive","object"},"explicit qualification identity required")
 require(identity(raw)==expected["archive"],"qualified ARM profile archive identity differs")
 obj=archive_member(raw);require(identity(obj)==expected["object"],"qualified ARM profile object identity differs")
 e,text,functions,relocations=elf_binding.object_view(obj,adapted=True,public_name=SYMBOL)
 core=[s for s in functions if s["name"].startswith("__hia_aarch64_fn_")]
 require({s["name"]for s in core}=={"__hia_aarch64_fn_"+str(i)for i in range(48)},"all original 48 Core bodies")
 require(all(s["bind"]==0 and s["other"]==2 for s in core),"compiler-private hidden Core functions")
 return {"archive":identity(raw),"object":identity(obj),"text":identity(text),"member":"profile.o","symbol":SYMBOL,
         "undefined_imports":list(elf_binding.IMPORTS),"relocations":len(relocations),
         "functions":len(functions),"core_functions":48,"core_sha256":CORE_SHA256,
         "entry_profile":borrowed_extents.PROFILE}

def build(output,compiler=None):
 out=fresh_output(output)
 require(read_file(ROOT/PREFIX/"build.py")==LOADED,"loaded ARM builder changed")
 compiler=common.compiler_root(compiler or os.environ.get("HIA_DIRECT_TOOLCHAIN_ROOT"))
 admission=common.snapshot()
 for name,pin in SOURCE_PINS.items():require(admission["sources"][name]["sha256"]==pin,"original Profile source differs: "+name)
 api=common.compiler_api(compiler,borrowed_extents.TARGET)
 out.mkdir(parents=True)
 report={"schema":"trnm.executor-profile.aarch64-static-build.v1","status":"FAIL",
         "source_admission":admission,"commands":[],"native_execution_claimed":False,
         "ordinary_executor_selected":False,"schedule_co_selection_qualified":False,"whole_chain_native":False}
 def command(name,argv):
  argv=list(map(str,argv));p=subprocess.run(argv,cwd=ROOT,capture_output=True,timeout=120)
  row={"name":name,"argv":argv,"cwd":str(ROOT),"timeout":120,"returncode":p.returncode}
  for stream in("stdout","stderr"):
   data=getattr(p,stream);filename=name+"."+stream+".raw";(out/filename).write_bytes(data);row[stream]={"path":filename,**identity(data)}
  report["commands"].append(row);require(p.returncode==0,name+" failed; retain original stderr");return p.stdout
 try:
  command("preflight",["bash","scripts/project-preflight.sh","--dev"])
  receipt,core,reference=borrowed_extents.build(api,ROOT/SOURCE,out/"actual-slice.o",out/"bounded-reference.o",compiler)
  for name,value in(("build-receipt.json",receipt),("bounded-reference-receipt.json",reference),("core.json",core)):
   (out/name).write_bytes(encoded(value))
  require(len(core["functions"])==48 and receipt["core_sha256"]==CORE_SHA256,"unchanged original 48-function Core")
  require(receipt["claims"]["direct_machine_code"]is True and receipt["claims"]["fallback_used"]is False,"direct nonfallback machine code")
  require(receipt["claims"]["native_execution_qualified"]is False and receipt["claims"]["self_hosted"]is False,"accurate hosted ARM emitter claims")
  proof=borrowed_extents.verify_emission(read_file(out/"actual-slice.o"),receipt,core,
          read_file(out/"bounded-reference.o"),reference,api,compiler)
  report["independent_emission_verification"]=proof
  obj=out/"profile.o";archive=out/ARCHIVE_NAME
  command("export",["objcopy","--redefine-sym","f0="+SYMBOL,"--keep-global-symbol="+SYMBOL,out/"actual-slice.o",obj])
  report["single_export_adaptation"]=elf_binding.single_export_adaptation(read_file(out/"actual-slice.o"),read_file(obj),SYMBOL)
  undefined=command("undefined",["nm","--undefined-only",obj]).decode().splitlines()
  require(sorted(line.split()[-1]for line in undefined)==list(elf_binding.IMPORTS),"exact runtime import roster")
  public=command("symbols",["nm","--defined-only","--extern-only",obj]).decode().splitlines()
  require([line.split()[-1]for line in public]==[SYMBOL],"sole public Profile entry")
  command("relocations",["readelf","-rW",obj])
  command("archive",["ar","crsD",archive,obj])
  require(command("members",["ar","t",archive])==b"profile.o\n","one actual object member")
  expected={"archive":identity(read_file(archive)),"object":identity(read_file(obj))}
  report["native"]=inspect_archive(read_file(archive),expected)
  report["archive_path"]=str(archive);report["compiler_root"]=str(compiler)
  report["build_receipt"]=identity(encoded(receipt));report["bounded_reference_receipt"]=identity(encoded(reference));report["core"]=identity(encoded(core))
  common.revalidate(admission)
  report["status"]="EMITTED_AND_VALIDATED_ARM_PROFILE_ACTUAL_SLICES_NOT_EXECUTED"
  return report
 except BaseException:
  report["error"]=traceback.format_exc();raise
 finally:
  try:common.revalidate(admission);report["source_interval_unchanged"]=True
  except BaseException:report["source_interval_unchanged"]=False;report["status"]="FAIL";report["source_interval_error"]=traceback.format_exc()
  (out/"result.json").write_bytes(encoded(report))
  require(report["source_interval_unchanged"],"complete ARM Profile source interval changed")

if __name__=="__main__":
 p=argparse.ArgumentParser(description=__doc__);p.add_argument("--output",required=True,type=Path);p.add_argument("--compiler",required=True,type=Path);a=p.parse_args()
 r=build(a.output,a.compiler);print(json.dumps({"status":r["status"],"archive":r["archive_path"]}))
