"""Development probe; independent Python transcript checks are not Rust qualification."""
from pathlib import Path
import ctypes as C,hashlib,json,sys,time,copy,concurrent.futures
ROOT=Path(__file__).resolve().parents[4];sys.path.insert(0,str(ROOT))
from hia.platform.pq_release_owner.qualification.api import load,buffer,data
image=Path(sys.argv[1]);out=Path(sys.argv[2]);out.mkdir(exist_ok=False)
lib,pq,n=load(image,hashlib.sha256(image.read_bytes()).hexdigest())
rows=[]
def record(label,value):
 rows.append({"label":label,"value":value})
 (out/"observations.json").write_text(json.dumps(rows,indent=2)+"\n")
def ok(result,kind):
 assert result.status==0,(result.status,result.value)
 assert result.value and n["kind"](result.value)==kind,(kind,n["kind"](result.value),n["error_code"](result.value))
 return result.value
def root_object(raw):
 b=buffer(raw);v=ok(n["root_from_rlr1"](b,len(raw)),1)
 C.memset(b,0,len(raw));assert data(n["root_rlr1"](v))==raw
 return v
def be(x,n=8):return x.to_bytes(n,"big")
def le(x,n=8):return x.to_bytes(n,"little")
def role_wire(role,endian="little"):
 threshold,keys=role
 return threshold.to_bytes(2,endian)+len(keys).to_bytes(8,endian)+b"".join(k+len(v).to_bytes(8,endian)+v for k,v in sorted(keys))
def wire(root):
 return (b"RLPROOT1"+root["network"]+le(root["generation"])+le(root["expiry"])+root["previous"]+
 role_wire(root["offline"])+le(len(root["roles"]))+b"".join(bytes([k])+role_wire(v) for k,v in sorted(root["roles"].items())))
PROFILE=b"TRNM/Release/PQ/ML-DSA-65/v1\0"
def message(root):
 raw=(PROFILE+b"\0"+root["network"]+be(root["generation"])+be(root["expiry"])+root["previous"]+
 role_wire(root["offline"],"big")+b"".join(bytes([k])+role_wire(v,"big") for k,v in sorted(root["roles"].items())))
 return PROFILE+b"\0"+hashlib.sha512(raw).digest()
def checkpoint(msg,now):
 return hashlib.sha256(b"TRNM/Release/PQ/Checkpoint/v1\0"+bytes(32)+be(now)+be(len(msg))+msg).digest()
keys=[]
for i in range(5):
 seedbuf=buffer(bytes([i+1])*32);seed=pq["seed_copy"](seedbuf,32);assert seed.status==0
 identity=pq["public_spki_from_seed"](seed.value);assert identity.status==0 and pq["kind"](identity.value)==100
 keys.append((data(pq["identity_key_id"](identity.value)),data(pq["identity_spki"](identity.value))))
 assert pq["drop"](identity.value)==0;assert pq["drop"](seed.value)==0
root={"network":bytes([17])*32,"generation":1,"expiry":1000,"previous":bytes(32),"offline":(1,[keys[0]]),"roles":{i:(1,[keys[i]]) for i in range(1,5)}}
raw=wire(root);msg=message(root);pin=hashlib.sha256(msg).digest();pinbuf=buffer(pin)
r=root_object(raw)
m=ok(n["root_signing_message"](r),4)
actual_message=data(n["message_bytes"](m))
record("message_bytes_before_comparison",{"actual":actual_message.hex(),"expected":msg.hex()})
assert actual_message==msg
record("actual_native_root_message",{"bytes":len(msg),"hex":msg.hex()})
d=ok(n["root_digest"](r),5);assert data(n["digest_bytes"](d))==pin
record("actual_native_root_digest",pin.hex())
material=ok(n["initial_prepare_pinned"](r,pinbuf,10),2)
assert n["initial_matches_root"](material,r,pinbuf)==1
a=ok(n["bootstrap_pinned"](r,pinbuf,10),3)
b=ok(n["bootstrap_pinned_with_material"](r,pinbuf,21,material),3)
for obj,now in ((a,10),(b,21)):
 assert data(n["authority_checkpoint"](obj))==checkpoint(msg,now)
 assert data(n["authority_root_digest"](obj))==pin
 assert n["authority_root_generation"](obj)==1
 for role in range(1,5):
  assert n["authority_role_version"](obj,role)==0
  assert data(n["authority_current_content"](obj,role))==b""
record("independent_initial_times",[data(n["authority_checkpoint"](x)).hex() for x in (a,b)])
variants=[]
x=copy.deepcopy(root);x["expiry"]=10;x["offline"]=(0,[]);variants.append(("header-before-threshold",x,3))
x=copy.deepcopy(root);x["offline"]=(0,[keys[0]]);variants.append(("threshold",x,1))
x=copy.deepcopy(root);x["offline"]=(1,[(keys[0][0],keys[0][1][:-1])]);variants.append(("strict-spki",x,2))
x=copy.deepcopy(root);del x["roles"][4];variants.append(("missing-role",x,4))
x=copy.deepcopy(root);x["roles"][1]=(1,[keys[0]]);variants.append(("cross-role",x,5))
x=copy.deepcopy(root);x["roles"][1]=(1,sorted([keys[0],(keys[1][0],keys[1][1][:-1])]))
variants.append(("whole-role-key-before-cross-role",x,2))
x=copy.deepcopy(root);x["expiry"]=999;variants.append(("otherwise-valid-different-root",x,6))
for label,changed,expected in variants:
 rr=root_object(wire(changed))
 for op in ("initial_prepare_pinned","bootstrap_pinned","bootstrap_pinned_with_material"):
  result=n[op](rr,pinbuf,10,material) if op.endswith("with_material") else n[op](rr,pinbuf,10)
  err=ok(result,255);assert n["error_code"](err)==expected,(label,op,n["error_code"](err),expected)
  text=ok(n["error_display"](err),6)
  assert data(n["text_bytes"](text)).startswith(b"PQ release rejected: ")
  n["drop"](text);n["drop"](err)
 n["drop"](rr);record(label,expected)
def one(i):
 obj=ok(n["bootstrap_pinned_with_material"](r,pinbuf,20+i,material),3)
 got=data(n["authority_checkpoint"](obj));assert got==checkpoint(msg,20+i)
 assert n["drop"](obj)==0
 return got.hex()
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
 result=list(pool.map(one,range(32)))
record("concurrent_immutable_material_bootstrap",len(result))
for obj in (material,r,m,d):assert n["drop"](obj)==0
for obj,now in ((a,10),(b,21)):
 assert data(n["authority_checkpoint"](obj))==checkpoint(msg,now)
 assert data(n["authority_root_digest"](obj))==pin
 assert n["drop"](obj)==0
record("authority_survives_root_and_material_drop",True)
(out/"fixture.json").write_text(json.dumps({"root_rlr1":raw.hex(),"message":msg.hex(),"pin":pin.hex()},indent=2)+"\n")
(out/"report.json").write_text(json.dumps({"status":"PASS","groups":len(rows),"actual_native":True,"original_rust_qualified":False},indent=2)+"\n")
print(json.dumps({"status":"PASS","groups":len(rows),"original_rust_qualified":False}))
