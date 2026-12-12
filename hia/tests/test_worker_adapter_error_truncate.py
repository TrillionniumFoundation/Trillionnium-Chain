"""Frozen Worker diagnostic text vs both stock native backends."""
from hashlib import sha256
import json
import os
from pathlib import Path
import random
import struct
import subprocess
import tempfile
import tomllib
import unittest

from hia.tests.native_support import NativeModule
from hia.tests.test_worker_audit_active_scope import active_block

ROOT=Path(__file__).resolve().parents[2]
WORKER=ROOT/"trillionnium/crates/trnm-worker-agent/src"
SOURCE=ROOT/"hia/src/worker_agent/adapter_error_truncate.hepta"
PINS={
    "adapter_retry_policy.rs":"4add43348ef333dc6c120a5d2d79774d9601bf7dc3c3915cb55958bfc95eceb3",
    "adapter_retry_ops.rs":"70758bbca4b45cf8a27c9eac0e7eb55df6c72dd72789626585a41441fea00851",
}


def rust_observation(directory,wire):
    sources={name:(WORKER/name).read_bytes() for name in PINS}
    if {name:sha256(raw).hexdigest() for name,raw in sources.items()}!=PINS:
        raise ValueError("Frozen Worker source changed")
    policy=sources["adapter_retry_policy.rs"]
    ops=sources["adapter_retry_ops.rs"]
    if any(ops.count(b"truncate_for_error(&"+stream+b", 512)")!=1
           for stream in (b"stdout",b"stderr")):
        raise ValueError("Active Worker formatter callsites changed")
    original=active_block(policy,b"pub(crate) fn truncate_for_error(")
    rustc=os.environ.get("RUSTC","rustc")
    pin=tomllib.loads((ROOT/"rust-toolchain.toml").read_text())["toolchain"]["channel"]
    if subprocess.check_output([rustc,"--version"],timeout=10).decode().split()[:2]!=["rustc",pin]:
        raise ValueError("Pinned original Rust required")
    src=directory/"worker_error_reference.rs"
    program=directory/"worker_error_reference"
    src.write_bytes(original+br"""
use std::io::{self, Read, Write};
fn take_word(input: &[u8]) -> u64 {
    u64::from_le_bytes(input[..8].try_into().unwrap())
}
fn main() -> io::Result<()> {
    let mut raw = Vec::new();
    io::stdin().read_to_end(&mut raw)?;
    let mut rest = raw.as_slice();
    let mut out = io::BufWriter::new(io::stdout().lock());
    while !rest.is_empty() {
        let max = usize::try_from(take_word(rest)).unwrap();
        let n = usize::try_from(take_word(&rest[8..])).unwrap();
        let text = std::str::from_utf8(&rest[16..16+n]).unwrap();
        let result = truncate_for_error(text, max);
        out.write_all(&(result.len() as u64).to_le_bytes())?;
        out.write_all(result.as_bytes())?;
        rest = &rest[16+n..];
    }
    out.flush()
}
""")
    subprocess.run([rustc,"--edition=2021","-Dwarnings",str(src),"-o",str(program)],
                   capture_output=True,check=True,timeout=25)
    observed=subprocess.run([str(program)],input=wire,capture_output=True,check=True,timeout=15)
    if observed.stderr:
        raise ValueError("Original formatter produced unexpected stderr")
    return observed.stdout,sha256(original).hexdigest()


class WorkerAdapterErrorTruncate(unittest.TestCase):
    def test_exact_unicode_diagnostic_rendering_original_and_both_stocks(self):
        mixed="A\0🇨🇳e\u0301\u200d你好🙂Z"
        vectors=[(s.encode(),n) for s in ("",mixed,"a"*9,"a"*10,"a"*99,"a"*100,"🙂"*512,"🙂"*513)
                 for n in (0,1,2,3,9,99,511,512,513,(1<<64)-1)]
        rng=random.Random(2505)
        alphabet=["a"," ","\t","©","𐀀","\u0301","雅","\u3000","🤷","\n","\u007f"]
        for _ in range(40):
            s="".join(rng.choice(alphabet) for _ in range(rng.randrange(110)))
            vectors.append((s.encode(),rng.randrange(110)))
        vectors.extend(((b"x"*65536,65535),("🌌".encode()*16384,512)))
        request=b"".join(struct.pack("<QQ",c,len(raw))+raw for raw,c in vectors)
        with tempfile.TemporaryDirectory(prefix="trnm-worker-error-trunc-") as tmp:
            original,pin=rust_observation(Path(tmp),request)
        at=0
        expected=[]
        for _ in vectors:
            width,=struct.unpack_from("<Q",original,at)
            expected.append(original[at:at+8+width])
            at+=8+width
        self.assertEqual(at,len(original))
        self.assertEqual(expected[10][8:],"…(truncated, 11 chars total)".encode())
        self.assertEqual(expected[-1][8:],"🌌".encode()*512+"…(truncated, 16384 chars total)".encode())
        proof={}
        for backend in ("direct","selfhost"):
            with self.subTest(backend=backend), NativeModule(SOURCE,backend=backend,byte_exports=("f0",)) as mod:
                self.assertEqual(mod.exports, frozenset({"f0"}))
                proof[backend]=dict(artifact=mod.artifact_sha256,closure=mod.receipt["chain_migration"])
                def call(frame,want,raw,cap):
                    sentinel=b"\xb1"*cap
                    scratch=b"z"*19
                    got=mod.call("f0",[frame,sentinel,scratch]).require_returned()
                    self.assertEqual((got.abi_status,got.value,got.arguments),
                                     (0,want,[frame,raw+sentinel[len(raw):],scratch]))
                for i,((raw,num),exp) in enumerate(zip(vectors,expected,strict=True)):
                    frame=b"WET00001"+struct.pack("<Q",num)+raw
                    call(frame,0,exp,len(exp)+(i%2)*7)
                ordinary=b"WET00001"+bytes(8)+mixed.encode()
                for invalid in (ordinary[:15],b"NOPE0001"+ordinary[8:],
                                ordinary[:16]+b"x"*65537,ordinary[:16]+b"a\xe2",
                                ordinary[:16]+b"a\xff"):
                    call(invalid,100,b"",128)
                call(ordinary,102,b"",len(expected[10])-1)
                call(b"WET00001"+bytes(8),102,b"",7)
        self.assertNotEqual(proof["direct"]["artifact"],proof["selfhost"]["artifact"])
        if target:=os.environ.get("HIA_WORKER_TRUNCATE_PROOF"):
            Path(target).write_text(json.dumps(dict(sources=PINS,original_function=pin,
                original_output=sha256(original).hexdigest(),cases=len(vectors),native=proof),
                indent=2,sort_keys=True)+"\n")
