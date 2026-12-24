"""Install only complete current publications; never touch historical artifacts."""
from __future__ import annotations
import argparse,json
from pathlib import Path
from . import common
from .build import MODULES
def install(produced):
 produced=Path(produced).resolve();result=json.loads(common.read(produced/"result.json"))
 common.require(result["status"]=="PASS" and result["source_unchanged"]
                and result["standalone_and_log_shared_ack_byte_equal"],"Incomplete actual producer result")
 before=common.history();destination=common.ROOT/common.CURRENT_REL
 common.require(not destination.exists() and not destination.is_symlink(),"Current publication destination already exists")
 files={}
 for profile in common.PROFILES:
  directory=produced/profile;manifest=common.verify_generated(profile,directory)
  common.require(result["profiles"][profile]["manifest"]==common.identity(common.read(directory/(profile+"_source.json"))),
                 "Producer report/manifest identity mismatch")
  common.require(manifest["sources"]==MODULES[profile].sources(),"Final producer source closure differs")
  for name in common.PUBLICATION[profile]:files[name]=common.read(directory/name)
 # Complete validation precedes the first repository publication write.
 destination.mkdir(parents=True,exist_ok=False)
 for name,raw in sorted(files.items()):common.write(destination/name,raw)
 common.require(common.history()==before,"Historical publication changed")
 for profile in common.PROFILES:common.verify_generated(profile,destination)
 return {"schema":"trnm.worker-four-profiles-current-installation.v1","status":"PASS",
         "files":{name:common.identity(raw) for name,raw in files.items()},
         "retained_historical_publication_unchanged":True,"ordinary_worker_executed":False}
if __name__=="__main__":
 p=argparse.ArgumentParser(description=__doc__);p.add_argument("--produced",type=Path,required=True);p.add_argument("--receipt",type=Path,required=True);a=p.parse_args()
 result=install(a.produced);common.save(a.receipt,result);print(json.dumps({"status":result["status"],"files":len(result["files"])},sort_keys=True))
