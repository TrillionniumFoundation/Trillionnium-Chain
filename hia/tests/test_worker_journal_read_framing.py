"""Exact final raw framing branch compared against pinned Rust, both actual native backends."""
from pathlib import Path
import hashlib
import os
import random
import struct
import subprocess
import tempfile
import tomllib
import unittest
from hia.tests.native_support import NativeModule

ROOT=Path(__file__).resolve().parents[2]
SOURCE=ROOT/"hia/src/worker_agent/journal_read_framing.hepta"
PREVIOUS=ROOT/"hia/src/worker_agent/journal_line_frame.hepta"
ORIGINAL=ROOT/"trillionnium/crates/trnm-worker-agent/src/worker_journal.rs"
EXPRESSION=br'bytes.is_empty() || bytes.ends_with(b"\n")'
EXPRESSION_SHA="1bcc52a9878a3ea4292dade2f592269915bc2e9cbe58f553bfe2316442e29b47"
BLOCKS_SHA="762a11b069559e13263bee9a94534eaf464704f170a1c3ab87c3086504902eef"
OUTPUT=b"\xa5"*7
SCRATCH=b"\x7d"*17

class WorkerJournalReadFraming(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        old=PREVIOUS.read_bytes()
        start=old.index(b"block final_byte(")
        end=old.index(b"block unicode(",start)
        blocks=old[start:end]
        source=SOURCE.read_bytes()
        if hashlib.sha256(blocks).hexdigest()!=BLOCKS_SHA or source.count(blocks)!=1 or source.count(b"buffer.load")!=1 or b"buffer.store" in source:
            raise ValueError("Retained exact single-read final-byte branch differs")
        if ORIGINAL.read_bytes().count(EXPRESSION)!=1 or hashlib.sha256(EXPRESSION).hexdigest()!=EXPRESSION_SHA:
            raise ValueError("Retained exact Rust raw framing differs")
        pin=tomllib.loads((ROOT/"rust-toolchain.toml").read_text())["toolchain"]["channel"]
        rustc=os.environ.get("RUSTC","rustc")
        if subprocess.check_output([rustc,"--version"],text=True).split()[:2]!=["rustc",pin]:
            raise ValueError("Original Worker reference requires pinned Rust")
        tmp=tempfile.TemporaryDirectory(prefix="trnm-journal-read-framing-");cls.addClassCleanup(tmp.cleanup)
        folder=Path(tmp.name);source=folder/"oracle.rs"
        source.write_bytes(b"use std::io::{self,Read,Write};\nfn complete(bytes:&[u8])->bool {"+EXPRESSION+b"}"+br"""
fn main()->io::Result<()> {
 let mut input=Vec::new();io::stdin().read_to_end(&mut input)?;
 let mut rest=input.as_slice();let mut result=Vec::new();
 while !rest.is_empty() {
  let (extent,tail)=rest.split_at(4);
  let n=u32::from_le_bytes(extent.try_into().unwrap()) as usize;
  let (data,next)=tail.split_at(n);
  result.extend_from_slice(&(complete(data) as u32).to_le_bytes());
  rest=next;
 }
 io::stdout().write_all(&result)
}
""")
        cls.oracle=folder/"oracle"
        subprocess.run([rustc,"--edition=2021","-Dwarnings",str(source),"-o",str(cls.oracle)],check=True,capture_output=True,timeout=30)
        cls.native={}
        for mode in ("selfhost","direct"):
            module=NativeModule(SOURCE,backend=mode,byte_exports=("f0",));cls.addClassCleanup(module.close);cls.native[mode]=module

    def parity(self,packets):
        wire=b"".join(struct.pack("<I",len(x))+x for x in packets)
        result=subprocess.run([str(self.oracle)],input=wire,capture_output=True,check=True,timeout=30).stdout
        self.assertEqual(len(result),4*len(packets))
        expected=[int.from_bytes(result[i:i+4],"little") for i in range(0,len(result),4)]
        for mode,module in self.native.items():
            with self.subTest(mode=mode):
                self.assertEqual(module.exports,frozenset({"f0"}))
                actual=module.call_many([("f0",(raw,OUTPUT,SCRATCH)) for raw in packets],timeout=60)
                for row,packet,wanted in zip(actual,packets,expected,strict=True):
                    row.require_returned()
                    self.assertEqual((row.value,tuple(row.arguments)),(wanted,(packet,OUTPUT,SCRATCH)))

    def test_empty_and_every_final_byte_across_lengths(self):
        for n in [1,2,3,7,8,15,16,31,32,63,64,255,256,4095,4096]:
            self.parity([b""]+[b"\xff"*(n-1)+bytes([last]) for last in range(256)])

    def test_seeded_raw_and_invalid_utf8(self):
        rng=random.Random(572301)
        self.parity([rng.randbytes(rng.randrange(0,512)) for _ in range(768)])
        self.parity([b"\xff\n",b"\xff",b"\r\n",b"x\nlast",b"x\n",b"\x00\n",b"\x00"])

    def test_boundaries_without_interior_scan_or_utf8(self):
        # Both-backend fixture has an explicit 1 MiB read span maximum.
        # The actual selected Rust link below tests through 64 MiB + 1.
        for n in [65535,65536,65537,1048575,1048576]:
            self.parity([b"\xff"*(n-1)+b"\n",b"\n"*(n-1)+b"\r"])
