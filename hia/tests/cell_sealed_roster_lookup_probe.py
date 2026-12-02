"""Actual original selected sealed file uses the private native roster ordinal."""
from hashlib import sha256
import os
from pathlib import Path
import sys

from hia.tests import cell_host_handoff_descriptor_probe as descriptor
from hia.tests.native_support import NativeModule
from hia.tests.test_da_cell_adoption_transition import ROOT, run

SOURCE = ROOT / "hia/src/data_availability/cell_sealed_roster_lookup.hepta"
WORKER = Path(__file__).with_name("cell_sealed_roster_lookup_worker.py")
RUST = Path(__file__).with_name("rust_da_cell_sealed_roster_lookup.rs")
FROZEN = "5aa3eb47e0f1e380a89e785b6e4f42745a4f3e55d0f7618c52735d47d410889d"
ANCHOR = b"""        let index = self
            .resident
            .closure
            .files()
            .binary_search_by(|declared| declared.path.as_str().cmp(path))
            .map_err(|_| CellErrorV1::Invalid("sealed loader undeclared path"))?;
        let declared = &self.resident.closure.files()[index];
        require(declared.role == role, "sealed loader declared role")?;
"""
PREFIX = b"""        let old_lookup = || -> CellResultV1<usize> {
"""
SUFFIX = b"""            Ok(index)
        };
        #[cfg(test)]
        let index = if std::env::var_os("TRNM_TEST_CSRL_IMAGE").is_some() {
            let actual = hia_test_sealed_member_index(self.resident.closure.files(), path, role);
            let independent = old_lookup();
            match (&actual, &independent) {
                (Ok(a), Ok(b)) => assert_eq!(a,b),
                (Err(CellErrorV1::Invalid(a)),Err(CellErrorV1::Invalid(b))) => assert_eq!(a,b),
                _ => panic!("native roster differs from exact original lookup"),
            }
            actual?
        } else {
            old_lookup()?
        };
        #[cfg(not(test))]
        let index = old_lookup()?;
        let declared = &self.resident.closure.files()[index];
"""
SUBSTITUTION = PREFIX + ANCHOR + SUFFIX


def instrument(raw, observed):
    if sha256(raw).hexdigest() != FROZEN or raw.count(ANCHOR) != 1 or observed.count(ANCHOR) != 1:
        raise ValueError("changed frozen actual original sealed roster selection")
    patched = observed.replace(ANCHOR, SUBSTITUTION)
    if patched.replace(SUBSTITUTION, ANCHOR) != observed:
        raise ValueError("sealed-roster instrumentation must be reversible")
    return patched + b"\n" + RUST.read_bytes()


POSITIVE = b"    assert_eq!(model_bytes.len(), 32769);\n"
EXACT_OWNED = b"""    {
        use std::os::fd::{AsFd, AsRawFd};
        use std::os::unix::fs::MetadataExt;
        assert!(matches!(
            result.model_file("not-declared.json", CellFileRoleV1::Base),
            Err(CellErrorV1::Invalid("sealed loader undeclared path"))
        ));
        assert!(matches!(
            result.model_file("base.bin", CellFileRoleV1::Configuration),
            Err(CellErrorV1::Invalid("sealed loader declared role"))
        ));
        let mut chosen = result.model_file("base.bin", CellFileRoleV1::Base).unwrap();
        let original = model_bundle.file("base.bin", CellFileRoleV1::Base).unwrap();
        assert_eq!(chosen.as_fd().as_raw_fd(), original.as_fd().as_raw_fd());
        let held = std::fs::File::from(chosen.as_fd().try_clone_to_owned().unwrap());
        let metadata = held.metadata().unwrap();
        assert_eq!(metadata.len(), 32769);
        assert_eq!(metadata.len(), chosen.payload_bytes());
        assert_eq!(metadata.nlink(), 0);
        assert_eq!(<[u8; 32]>::from(Sha256::digest(&model_bytes)), chosen.payload_sha256());
        let mut prefix = [0; 64];
        chosen.read_exact(&mut prefix).unwrap();
        assert_eq!(prefix.as_slice(), &model_bytes[..64]);
        let after = held.metadata().unwrap();
        assert_eq!((after.dev(), after.ino(), after.len()), (metadata.dev(), metadata.ino(), metadata.len()));
    }
"""

