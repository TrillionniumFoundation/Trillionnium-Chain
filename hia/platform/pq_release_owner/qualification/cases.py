"""Generate public ephemeral key fixtures and typed public-method corpus."""
from pathlib import Path
import argparse,copy,hashlib,json,sys,time
ROOT=Path(__file__).resolve().parents[4];sys.path.insert(0,str(ROOT))
from hia.platform.pq_release_owner.qualification.api import load,buffer,data
from hia.platform.pq_release_owner.qualification.transport import wire,fixture_pin
def generate_keys(image,out):
 lib,pq,_=load(image,hashlib.sha256(image.read_bytes()).hexdigest())
 keys=[];started=time.monotonic()
 for index in range(80):
  seed_input=buffer(bytes([index+1])*32)
  seed=pq["seed_copy"](seed_input,32);assert seed.status==0 and pq["kind"](seed.value)==1
  try:
   identity=pq["public_spki_from_seed"](seed.value)
   assert identity.status==0 and pq["kind"](identity.value)==100
   try:
    key=data(pq["identity_key_id"](identity.value));spki=data(pq["identity_spki"](identity.value))
    assert len(key)==32 and len(spki)==1974
    keys.append((key,spki))
   finally:assert pq["drop"](identity.value)==0
  finally:assert pq["drop"](seed.value)==0
  (out/"public-keys.json").write_text(json.dumps([{"key_id":k.hex(),"spki":s.hex()} for k,s in keys])+"\n")
  if (index+1)%10==0:print(json.dumps({"generated_public_keys":index+1,"seconds":time.monotonic()-started}),flush=True)
 assert len({k for k,_ in keys})==80
 return keys
