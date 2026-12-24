"""Actual retained append+encode byte extent blocks vs both HIA backends."""
import hashlib
import os
from pathlib import Path
import random
import struct
import subprocess
import tempfile
import tomllib
import unittest
from hia.tests.native_support import NativeModule

ROOT=Path(__file__).resolve().parents[2]
SOURCE=ROOT/"hia/src/worker_agent/journal_byte_extent.hepta"
ORIGINAL=ROOT/"trillionnium/crates/trnm-worker-agent/src/worker_journal.rs"
APPEND=b'    let total = bytes\n        .len()\n        .checked_add(line.len())\n        .and_then(|n| n.checked_add(1))\n        .ok_or_else(|| anyhow!("worker journal length overflow"))?;\n    ensure!(\n        total as u64 <= MAX_LOG_BYTES,\n        "worker journal byte capacity"\n    );'
ENCODE=b'        let total = bytes\n            .len()\n            .checked_add(encoded.len())\n            .and_then(|n| n.checked_add(1))\n            .ok_or_else(|| anyhow!("worker journal length overflow"))?;\n        ensure!(\n            total as u64 <= MAX_LOG_BYTES,\n            "worker journal byte capacity"\n        );'
PINS=('fca01126363d6335e2ce4f647d268f8c6fd0b643bbfefe0bbdb0a59c4c947c57','4bab472ec75eb319d2960594f9e073a50f18433e49d90255213fd7783ce3abe3')
OUTPUT=b"\xa5"*7
SCRATCH=b"\x7d"*17
MAX=(1<<64)-1
CAP=64*1024*1024

class WorkerJournalByteExtent(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp=tempfile.TemporaryDirectory(prefix="trnm-journal-byte-extent-")
        cls.addClassCleanup(tmp.cleanup)
        folder=Path(tmp.name)
        raw=ORIGINAL.read_bytes()
        marker=b"#[cfg(not(worker_journal_byte_extent_hia))]\n"
        if raw.count(marker) not in (0,4):
            raise ValueError("Unexpected original byte-extent selection seams")
        raw=raw.replace(b"        "+marker,b"").replace(b"    "+marker,b"")
        if raw.count(APPEND)!=1 or raw.count(ENCODE)!=1 or tuple(hashlib.sha256(x).hexdigest() for x in (APPEND,ENCODE))!=PINS or raw.count(b"pub(crate) const MAX_LOG_BYTES: u64 = 64 * 1024 * 1024;")!=1:
            raise ValueError("Retained exact Worker capacity source differs")
        pin=tomllib.loads((ROOT/"rust-toolchain.toml").read_text())["toolchain"]["channel"]
        rustc=os.environ.get("RUSTC","rustc")
        if subprocess.check_output([rustc,"--version"],text=True).split()[:2]!=["rustc",pin]:
            raise ValueError("Original Worker reference requires pinned Rust")
        source=folder/"oracle.rs"
        source.write_bytes(br"""use std::io::{self, Read, Write};
const MAX_LOG_BYTES:u64=64*1024*1024;
struct Length(usize);
impl Length { fn len(&self)->usize { self.0 } }
macro_rules! anyhow { ($s:literal) => { $s } }
macro_rules! ensure { ($condition:expr,$s:literal) => { if !$condition {return Err($s);} } }
fn append(bytes:Length,line:Length)->Result<(), &'static str> {
"""+APPEND+br"""Ok(())
}
fn encode(bytes:Length,encoded:Length)->Result<(), &'static str> {
"""+ENCODE+br"""Ok(())
}
fn class(x:Result<(), &'static str>)->u32 { match x {
 Ok(())=>0,Err("worker journal length overflow")=>1,
 Err("worker journal byte capacity")=>2,Err(_)=>panic!("unexpected error")
} }
fn main()->io::Result<()> {
 assert_eq!(usize::BITS,64);
 let mut input=Vec::new(); io::stdin().read_to_end(&mut input)?;
 assert_eq!(input.len()%16,0);
 let mut result=Vec::new();
 for pair in input.chunks_exact(16) {
   let a=usize::from_le_bytes(pair[..8].try_into().unwrap());
   let b=usize::from_le_bytes(pair[8..].try_into().unwrap());
   let c=class(append(Length(a),Length(b)));
   assert_eq!(c,class(encode(Length(a),Length(b))));
   result.extend_from_slice(&c.to_le_bytes());
 }
 io::stdout().write_all(&result)
}
""")
        cls.oracle=folder/"oracle"
        subprocess.run([rustc,"--edition=2021","-Dwarnings",str(source),"-o",str(cls.oracle)],check=True,capture_output=True,timeout=30)
        cls.native={}
        for mode in ("selfhost","direct"):
            module=NativeModule(SOURCE,backend=mode,byte_exports=("f0",));cls.addClassCleanup(module.close);cls.native[mode]=module

    def parity(self,pairs):
        packets=[struct.pack("<QQ",a,b) for a,b in pairs]
        raw=subprocess.run([str(self.oracle)],input=b"".join(packets),capture_output=True,check=True,timeout=30).stdout
        self.assertEqual(len(raw),4*len(packets))
        expected=[int.from_bytes(raw[i:i+4],"little") for i in range(0,len(raw),4)]
        for mode,module in self.native.items():
            with self.subTest(mode=mode):
                self.assertEqual(module.exports,frozenset({"f0"}))
                results=module.call_many([("f0",(packet,OUTPUT,SCRATCH)) for packet in packets],timeout=60)
                for actual,packet,wanted in zip(results,packets,expected,strict=True):
                    actual.require_returned()
                    self.assertEqual((actual.value,tuple(actual.arguments)),(wanted,(packet,OUTPUT,SCRATCH)))

    def test_boundary_cross_product(self):
        rows=[0,1,2,CAP-2,CAP-1,CAP,CAP+1,1<<32,1<<63,MAX-2,MAX-1,MAX]
        self.parity([(a,b) for a in rows for b in rows])

    def test_seeded_full_domain_and_boundary_neighbors(self):
        rng=random.Random(254614)
        pairs=[(rng.getrandbits(64),rng.getrandbits(64)) for _ in range(1024)]
        for _ in range(512):
            a=rng.randrange(CAP+1)
            b=CAP-a
            for k in (-2,-1,0,1,2):
                if 0<=b+k<=MAX:pairs.append((a,b+k))
            a=rng.getrandbits(64)
            b=MAX-a
            for k in (-2,-1,0,1,2):
                if 0<=b+k<=MAX:pairs.append((a,b+k))
        self.parity(pairs)

    def test_malformed_extent_never_reads_or_writes(self):
        packets=[bytes([0x4e])*n for n in (*range(16),17,31,64)]
        for mode,module in self.native.items():
            results=module.call_many([("f0",(packet,OUTPUT,SCRATCH)) for packet in packets],timeout=30)
            for result,packet in zip(results,packets,strict=True):
                result.require_returned()
                self.assertEqual((result.value,tuple(result.arguments)),(3,(packet,OUTPUT,SCRATCH)))
