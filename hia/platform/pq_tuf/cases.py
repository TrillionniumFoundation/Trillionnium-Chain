"""Typed corpus; only the actual original function determines canonical bytes."""
import hashlib,json,struct
from hia.platform.execution_state.cases import node,object_pairs,primitive,tape
SCHEME="ml-dsa-65/1"
def cases():
 rows=[]
 def add(name,value=None,scheme=SCHEME,raw=None,public=False):
  value=tape(value) if raw is None else raw
  raw=struct.pack("<Q",len(scheme.encode()))+scheme.encode()+value
  rows.append(dict(name=name,request_hex=raw.hex(),public_crosscheck=public))
 add("empty",{},public=True)
 add("all-atoms",{"z":[None,False,True,0,(1<<64)-1,-(1<<63)]},public=True)
 add("unicode-control",{"λ":"\0\x01\t\n\r\\\"😀","a":"é","\0":[]},public=True)
 add("nested",{"z":[{"c":[1,2]},{"a":None}],"a":{"z":False,"x":{}}})
 for i,v in enumerate([None,False,True,0,-1,0.0,"",[],[None]]):add("non-object-"+str(i),v)
 for i,v in enumerate([0.0,-0.0,1.0,-1.25,1e100,5e-324]):add("float-"+str(i),{"x":v})
 for i,v in enumerate([0,1,9,10,99,100,(1<<31)-1,1<<31,(1<<32)-1,1<<32,(1<<63)-1,1<<63,(1<<64)-1,-1,-9,-10,-100,-(1<<31),-(1<<63)]):add("integer-"+str(i),{"n":v})
 schemes=["","ml-dsa","ml-dsa-65","ml-dsa-65/0","ml-dsa-65/01","ml-dsa-65/2","ml-dsa-44/1","ml-dsa-87/1","ML-DSA-65/1",SCHEME+" ",SCHEME+"\0","λ"*11,"ml-dsa-65/\x01"]
 for i,s in enumerate(schemes):
  for label,v in [("object",{}),("before-object",[]),("before-integer",{"x":1.0})]:add("scheme-"+label+"-"+str(i),v,scheme=s)
 for n in [0,1,2,3,7,8,15,16,103,104,111,112,119,120,127,128,129,247,248,255,256,257,4095,4096,4097]:add("string-size-"+str(n),{"x":"a"*n})
 for i,v in enumerate([chr(i) for i in range(32)]+["\x7f","\u0080","\u07ff","\u0800","\uffff","\U0010ffff","\"","\\"]):add("string-character-"+str(i),{v:"a"+v+"z"})
 keys=["","a","a\0","a\x7f","aλ","b","λ","😀","\U0010ffff"]
 add("reverse-object-keys",dict((k,i) for i,k in reversed(list(enumerate(keys)))))
 add("last-duplicate-wins",raw=b"JVT1"+object_pairs([("a",primitive(1.0)),("z",primitive(None)),("a",primitive(7))]))
 add("last-duplicate-float-refused",raw=b"JVT1"+object_pairs([("a",primitive(7)),("a",primitive(1.0))]))
 add("positive-signed-integer",raw=b"JVT1"+object_pairs([("n",node(4,struct.pack("<q",7)))]))
 for depth in (1,2,62,63,64,65):
  for kind in ("array","object"):
   v=None
   for _ in range(depth):v=[v] if kind=="array" else {"":v}
   add("depth-"+kind+"-"+str(depth),{"x":v})
 for delta in (-1,0,1):
  add("bytes-plain-"+str(delta),{"x":"a"*(1048576-8+delta)})
  v="\\"*((1048576-8)//2)+"a"*delta if delta>=0 else "\\"*((1048576-8)//2-1)+"a"
  add("bytes-escaped-"+str(delta),{"x":v})
  add("values-wide-"+str(delta),{"x":[None]*(65534+delta)})
 add("limit-before-late-float",{"a":"x"*1048576,"z":0.0})
 add("early-float-before-limit",{"a":0.0,"z":"x"*1048576})
 add("container-count-before-float",{"x":[0.0]+[None]*65535})
 add("large-key-before-float",{"x"*1048576:0.0})
 add("nested-count-below-limit",{"x":[[None]*65532]})
 add("nested-count-at-limit",{"x":[[None]*65533]})
 add("nested-count-over-limit",{"x":[[None]*65534]})
 for i in range(32):
  s=hashlib.sha256(str(i).encode()).digest()
  v={chr(97+j):[int(s[j]),bool(s[j]&1),None,{chr(0x3b1+j):"\\\"\n"*(s[j]%7)}] for j in reversed(range(8))}
  add("irregular-tree-"+str(i),v)
 assert len({r["name"] for r in rows})==len(rows)
 return rows
def canonical_bytes():
 return b"".join(json.dumps(r,sort_keys=True,separators=(",",":"),allow_nan=False).encode()+b"\n" for r in cases())
