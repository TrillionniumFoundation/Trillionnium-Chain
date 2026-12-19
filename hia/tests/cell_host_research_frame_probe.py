"""Compare the actual original held sender's prefix before stream IO."""
import hashlib
import os
from pathlib import Path

from hia.tests import cell_host_handoff_descriptor_probe as descriptor
from hia.tests.native_support import NativeModule
from hia.tests.test_da_cell_adoption_transition import ROOT, run

SOURCE = ROOT / "hia/src/data_availability/cell_host_research_frame.hepta"
RUST = Path(__file__).with_name("rust_da_cell_host_research_frame_probe.rs")
MODULE = descriptor.MODULE.with_suffix("") / "fd_handoff.rs"
TESTS = descriptor.MODULE.with_suffix("") / "tests/research_fds.rs"
PINS = ("7ab0ecc1688314320140208477dd650269c4df467f75f29d86199341156d2a08",
        "423263c14ae6d504d3eea2da68cbd00eb61f5fbe737f9a9ef869593e424b06cf")
BEGIN = b"        check(deadline, cancelled)?;\n        let descriptor = self.descriptor();\n"
END = b"        frame.extend(header);\n"
PRE_IO = b"        let mut position = 0;\n"
CAPTURE_READY = b"        let mut rows = Vec::new();\n"
CAPTURE_SITE = b"                rows.push(serde_json::json!({\n"
CAPTURE = b"""                captured_native.push((scope=="environment", file.role() as u8,
                    file.path().as_bytes().to_vec(),file.payload_bytes(),file.payload_sha256(),file.payload_sha512()));
"""
BODY_END = b"""
        let native_exec = serde_json::to_vec(&serde_json::to_value(execution)
            .map_err(|_| CellErrorV1::Invalid("host research header encoding"))?)
            .map_err(|_| CellErrorV1::Invalid("host research header encoding"))?;
        let descriptor_wire = descriptor.encode()?;
        let mut native = b"HOF1".to_vec();
        native.push(captured_native.len() as u8);
        native.push(worker.unwrap() as u8);
        native.extend_from_slice(&(descriptor_wire.len() as u16).to_le_bytes());
        native.extend_from_slice(&(native_exec.len() as u32).to_le_bytes());
        native.extend_from_slice(&monotonic_ns.to_le_bytes());
        native.extend_from_slice(&descriptor.commitment()?);
        native.extend_from_slice(&descriptor_wire);
        native.extend_from_slice(&native_exec);
        for (scope,role,path,len,sha256,sha512) in captured_native {
            native.push(u8::from(scope));
            native.push(role);
            native.push(path.len() as u8);
            native.extend_from_slice(&len.to_le_bytes());
            native.extend_from_slice(&sha256);
            native.extend_from_slice(&sha512);
            native.extend_from_slice(&path);
        }
        // The same original complete held file roster has stayed live.
        assert_eq!(files.len(),4);
        Ok((native,frame))
    }
}
"""
BODY_START = b"""
#[cfg(test)]
impl CellHostHandoffV1<'_, '_, '_> {
    pub(crate) fn hia_original_held_outgoing_frame_only(
        &self,
        execution: &CellHostResearchExecutionV1,
        deadline: Instant,
        cancelled: &AtomicBool,
    ) -> CellResultV1<(Vec<u8>, Vec<u8>)> {
"""


def instrument(root):
    original, tests = ((root/path).read_bytes() for path in (MODULE,TESTS))
    if tuple(hashlib.sha256(x).hexdigest() for x in (original,tests)) != PINS:
        raise ValueError("changed frozen actual original CHB1 outgoing sender or test")
    if any(original.count(part)!=1 for part in (BEGIN,END,CAPTURE_READY,CAPTURE_SITE)):
        raise ValueError("ambiguous exact original pre-I/O prefix")
    prefix = original[original.index(BEGIN):original.index(END)+len(END)]
    if not original[original.index(END)+len(END):].startswith(PRE_IO):
        raise ValueError("original frame no longer directly precedes stream I/O")
    before = CAPTURE_READY+b"        let mut captured_native = Vec::new();\n"
    collected = prefix.replace(CAPTURE_READY,before).replace(CAPTURE_SITE,CAPTURE+CAPTURE_SITE)
    if collected.replace(before,CAPTURE_READY).replace(CAPTURE+CAPTURE_SITE,CAPTURE_SITE)!=prefix:
        raise ValueError("original frame oracle capture is not mechanically reversible")
    return {root/MODULE:original+BODY_START+collected+BODY_END,
            root/TESTS:tests+b"\n"+RUST.read_bytes()}


def verify(test,root,binary):
    case = descriptor.CASE+"research_fds::hia_exact_original_outgoing_frame_on_held_research_bundle_without_socket"
    env={k:v for k,v in os.environ.items() if not k.startswith(("TRNM_TEST_CHB1_","TRNM_TEST_CSRL_"))}
    ran=run([binary,"--exact",case,"--nocapture","--test-threads=1"],cwd=root,env=env,timeout=45)
    test.assertIn(b"1 passed; 0 failed",ran.stdout)
    test.assertEqual(ran.stderr,b"")
    marker=b"HIA_CHB_OUTGOING_FRAME "
    cases=[tuple(bytes.fromhex(x.decode("ascii")) for x in line.split(marker,1)[1].split())
           for line in ran.stdout.splitlines() if marker in line]
    test.assertEqual(len(cases),2)
    test.assertNotEqual(cases[0][0],cases[1][0])
    for stock in ("direct","selfhost"):
        guard=b"q"*131076
        scratch=b"w"*131076
        with NativeModule(SOURCE,byte_exports=("f0",),backend=stock) as native:
            for raw,expected in cases:
                result=native.call("f0",(raw,guard,scratch)).require_returned()
                test.assertEqual((result.abi_status,result.value,result.arguments[:2]),
                    (0,len(expected),[raw,expected+guard[len(expected):]]))
                checks=((raw[:-1],guard,4294967294),(raw+b"x",guard,4294967294),
                        (raw,guard[:len(expected)-1],4294967293))
                for sent,canary,status in checks:
                    refused=native.call("f0",(sent,canary,scratch)).require_returned()
                    test.assertEqual((refused.value,refused.arguments[:2]),(status,[sent,canary]))
            test.assertEqual(hashlib.sha256(native.library.read_bytes()).hexdigest(),native.artifact_sha256)
    return {"original_held_chb_outgoing_pure_frames_per_stock":len(cases),
            "original_held_chb_outgoing_frame_controls_per_stock":len(cases)*3,
            "original_held_chb_outgoing_frame_bytes":[len(frame) for _,frame in cases]}