def original_fixture(raw, observed):
    original_pin = "51166b7155c14f21048d4bd249576317884c97bb81dd6fce304cfcd42b46be63"
    if sha256(raw).hexdigest() != original_pin or raw.count(POSITIVE) != 1 or observed.count(POSITIVE) != 1:
        raise ValueError("changed frozen CHB1 selected-file fixture")
    patched = observed.replace(POSITIVE, POSITIVE + EXACT_OWNED)
    if patched.replace(POSITIVE + EXACT_OWNED, POSITIVE) != observed:
        raise ValueError("sealed-roster fixture extension must be reversible")
    return patched


def controls():
    def frame(query, role, rows):
        fixed = lambda data: data.ljust(255, b"\0")
        return (len(rows).to_bytes(2, "little") + bytes((role, len(query))) + fixed(query)
                + b"".join(bytes((len(path), kind)) + fixed(path) for path, kind in rows))
    rows = [(b"base",1),(b"base.json",6),(b"runtime",6),(b"worker",6)]
    tests = [(frame(b"base",1,rows),0),(frame(b"base.json",6,rows),1),
             (frame(b"worker",6,rows),3),(frame(b"base",6,rows),257),
             (frame(b"base.jso",6,rows),256),(frame(b"",1,rows),256),
             (frame(b"runtime",6,rows+[rows[-1]]),258),
             (frame(b"runtime",6,rows[::-1]),258),
             (frame(b"runtime",6,rows[:-1]+[(b"worker",0)]),258),
             (frame(b"base",1,rows)[:-1],258)]
    largest = [(f"row-{i:03d}".encode(),1) for i in range(256)]
    tests.append((frame(b"row-255",1,largest),255))
    return tests


def verify(test, root, binary):
    env = {k:v for k,v in os.environ.items() if not k.startswith("TRNM_TEST_CSRL_")}
    cmd = [binary,"--exact",descriptor.CASE+descriptor.ORIGINAL[1],"--nocapture","--test-threads=1"]
    old = run(cmd,cwd=root,env=env,timeout=45)
    test.assertIn(b"1 passed; 0 failed",old.stdout)
    test.assertEqual(old.stderr,b"")
    test.assertNotIn(b"HIA_CSRL ",old.stdout)
    cases = controls()
    counts = []
    for backend in ("direct","selfhost"):
        with NativeModule(SOURCE,byte_exports=("f0",),backend=backend) as native:
            specs = [("f0",(raw,b"output",b"scratch")) for raw,_ in cases]
            for result,(_,want),(_,arguments) in zip(native.call_many(specs,timeout=30),
                                                      cases,specs,strict=True):
                result.require_returned()
                test.assertEqual((result.value,tuple(result.arguments)),(want,arguments))
            report = run(cmd,cwd=root,env={**env,
                "TRNM_TEST_CSRL_IMAGE":str(native.library),
                "TRNM_TEST_CSRL_SHA":native.artifact_sha256,
                "TRNM_TEST_CSRL_PYTHON":sys.executable,
                "TRNM_TEST_CSRL_WORKER":str(WORKER)},timeout=60)
            test.assertIn(b"1 passed; 0 failed",report.stdout)
            test.assertEqual(report.stderr,b"")
            rows = [(bytes.fromhex(parts[1].decode()),int(parts[2])) for line in report.stdout.splitlines()
                    if b"HIA_CSRL " in line for parts in (line[line.index(b"HIA_CSRL "):].split(),)]
            test.assertTrue(rows)
            test.assertIn((b"base.bin",257),rows)
            test.assertIn((b"not-declared.json",256),rows)
            test.assertTrue(any(path == b"base.bin" and code < 256 for path,code in rows))
            counts.append(len(rows))
            test.assertEqual(sha256(native.library.read_bytes()).hexdigest(),native.artifact_sha256)
    test.assertEqual(*counts)
    return {"original_native_sealed_roster_events_per_stock":counts[0],
            "native_private_sealed_roster_controls_per_stock":len(cases)}
