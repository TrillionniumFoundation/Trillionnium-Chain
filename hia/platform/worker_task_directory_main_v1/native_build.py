"""Emit only the independent HIA task-directory pair from the real current root."""
from __future__ import annotations
import argparse,hashlib,json,os,platform,shutil,subprocess,sys,traceback
from pathlib import Path
from . import contract as c

def save(path,raw):
 with Path(path).open("xb") as f:f.write(raw);f.flush();os.fchmod(f.fileno(),0o644);os.fsync(f.fileno())
 return {"path":str(path),**c.identity(raw)}
def toolchain_snapshot():
 root=Path(os.environ["HIA_TOOLCHAIN_ROOT"])
 c.require(root.is_absolute() and root.resolve(strict=True)==root,"canonical actual pinned Hepta root")
 pin=json.loads(c.read(c.ROOT/"hia/toolchain.lock.json")[0])
 c.require(c.git(root,"rev-parse","HEAD").decode().strip()==pin["revision"],"actual locked Hepta commit")
 c.require(c.git(root,"status","--porcelain=v1","-z","--untracked-files=no")==b"","actual clean tracked Hepta")
 rows={}
 for entry in c.git(root,"ls-tree","-r","-z","HEAD").split(b"\0"):
  if not entry:continue
  meta,name=entry.split(b"\t",1);mode,kind,oid=meta.decode().split();name=name.decode()
  c.require(mode in ("100644","100755") and kind=="blob","actual ordinary Hepta source")
  raw,row=c.read(root/name)
  c.require(hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()==oid,"committed Hepta bytes: "+name)
  c.require(bool(row["mode"]&0o111)==(mode=="100755"),"Hepta Git execution class")
  rows[name]=row
 c.require("hepta/hia_agent_assembly.py" in rows,"complete real Hepta source inventory")
 return {"root":str(root),"head":pin["revision"],"tree":c.git(root,"rev-parse","HEAD^{tree}").decode().strip(),
  "index":c.identity(c.git(root,"ls-files","--stage","-z")),"flags":c.identity(c.git(root,"ls-files","-v","-z")),"files":rows}

