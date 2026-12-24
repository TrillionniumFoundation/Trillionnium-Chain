"""Actual retained Rust nonblank-count expression vs both native HIA backends."""
import hashlib
import os
from pathlib import Path
import random
import subprocess
import tempfile
import tomllib
import unittest
from hia.tests.native_support import NativeModule

ROOT=Path(__file__).resolve().parents[2]
SOURCE=ROOT/"hia/src/worker_agent/journal_record_capacity.hepta"
ORIGINAL=ROOT/"trillionnium/crates/trnm-worker-agent/src/worker_journal.rs"
EXPRESSION=b'raw.lines()\n            .filter(|line| !line.trim().is_empty())\n            .take(MAX_LOG_RECORDS + 1)\n            .count()'
EXPRESSION_SHA='d563157c43e2cbf4264d4f35e74da9c44c90c2dda27f655041ca42af8cc7e0d6'
OUTPUT=b"\xa5"*7
SCRATCH=b"\x7d"*17

class WorkerJournalRecordCapacity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp=tempfile.TemporaryDirectory(prefix="trnm-journal-capacity-")
        cls.addClassCleanup(tmp.cleanup)
        folder=Path(tmp.name)
        raw=ORIGINAL.read_bytes()
        if raw.count(EXPRESSION)!=1 or hashlib.sha256(EXPRESSION).hexdigest()!=EXPRESSION_SHA:
            raise ValueError("retained original Worker record count expression changed")
        pin=tomllib.loads((ROOT/"rust-toolchain.toml").read_text())["toolchain"]["channel"]
        rustc=os.environ.get("RUSTC","rustc")
        if subprocess.check_output([rustc,"--version"],text=True).split()[:2]!=["rustc",pin]:
            raise ValueError("original Worker reference requires pinned rustc")
        source=folder/"oracle.rs"
        source.write_bytes(b"use std::io::{self, Read, Write};\nconst MAX_LOG_RECORDS: usize = 100000;\nfn count(raw:&str)->usize {"+EXPRESSION+b"}"+br"""
fn main()->io::Result<()> {
    let mut packet=Vec::new();io::stdin().read_to_end(&mut packet)?;
    let mut rest=packet.as_slice();let mut output=Vec::new();
    while !rest.is_empty() {
        let (size,tail)=rest.split_at(4);
        let n=u32::from_le_bytes(size.try_into().unwrap()) as usize;
        let (data,next)=tail.split_at(n);
        let raw=std::str::from_utf8(data).unwrap();
        output.extend_from_slice(&(count(raw) as u32).to_le_bytes());rest=next;
    }
    io::stdout().write_all(&output)
}
""")
        cls.oracle=folder/"oracle"
        subprocess.run([rustc,"--edition=2021","-Dwarnings",str(source),"-o",str(cls.oracle)],check=True,capture_output=True,timeout=30)
        cls.native={}
        for mode in ("selfhost","direct"):
            module=NativeModule(SOURCE,backend=mode,byte_exports=("f0",));cls.addClassCleanup(module.close);cls.native[mode]=module
    def parity(self, strings):
        data=[s.encode() for s in strings]
        request=b"".join(len(raw).to_bytes(4,"little")+raw for raw in data)
        wire=subprocess.run([str(self.oracle)],input=request,capture_output=True,check=True,timeout=30).stdout
        self.assertEqual(len(wire),4*len(data))
        expected=[int.from_bytes(wire[i:i+4],"little") for i in range(0,len(wire),4)]
        for mode,module in self.native.items():
            with self.subTest(mode=mode):
                self.assertEqual(module.exports,frozenset({"f0"}))
                results=module.call_many([("f0",(raw,OUTPUT,SCRATCH)) for raw in data],timeout=60)
                for actual,raw,wanted in zip(results,data,expected,strict=True):
                    actual.require_returned()
                    self.assertEqual((actual.value,tuple(actual.arguments)),(wanted,(raw,OUTPUT,SCRATCH)))
    def test_boundaries(self):
        self.parity(["", "\n", "\r\n", "\u0085", "a\n", "\u3000\n", "\ufeff", "\x00",
            "x\r\n"*99999,"x\r\n"*100000,"x\r\n"*100001,"x\r\n"*100009,
            "\u3000\n"*50000+"x\n"*100000,"\u2000"*100000+"\n"])
    def test_seeded_unicode_mixed_lines(self):
        rng=random.Random(82401)
        whitespace=[chr(n) for n in [9,10,11,12,13,32,0x85,0xa0,0x1680,*range(0x2000,0x200b),0x2028,0x2029,0x202f,0x205f,0x3000]]
        tokens=whitespace+["x","中","😀","\x00","\ufeff","\u180e","\u200b","\u200d","\u034f","\u202e"]
        self.parity([chr(n) for n in range(128)]+tokens+[chr(n) for n in range(0x2000,0x2070)]
                    +["".join(rng.choices(tokens,k=rng.randrange(0,80))) for _ in range(512)])
