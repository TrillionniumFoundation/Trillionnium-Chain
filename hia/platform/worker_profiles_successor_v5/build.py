"""Rebuild current publications through the retained real native producers."""
from __future__ import annotations
import argparse,json,traceback
from pathlib import Path
from . import common,task_lock,ack_append,log_append,ingress_flush_update
MODULES={"task_lock":task_lock,"ack_append":ack_append,"log_append":log_append,"ingress_flush_update":ingress_flush_update}
def build(output):
 output=Path(output).resolve()
 common.require(not output.is_relative_to(common.ROOT),"Producer output must stay outside source")
 output.mkdir(parents=True,exist_ok=False)
 before={name:module.sources() for name,module in MODULES.items()}
 common.save(output/"source-before.json",before)
 result={"schema":"trnm.worker-four-profiles-current-production.v1","status":"FAIL","profiles":{},
         "whole_worker_native":False,"whole_chain_native":False,"production_activation":False,
         "package_retirement_accepted":False,"ordinary_worker_executed":False}
 try:
  for name,module in MODULES.items():
   directory=output/name
   if name=="ingress_flush_update":module.build(directory)
   else:module.package(directory)
   manifest=common.verify_generated(name,directory)
   result["profiles"][name]={"status":"PASS","manifest":common.identity(common.read(directory/(name+"_source.json"))),
       "directory":str(directory),"native_archive":manifest["archive"],"source_count":len(manifest["sources"]),
       "scope":"actual native producer and its original static gates; ordinary Worker qualification remains separate"}
   common.save(output/(name+"-completed.json"),result["profiles"][name])
  for name in common.PUBLICATION["ack_append"]:
   common.require(common.read(output/"ack_append"/name)==common.read(output/"log_append/ack"/name),
                  "Standalone Ack and Log's actual shared Ack disagree: "+name)
  for rel in ("native/append/owner.o","native/append/reader/owner.elf"):
   common.require(common.read(output/"ack_append"/rel)==common.read(output/"log_append/ack"/rel),
                  "Actual shared owner is not byte-identical")
  result["status"]="PASS";result["standalone_and_log_shared_ack_byte_equal"]=True
 except Exception as error:
  result["error"]=repr(error);common.write(output/"failure.txt",traceback.format_exc().encode());raise
 finally:
  after={name:module.sources() for name,module in MODULES.items()}
  common.save(output/"source-after.json",after);result["source_unchanged"]=before==after
  if before!=after:result["status"]="FAIL"
  common.save(output/"result.json",result)
 common.require(result["status"]=="PASS","Current native production failed")
 return result
if __name__=="__main__":
 p=argparse.ArgumentParser(description=__doc__);p.add_argument("--output",type=Path,required=True);a=p.parse_args()
 result=build(a.output);print(json.dumps({"status":result["status"],"profiles":sorted(result["profiles"]),"ordinary_worker_executed":False},sort_keys=True))
