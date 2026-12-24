"""Exact retained Rust generic decode blank filter and native whitespace helper."""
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
SOURCE=ROOT/"hia/src/worker_agent/journal_blank_record.hepta"
PREVIOUS=ROOT/"hia/src/worker_agent/journal_record_capacity.hepta"
ORIGINAL=ROOT/"trillionnium/crates/trnm-worker-agent/src/worker_journal.rs"
OLD_DECODE=b'pub(crate) fn decode<T: DeserializeOwned>(bytes: &[u8]) -> Result<Vec<T>> {\n    std::str::from_utf8(bytes)?\n        .lines()\n        .filter(|line| !line.trim().is_empty())\n        .map(|line| serde_json::from_str(line).context("invalid worker journal record"))\n        .collect()\n}\n'
DECODE_SHA='25e9b1d72c2f244a008a0c5558b4bcb48d7780fde24aa8d8f9aad2ab2dfa6c4c'
EXPRESSION=b'!line.trim().is_empty()'
EXPRESSION_SHA='9218bf811dd607cc011c647ab2ecbce8c8593316b2e37dcdaa50c088d5d6b98f'
HELPER_SHA='d8be2d85e87c334910c7751009fe1b2f780b935f4e7932d23ed38ff2d204ee8e'
OUTPUT=b"\xa5"*7
SCRATCH=b"\x7d"*17

class WorkerJournalBlankRecord(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        old=PREVIOUS.read_bytes();start=old.index(b"fn space_width(")
        end=old.index(b"\nend\n",start)+5;helper=old[start:end]
        if hashlib.sha256(helper).hexdigest()!=HELPER_SHA or SOURCE.read_bytes().count(helper)!=1 or b"buffer.store" in helper:
            raise ValueError("Retained exact whitespace helper differs")
        if ORIGINAL.read_bytes().count(OLD_DECODE)!=1 or hashlib.sha256(OLD_DECODE).hexdigest()!=DECODE_SHA or OLD_DECODE.count(EXPRESSION)!=1 or hashlib.sha256(EXPRESSION).hexdigest()!=EXPRESSION_SHA:
            raise ValueError("Retained exact Rust decode filter differs")
        pin=tomllib.loads((ROOT/"rust-toolchain.toml").read_text())["toolchain"]["channel"]
        rustc=os.environ.get("RUSTC","rustc")
        if subprocess.check_output([rustc,"--version"],text=True).split()[:2]!=["rustc",pin]:
            raise ValueError("Exact old filter requires pinned Rust")
        tmp=tempfile.TemporaryDirectory(prefix="trnm-journal-blank-record-");cls.addClassCleanup(tmp.cleanup)
        folder=Path(tmp.name);source=folder/"oracle.rs"
        source.write_bytes(b"use std::io::{self,Read,Write};\nfn retained_nonblank(line:&str)->bool {"+EXPRESSION+b"}"+br"""
fn main()->io::Result<()> {
 let mut input=Vec::new();io::stdin().read_to_end(&mut input)?;
 let mut rest=input.as_slice();let mut result=Vec::new();
 while !rest.is_empty() {
  let (extent,tail)=rest.split_at(4);
  let n=u32::from_le_bytes(extent.try_into().unwrap()) as usize;
  let (data,next)=tail.split_at(n);
  let line=std::str::from_utf8(data).unwrap();
  result.extend_from_slice(&((!retained_nonblank(line)) as u32).to_le_bytes());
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

    def parity(self,values):
        packets=[s.encode() for s in values]
        wire=b"".join(struct.pack("<I",len(x))+x for x in packets)
        result=subprocess.run([str(self.oracle)],input=wire,capture_output=True,check=True,timeout=30).stdout
        self.assertEqual(len(result),4*len(packets))
        expected=[int.from_bytes(result[i:i+4],"little") for i in range(0,len(result),4)]
        for mode,module in self.native.items():
            with self.subTest(mode=mode):
                self.assertEqual(module.exports,frozenset({"f0"}))
                actual=module.call_many([("f0",(x,OUTPUT,SCRATCH)) for x in packets],timeout=60)
                for row,packet,wanted in zip(actual,packets,expected,strict=True):
                    row.require_returned()
                    self.assertEqual((row.value,tuple(row.arguments)),(wanted,(packet,OUTPUT,SCRATCH)))

    def test_ascii_and_unicode_whitespace_boundaries(self):
        selected=[0x85,0xa0,0x1680,*range(0x2000,0x200b),0x2028,0x2029,0x202f,0x205f,0x3000,0xfeff,0x180e,0x200b,0x200d,0x34f]
        self.parity(["",*[chr(x) for x in range(256)],*[chr(x) for x in selected],*[chr(x) for x in range(0x1fff,0x2071)],"\r\n","\u3000x","x\u3000","\u3000\u0085\t","中","😀"])

    def test_seeded_mixed_and_blank_scalars(self):
        rng=random.Random(162013)
        spaces=[" ","\t","\n","\r","\u0085","\u00a0","\u1680","\u2000","\u200a","\u2028","\u2029","\u202f","\u205f","\u3000"]
        mixed=spaces+["x","中","😀","\x00","\ufeff","\u180e","\u200b","\u200d"]
        self.parity(["".join(rng.choices(spaces,k=rng.randrange(100))) for _ in range(512)]+["".join(rng.choices(mixed,k=rng.randrange(100))) for _ in range(1024)])

    def test_large_blank_and_early_late_nonblank(self):
        ascii_blank=" "*(1048576-3)
        unicode_blank="\u3000"*349525
        self.parity([ascii_blank,"x"+ascii_blank,ascii_blank+"x",unicode_blank,"x"+unicode_blank,unicode_blank+"x"])