def build(keys):
 base={"network":bytes([17])*32,"generation":1,"expiry":1000,"previous":bytes(32),
       "offline":(1,[keys[0]]),"roles":{i:(1,[keys[i]]) for i in range(1,5)}}
 rows=[];base_wire=wire(base).hex();base_pin=fixture_pin(base).hex()
 def add(label,root=None,at=10,pin=None,baseline=None,base_at=10):
  root=copy.deepcopy(base if root is None else root)
  baseline=base if baseline is None else baseline
  value={"id":label,"root":wire(root).hex(),"pin":(fixture_pin(root) if pin is None else pin).hex(),"at":at,
   "base":wire(baseline).hex() if baseline is not base else base_wire,
   "base_pin":fixture_pin(baseline).hex() if baseline is not base else base_pin,"base_at":base_at}
  rows.append(value)
 add("base")
 for now in (0,1,9,10,11,21,999,1000,1001,(1<<64)-1):add("time-"+str(now),at=now)
 for value in (0,1,2,(1<<64)-1):
  r=copy.deepcopy(base);r["generation"]=value;add("generation-"+str(value),r)
 for value in (0,1,9,10,11,999,1000,(1<<64)-1):
  r=copy.deepcopy(base);r["expiry"]=value;add("expiry-"+str(value),r)
 for value in (bytes(32),bytes([255])*32,bytes([18])+bytes([17])*31):
  r=copy.deepcopy(base);r["network"]=value;add("network-"+value[:2].hex(),r)
 for pos in (0,15,31):
  r=copy.deepcopy(base);r["previous"]=bytes([0])*pos+b"\1"+bytes(31-pos);add("previous-"+str(pos),r)
 for pos in (0,15,31):
  p=bytearray(fixture_pin(base));p[pos]^=1;add("wrong-pin-"+str(pos),pin=bytes(p))
 add("zero-pin",pin=bytes(32))
 for role in range(5):
  for threshold in (0,1,2,65535):
   r=copy.deepcopy(base)
   if role==0:r["offline"]=(threshold,[keys[0]])
   else:r["roles"][role]=(threshold,[keys[role]])
   add(f"threshold-{role}-{threshold}",r)
  for count in (0,2,16,17,80):
   r=copy.deepcopy(base)
   selected=keys[:count] if role==0 else keys[16:16+count] if count<=16 else keys[:count]
   if role==0:
    r["offline"]=(1,selected)
    r["roles"]={i:(1,[keys[20+i]]) for i in range(1,5)}
   else:r["roles"][role]=(1,selected)
   add(f"count-{role}-{count}",r)
 for role in range(1,5):
  r=copy.deepcopy(base);del r["roles"][role];add("missing-role-"+str(role),r)
 r=copy.deepcopy(base);r["roles"]={};add("missing-all-roles",r)
 for a in range(5):
  for b in range(a+1,5):
   r=copy.deepcopy(base);r["roles"][b]=(1,[keys[a]])
   add(f"cross-role-{a}-{b}",r)
 for role in (0,1,4):
  for size in (0,1,1973,1975,4096,1048576):
   r=copy.deepcopy(base);key,spki=keys[role]
   changed=spki[:size] if size<=len(spki) else spki+bytes(size-len(spki))
   if role==0:r["offline"]=(1,[(key,changed)])
   else:r["roles"][role]=(1,[(key,changed)])
   add(f"spki-width-{role}-{size}",r)
  for pos in (0,7,13,31,1973):
   r=copy.deepcopy(base);key,spki=keys[role];changed=bytearray(spki);changed[pos]^=1
   if role==0:r["offline"]=(1,[(key,bytes(changed))])
   else:r["roles"][role]=(1,[(key,bytes(changed))])
   add(f"spki-byte-{role}-{pos}",r)
  r=copy.deepcopy(base);key,spki=keys[role];wrong=bytes(32)
  if role==0:r["offline"]=(1,[(wrong,spki)])
  else:r["roles"][role]=(1,[(wrong,spki)])
  add(f"zero-key-id-{role}",r)
 r=copy.deepcopy(base);r["expiry"]=10;r["offline"]=(0,[]);r["roles"]={}
 add("header-before-all",r)
 r=copy.deepcopy(base);r["offline"]=(0,[]);r["roles"]={}
 add("offline-threshold-before-missing",r)
 r=copy.deepcopy(base);r["offline"]=(1,[(keys[0][0],b"")]);r["roles"]={}
 add("offline-key-before-missing",r)
 r=copy.deepcopy(base);del r["roles"][4];r["roles"][1]=(0,[])
 add("missing-before-online-threshold",r)
 r=copy.deepcopy(base);r["roles"][1]=(1,sorted([keys[0],(keys[1][0],b"")]))
 add("complete-role-before-cross-key",r)
 r=copy.deepcopy(base);r["roles"][1]=(1,[keys[0]]);r["roles"][4]=(0,[])
 add("cross-before-later-threshold",r)
 full=copy.deepcopy(base);full["offline"]=(16,keys[:16])
 full["roles"]={role:(16,keys[role*16:(role+1)*16]) for role in range(1,5)}
 add("full-five-roles-eighty-keys",full)
 add("full-matching-material",full,baseline=full)
 add("full-matching-material-new-time",full,at=21,baseline=full)
 for role in range(5):
  r=copy.deepcopy(full)
  if role==0:r["offline"]=(1,keys[:16])
  else:r["roles"][role]=(1,keys[role*16:(role+1)*16])
  add(f"full-different-threshold-{role}",r,baseline=full)
 assert len({r["id"] for r in rows})==len(rows)
 return rows
if __name__=="__main__":
 p=argparse.ArgumentParser();p.add_argument("--image",type=Path,required=True);p.add_argument("--output",type=Path,required=True)
 a=p.parse_args();a.output.mkdir(exist_ok=False);started=time.monotonic()
 rows=build(generate_keys(a.image,a.output))
 corpus=a.output/"corpus.jsonl"
 corpus.write_text("".join(json.dumps(row,sort_keys=True,separators=(",",":"))+"\n" for row in rows))
 report={"status":"PASS","cases":len(rows),"public_keys":80,"seconds":time.monotonic()-started,
  "corpus_bytes":corpus.stat().st_size,"corpus_sha256":hashlib.sha256(corpus.read_bytes()).hexdigest(),
  "runtime_business_in_host":False,"fixture_only":True}
 (a.output/"report.json").write_text(json.dumps(report,indent=2)+"\n");print(json.dumps(report))
