#!/usr/bin/env python3
"""Re-extract exact historical Node call and pinned Rust 1.95 source fragments."""
import argparse,hashlib,json
from pathlib import Path
HERE=Path(__file__).resolve().parent
INGRESS_SHA="661e69aeb334ee31089b9191c2f68cc3ea50cdabfc03f6f6f65de856ef15bdf4"
BINDING_SHA="0fecc7a0dfad4ac797c5e57d17a54008d9ed49f9bf6345a47b9b279274cc2c19"
SOURCES={
 "library/std/src/sys/net/connection/socket/mod.rs":[("fn ip_v4_addr_from_c(","\n}","stdlib-ipv4-original.rs"),("fn ip_v6_addr_from_c(","\n}","stdlib-ipv6-original.rs"),("fn socket_addr_v4_from_c(","\n}","stdlib-v4-original.rs"),("fn socket_addr_v6_from_c(","\n}","stdlib-v6-original.rs"),("unsafe fn socket_addr_from_c(","\n}","stdlib-conversion-original.rs"),("unsafe fn sockname<F>(","\n}","stdlib-sockname-original.rs"),("    pub fn peer_addr(&self)","\n    }","stdlib-peer-original.rs")],
 "library/std/src/sys/pal/unix/mod.rs":[("pub fn cvt<T: IsMinusOne>","\n}","stdlib-cvt-original.rs")],
}
def sha(b):return hashlib.sha256(b).hexdigest()
def ident(b):return {"bytes":len(b),"sha256":sha(b)}
def verify(ingress,rust_src):
 binding=(HERE/"original-binding.json").read_bytes()
 if sha(binding)!=BINDING_SHA:raise ValueError("original authority changed")
 d=json.loads(binding);b=ingress.read_bytes()
 if sha(b)!=INGRESS_SHA or ident(b)!=d["original_ingress"]:raise ValueError("historical ingress changed")
 lines=b.decode().splitlines(keepends=True)
 hits=[i for i,l in enumerate(lines) if "TcpStream::connect_timeout(&stream.peer_addr()?, remaining)?" in l]
 if [i+1 for i in hits]!=[1127]:raise ValueError("original caller changed")
 i=hits[0];ctx=(f"original lines {i-4+1}-{i+5}\n"+"".join(lines[i-4:i+5])).encode()
 if ctx!=(HERE/"ingress-caller-original.txt").read_bytes():raise ValueError("retained caller changed")
 if set(d["stdlib_files"])!=set(SOURCES):raise ValueError("stdlib inventory changed")
 for name,rows in SOURCES.items():
  raw=(rust_src/name).read_bytes()
  if ident(raw)!=d["stdlib_files"][name]:raise ValueError("original Rust source changed: "+name)
  text=raw.decode()
  for needle,tail,out in rows:
   i=text.index(needle);j=text.index(tail,i)+len(tail);fragment=(text[i:j]+"\n").encode()
   if fragment!=(HERE/out).read_bytes():raise ValueError("retained Rust fragment changed: "+out)
 for name,pin in d["snapshots"].items():
  if ident((HERE/name).read_bytes())!=pin:raise ValueError("snapshot changed: "+name)
 return d
if __name__=="__main__":
 p=argparse.ArgumentParser();p.add_argument("--ingress",type=Path,required=True);p.add_argument("--rust-src",type=Path,required=True);a=p.parse_args()
 print(json.dumps(verify(a.ingress,a.rust_src),sort_keys=True,indent=2))