def build(context,compiler,output):
 root,head=context[:2]
 compiler,output=map(Path,(compiler,output))
 c.fresh_output(output,context)
 before=c.capture(context)
 c.require(platform.system()=="Linux" and platform.machine()=="x86_64","actual native Linux x86-64")
 c.require(output.is_absolute() and output.resolve()==output and not output.exists() and not output.is_relative_to(root),"fresh external native output")
 compiler_raw,compiler_before=c.read(compiler);c.require(c.identity(compiler_raw)==c.COMPILER,"pinned sealed native compiler")
 output.mkdir(mode=0o700)
 external_before=toolchain_snapshot()
 tools={}
 for name in ("as","objcopy","ar"):
  actual=shutil.which(name);c.require(actual is not None,"actual native tool: "+name)
  path=Path(actual).resolve(strict=True);row=c.read(path)[1];c.require(row["mode"]&0o111,"executable native tool")
  tools[name]={"path":str(path),**row}
 report={"schema":"trnm.worker-task-directory-main.native-emission.v1","status":"FAIL","head":head,"source_before":before,"commands":[],"native_io_executed":False,"node_products_used":False}
 def command(label,args):
  args=list(map(str,args));args[0]=tools[args[0]]["path"]
  r=subprocess.run(args,cwd=root,capture_output=True,timeout=120)
  row={"name":label,"argv":args,"cwd":str(root),"timeout_seconds":120,"returncode":r.returncode}
  for stream in ("stdout","stderr"):row[stream]=save(output/(label+"."+stream+".raw"),getattr(r,stream))
  report["commands"].append(row);c.require(r.returncode==0,"native emission command failed: "+label)
  return r.stdout
 try:
  from hia.tools import toolchain
  c.require(Path(toolchain.__file__).resolve()==root/"hia/tools/toolchain.py","actual current toolchain helper")
  original=output/"original-step.o"
  receipt,core=toolchain.build_native(root/c.LEAF/"step.hepta",original,byte_exports=("f0",),kind="object",backend="selfhost",compiler=compiler,compiler_sha256=c.COMPILER["sha256"])
  c.require(c.identity(c.read(original)[0])==c.ORIGINAL_OBJECT,"original independently emitted HIA object")
  for row in receipt["chain_migration"]["inputs"]:
   name="hia/"+row["path"]
   c.require(name in c.SOURCES and before["sources"][name]["sha256"]==row["sha256"],"complete actual HIA compilation input: "+name)
  report["compiler_receipt"]=save(output/"compiler-receipt.json",c.encoded(receipt))
  report["core"]=save(output/"core.json",c.encoded(core))
  command("rename-step",["objcopy","--redefine-sym","f0="+c.STEP_SYMBOL,original,output/c.MEMBERS[0]])
  original_transport=output/"original-transport.o"
  command("assemble-original-transport",["as","--64","-o",original_transport,root/c.LEAF/"linux_x64.S"])
  c.require(c.identity(c.read(original_transport)[0])==c.ORIGINAL_TRANSPORT,"complete original transport object")
  command("rename-owned-transport",["objcopy","--redefine-sym","trnm_node_directory_names_hia_v1="+c.SYMBOL,"--redefine-sym","trnm_node_directory_names_step_hia_v1="+c.STEP_SYMBOL,original_transport,output/c.MEMBERS[1]])
  for i,name in enumerate(c.MEMBERS):c.object_inventory(c.read(output/name)[0],i)
  archive=output/"libtrnm_worker_task_directory.a"
  command("archive",["ar","crsD",archive,*[output/n for n in c.MEMBERS]])
  c.require(command("archive-list",["ar","t",archive]).decode().splitlines()==list(c.MEMBERS),"exact member order")
  for name in c.MEMBERS:c.require(command(name+"-readback",["ar","p",archive,name])==c.read(output/name)[0],"whole member readback")
  inspected=c.inspect_archive(c.read(archive)[0])
  imported={}
  tool_root=Path(os.environ["HIA_TOOLCHAIN_ROOT"]).resolve(strict=True)
  for name,module in tuple(sys.modules.items()):
   path=getattr(module,"__file__",None)
   if path and (name=="hepta" or name.startswith("hepta.")):
    path=Path(path).resolve(strict=True);c.require(path.is_relative_to(tool_root),"genuine pinned Hepta import")
    relative=path.relative_to(tool_root).as_posix()
    c.require(relative in external_before["files"] and c.read(path)[1]==external_before["files"][relative],"executed Hepta module was held before native emission")
    imported[str(path)]=c.read(path)[1]
  report["toolchain_imports"]=imported
  report["toolchain_before"]=save(output/"toolchain-before.json",c.encoded(external_before))
  c.require(toolchain_snapshot()==external_before,"complete pinned Hepta physical/Git interval")
  c.require(all(c.read(Path(row["path"]))[1]=={k:v for k,v in row.items() if k!="path"} for row in tools.values()),"native tool physical interval")
  report["native_tools"]=tools
  c.unchanged(context,before);c.require(c.read(compiler)[1]==compiler_before,"compiler interval changed")
  c.require(all(c.read(Path(name))[1]==pin for name,pin in imported.items()),"imported compiler files changed")
  report.update(status="EMITTED_TWO_MEMBERS_NOT_EXECUTED",archive={"path":str(archive),**inspected},source_after=c.capture(context),source_interval_unchanged=True,compiler=compiler_before)
  return report
 except BaseException:
  report["error"]=traceback.format_exc();raise
 finally:save(output/"report.json",c.encoded(report))

def main():
 parser=argparse.ArgumentParser(description=__doc__);c.add_source_arguments(parser)
 for key in ("compiler","output"):parser.add_argument("--"+key,required=True,type=Path)
 a=parser.parse_args();r=build(c.arguments_from_cli(a),a.compiler,a.output)
 print(json.dumps({"status":r["status"],"output":str(a.output)}))
if __name__=="__main__":main()
