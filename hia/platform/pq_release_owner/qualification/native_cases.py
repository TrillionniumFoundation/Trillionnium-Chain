"""Ordinary native public-method observer over independently supplied typed cases."""
from pathlib import Path
import hashlib,json,sys,time
ROOT=Path(__file__).resolve().parents[4];sys.path.insert(0,str(ROOT))
from hia.platform.pq_release_owner.qualification.api import load,buffer,data
class Observer:
 def __init__(self,image):
  self.lib,self.pq,self.n=load(image,hashlib.sha256(Path(image).read_bytes()).hexdigest())
  self.owned=[]
 def result(self,value,kind=None):
  assert value.status==0,(value.status,value.value)
  assert value.value
  self.owned.append(value.value)
  if kind is not None:assert self.n["kind"](value.value)==kind
  return value.value
 def root(self,raw):
  buf=buffer(raw);return self.result(self.n["root_from_rlr1"](buf,len(raw)),1)
 def drop(self,handle):
  self.owned.remove(handle);assert self.n["drop"](handle)==0
 def error(self,handle):
  text=self.result(self.n["error_display"](handle),6)
  display=data(self.n["text_bytes"](text)).decode("ascii");self.drop(text)
  assert display.startswith("PQ release rejected: ")
  return {"error":display.removeprefix("PQ release rejected: "),"display":display}
 def value(self,handle,getter):
  if self.n["kind"](handle)==255:return self.error(handle)
  return {"ok":data(self.n[getter](handle)).hex()}
 def authority(self,handle):
  if self.n["kind"](handle)==255:return self.error(handle)
  assert self.n["kind"](handle)==3
  return {"root_digest":data(self.n["authority_root_digest"](handle)).hex(),
   "checkpoint":data(self.n["authority_checkpoint"](handle)).hex(),"generation":self.n["authority_root_generation"](handle),
   "role_versions":[self.n["authority_role_version"](handle,r) for r in range(1,5)],
   "current_contents":[data(self.n["authority_current_content"](handle,r)).hex() or None for r in range(1,5)]}
 def observe(self,row):
  try:
   candidate=self.root(bytes.fromhex(row["root"]));pin=buffer(bytes.fromhex(row["pin"]));now=row["at"]
   base=self.root(bytes.fromhex(row["base"]));base_pin=buffer(bytes.fromhex(row["base_pin"]))
   message=self.value(self.result(self.n["root_signing_message"](candidate)),"message_bytes")
   digest=self.value(self.result(self.n["root_digest"](candidate)),"digest_bytes")
   prepared=self.result(self.n["initial_prepare_pinned"](candidate,pin,now))
   prepared_value=self.error(prepared) if self.n["kind"](prepared)==255 else {
    "ok":True,"matches":bool(self.n["initial_matches_root"](prepared,candidate,pin))}
   direct=self.result(self.n["bootstrap_pinned"](candidate,pin,now))
   material=self.result(self.n["initial_prepare_pinned"](base,base_pin,row["base_at"]),2)
   matches=bool(self.n["initial_matches_root"](material,candidate,pin))
   shared=self.result(self.n["bootstrap_pinned_with_material"](candidate,pin,now,material))
   self.drop(material);self.drop(candidate);self.drop(base)
   return {"id":row["id"],"message":message,"digest":digest,"prepared":prepared_value,
    "direct":self.authority(direct),"matches_base":matches,"with_material":self.authority(shared)}
  finally:
   for handle in reversed(self.owned):assert self.n["drop"](handle)==0
   self.owned.clear()
if __name__=="__main__":
 image=Path(sys.argv[1]);corpus=Path(sys.argv[2]);out=Path(sys.argv[3]);out.mkdir(exist_ok=False)
 observer=Observer(image);count=0;start=time.monotonic()
 with corpus.open() as src,(out/"observations.jsonl").open("x") as dst:
  for line in src:
   row=json.loads(line);value=observer.observe(row);dst.write(json.dumps(value,sort_keys=True,separators=(",",":"))+"\n");dst.flush()
   count+=1
 observations=out/"observations.jsonl"
 report={"status":"PASS","cases":count,"seconds":time.monotonic()-start,
  "observations_bytes":observations.stat().st_size,"observations_sha256":hashlib.sha256(observations.read_bytes()).hexdigest(),
  "original_rust_compared":False,"owned_handles_remaining":len(observer.owned)}
 (out/"report.json").write_text(json.dumps(report,indent=2)+"\n");print(json.dumps(report))
