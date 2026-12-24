#!/usr/bin/env python3
"""Bind original Node and Rust std source snapshots before standalone replay."""
import argparse,hashlib,json
from pathlib import Path

HERE=Path(__file__).resolve().parent
INGRESS_SHA="661e69aeb334ee31089b9191c2f68cc3ea50cdabfc03f6f6f65de856ef15bdf4"
PREFIX="library/std/src/sys/net/connection/socket/"
STDLIB={
 PREFIX+"unix.rs":("    pub fn set_nodelay(","\n    }","rust-std-nodelay-exact.rs"),
 PREFIX+"mod.rs":("pub unsafe fn setsockopt<T>(","\n}","rust-std-setsockopt-exact.rs"),
 "library/std/src/sys/pal/unix/mod.rs":("pub fn cvt<T: IsMinusOne>","\n}","rust-std-cvt-exact.rs"),
}
STD_PINS={
 PREFIX+"mod.rs":{"bytes":27823,"sha256":"09c99b4e2060d825de761a5cd839e6dae61242afa7e698e8e4562ed015b0cd1b"},
 PREFIX+"unix.rs":{"bytes":25222,"sha256":"0a196515a392a124277b9d5f13e7585e8d3a79beb223f10192d901440c118fd0"},
 "library/std/src/sys/pal/unix/mod.rs":{"bytes":13793,"sha256":"4a0fe2ece40299f70a5c4a028154c36d318153d2da3d72b88e0e578454ba6c83"},
}
def ident(b):
 return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def verify(ingress,rust_src):
 b=ingress.read_bytes()
 if ident(b)["sha256"]!=INGRESS_SHA:raise ValueError("original Git ingress bytes differ")
 lines=b.decode().splitlines(keepends=True)
 indices=[i for i,l in enumerate(lines) if "set_nodelay(true)?" in l]
 if [i+1 for i in indices]!=[1104,1128,1931,2324,4083]:raise ValueError("original callsites differ")
 ctx="".join(f"original lines {i-3+1}-{i+4}\n"+"".join(lines[i-3:i+4])+"\n" for i in indices)
 if ctx!=(HERE/"ingress-callers-original.txt").read_text():raise ValueError("retained Node contexts differ")
 manifest=json.loads((HERE/"std-source-identities.json").read_text())
 if manifest!=STD_PINS or set(manifest)!=set(STDLIB):raise ValueError("stdlib source inventory differs")
 for name,(needle,tail,out) in STDLIB.items():
  raw=(rust_src/name).read_bytes()
  if ident(raw)!=manifest[name]:raise ValueError("original std source differs: "+name)
  text=raw.decode();i=text.index(needle);j=text.index(tail,i)+len(tail)
  if text[i:j]+"\n"!=(HERE/out).read_text():raise ValueError("retained original fragment differs: "+out)
 return {"original_ingress":ident(b),"stdlib":manifest,"original_callsites":[i+1 for i in indices]}
if __name__=="__main__":
 p=argparse.ArgumentParser();p.add_argument("--ingress",type=Path,required=True);p.add_argument("--rust-src",type=Path,required=True);a=p.parse_args()
 print(json.dumps(verify(a.ingress,a.rust_src),sort_keys=True,indent=2))
