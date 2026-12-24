"""Actual exact retained raw CR/LF expression and helper vs both native backends."""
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
SOURCE=ROOT/"hia/src/worker_agent/journal_append_line_break.hepta"
PREVIOUS=ROOT/"hia/src/worker_agent/journal_append_policy.hepta"
ORIGINAL=ROOT/"trillionnium/crates/trnm-worker-agent/src/worker_journal.rs"
EXPRESSION=b"!line.contains(['\\n', '\\r'])"
EXPRESSION_SHA='c9d5da468c4c4cdaff1c66357e716a796cc5adf85ad46c0438a61316123f26e7'
HELPER_SHA='4540edffc392ccedc3b50a21b39c8aa49c8824f64f71b9649efe168c1c02c1cd'
OUTPUT=b"\xa5"*7
SCRATCH=b"\x7d"*17

class WorkerJournalAppendLineBreak(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        old=PREVIOUS.read_bytes()
        start=old.index(b"fn wja_line_break(")
        end=old.index(b"\nend\n",start)+5
        helper=old[start:end]
        if hashlib.sha256(helper).hexdigest()!=HELPER_SHA or SOURCE.read_bytes().count(helper)!=1 or b"branch v18 done(v9) loop(v8,v20,v10)" not in helper or b"buffer.store" in helper:
            raise ValueError("Retained exact early-terminating byte helper differs")
        if ORIGINAL.read_bytes().count(EXPRESSION)!=1 or hashlib.sha256(EXPRESSION).hexdigest()!=EXPRESSION_SHA:
            raise ValueError("Retained exact Rust append precondition differs")
        pin=tomllib.loads((ROOT/"rust-toolchain.toml").read_text())["toolchain"]["channel"]
        rustc=os.environ.get("RUSTC","rustc")
        if subprocess.check_output([rustc,"--version"],text=True).split()[:2]!=["rustc",pin]:
            raise ValueError("Original Worker reference requires pinned Rust")
        tmp=tempfile.TemporaryDirectory(prefix="trnm-journal-line-break-");cls.addClassCleanup(tmp.cleanup)
        folder=Path(tmp.name);source=folder/"oracle.rs"
        source.write_bytes(b"use std::io::{self,Read,Write};\nfn allowed(line:&str)->bool {"+EXPRESSION+b"}"+br"""
fn main()->io::Result<()> {
 let mut input=Vec::new();io::stdin().read_to_end(&mut input)?;
 let mut rest=input.as_slice();let mut result=Vec::new();
 while !rest.is_empty() {
  let (extent,tail)=rest.split_at(4);
  let n=u32::from_le_bytes(extent.try_into().unwrap()) as usize;
  let (data,next)=tail.split_at(n);
  let line=std::str::from_utf8(data).unwrap();
  result.extend_from_slice(&((!allowed(line)) as u32).to_le_bytes());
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
                actual=module.call_many([("f0",(raw,OUTPUT,SCRATCH)) for raw in packets],timeout=60)
                for row,packet,wanted in zip(actual,packets,expected,strict=True):
                    row.require_returned()
                    self.assertEqual((row.value,tuple(row.arguments)),(wanted,(packet,OUTPUT,SCRATCH)))

    def test_ascii_and_unicode_boundaries(self):
        values=["",*[chr(x) for x in range(128)],"\n","\r","\r\n","\\n","\\r","\x00","\u0085","\u2028","\u2029","中","😀"]
        for marker in ("\n","\r","\r\n","\u0085","\u2028","\u2029","\\n","\\r"):
            values.extend([marker+"tail","prefix"+marker,"prefix"+marker+"suffix"])
        self.parity(values)

    def test_seeded_mixed_scalars(self):
        rng=random.Random(312694)
        tokens=["\n","\r","\r\n","\u0085","\u2028","\u2029","\u3000","\ufeff","\x00","\\n","\\r","x","中","😀"]
        self.parity(["".join(rng.choices(tokens,k=rng.randrange(0,100))) for _ in range(1024)])

    def test_large_first_last_and_absent(self):
        long="x"*(1048576-3)
        self.parity([long,"\n"+long,long+"\r",long[:524288]+"\n"+long[524288:],long+"\u2028"])
