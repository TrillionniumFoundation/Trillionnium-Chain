"""Test-only exact TCV2 join substitution, not a source of authorization."""
from hashlib import sha256
import os
from pathlib import Path
import sys

from hia.tests.native_support import NativeModule
from hia.tests.test_da_cell_adoption_transition import ROOT, run

SOURCE = ROOT / "hia/src/data_availability/cell_sealed_content_join.hepta"
VERSION = Path("trillionnium/crates/trnm-data-availability/src/cell/version_content.rs")
TESTS = VERSION.with_suffix("") / "tests.rs"
RUST = Path(__file__).with_name("rust_da_cell_sealed_content_join_probe.rs")
WORKER = Path(__file__).with_name("sealed_content_join_worker.py")
ORIGINAL = "cell::version_content::tests::actual_sealed_objects_must_match_the_strong_content_pin_before_loader_handoff"

MEMBER = b"""                sealed.manifest_id() == declared.manifest
                    && sealed.payload_bytes() == declared.payload_bytes
                    && sealed.payload_sha512() == content.payload_sha512,"""
PAIR = b"""            model.scope == CellSealedContentScopeV2::Model
                && environment.scope == CellSealedContentScopeV2::Environment,"""
CALL_MEMBER = b"""                hia_sealed_content_join_member(
                    (sealed.manifest_id(), sealed.payload_bytes(), sealed.payload_sha512()),
                    (declared.manifest, declared.payload_bytes, content.payload_sha512),
                )?,"""
CALL_PAIR = b"""            hia_sealed_content_join_pair(model.scope, environment.scope)?,"""


def instrument(root):
    raw = (root / VERSION).read_bytes()
    immutable_tests = (root / TESTS).read_bytes()
    if (sha256(raw).hexdigest(), sha256(immutable_tests).hexdigest()) != (
        "4b1df7fd0500303667873e560c66f90a86ed7cae0ae7784cc46bcc49e69ef57c",
        "c93a5c39302922a4e8778c3ec6aea171268fd7567da5db833bc6da2f63c757bd",
    ) or raw != (ROOT / VERSION).read_bytes() or immutable_tests != (ROOT / TESTS).read_bytes():
        raise ValueError("changed original TCV2 owner or physical test")
    output = raw
    edits = []
    for original, native in ((MEMBER, CALL_MEMBER), (PAIR, CALL_PAIR)):
        if raw.count(original) != 1:
            raise ValueError("wrong exact TCV2 join site")
        ref = original[:-1]
        indentation = original[:len(original)-len(original.lstrip())]
        dispatch = (indentation + b"{\n" + indentation +
                    b'    #[cfg(test)]\n' + indentation +
                    b'    let matched = if std::env::var_os("TRNM_TEST_SEALED_JOIN_IMAGE").is_some() {\n' +
                    native[:-1] + b"\n" + indentation + b"    } else {\n" +
                    ref + b"\n" + indentation + b"    };\n" + indentation +
                    b'    #[cfg(not(test))]\n' + indentation + b"    let matched = {\n" +
                    ref + b"\n" + indentation + b"    };\n" + indentation + b"    matched\n" + indentation + b"},")
        output = output.replace(original, dispatch)
        edits.append((dispatch, original))
    restored = output
    for dispatch, original in edits:
        restored = restored.replace(dispatch, original)
    if restored != raw:
        raise ValueError("unrelated TCV2 source changed")
    return output + b"\n" + RUST.read_bytes()


def verify(test, root, binary):
    env = {key: value for key, value in os.environ.items() if not key.startswith("TRNM_TEST_SEALED_JOIN_")}
    cmd = [binary, "--exact", ORIGINAL, "--nocapture", "--test-threads=1"]
    baseline = run(cmd, cwd=root, env=env, timeout=45)
    test.assertIn(b"1 passed; 0 failed", baseline.stdout)
    test.assertNotIn(b"HIA_SEALED_JOIN ", baseline.stdout)
    test.assertEqual(baseline.stderr, b"")
    row = bytes(range(104))
    cases = [(b"\x01"+row*2, 0)]
    for i in range(104):
        for offset in (1, 105):
            changed = bytearray(cases[0][0])
            changed[offset + i] ^= 0x80
            cases.append((bytes(changed), 1))
    cases += [(bytes([2,a,b]), int((a,b) != (1,2))) for a in range(4) for b in range(4)]
    cases += [(frame, 2) for frame in (b"", b"\x01\x01\x02", b"\x02"+row*2,
                                      cases[0][0][:-1], cases[0][0]+b"!", b"\x02\x01")]
    expected = ([(1,1)]*2 + [(1,0)])*2 + [(1,1)]*4 + [(2,1)] + [(1,1)]*4 + [(2,0)] + [(1,1)]*4 + [(2,0)]
    for stock in ("direct", "selfhost"):
        with NativeModule(SOURCE, byte_exports=("f0",), backend=stock) as native:
            test.assertEqual(native.exports, frozenset({"f0"}))
            direct_cases = [("f0", (frame, b"output guard", b"scratch guard")) for frame, _ in cases]
            for result, (_, args), (_, expected_status) in zip(
                native.call_many(direct_cases, timeout=20), direct_cases, cases, strict=True,
            ):
                result.require_returned()
                test.assertEqual((result.value, tuple(result.arguments)), (expected_status, args))
            data = run(cmd, cwd=root, env={**env, "TRNM_TEST_SEALED_JOIN_IMAGE": str(native.library),
                    "TRNM_TEST_SEALED_JOIN_SHA": native.artifact_sha256,
                    "TRNM_TEST_SEALED_JOIN_PYTHON": sys.executable,
                    "TRNM_TEST_SEALED_JOIN_WORKER": str(WORKER)}, timeout=45)
            test.assertIn(b"1 passed; 0 failed", data.stdout)
            test.assertEqual(data.stderr, b"")
            actual = [tuple(map(int, line.split(b"HIA_SEALED_JOIN ",1)[1].split()))
                      for line in data.stdout.splitlines() if b"HIA_SEALED_JOIN " in line]
            test.assertEqual(actual, expected)
            test.assertEqual(sha256(native.library.read_bytes()).hexdigest(), native.artifact_sha256)
    return {"actual_sealed_tcv2_member_receipts_per_stock":sum(tag == 1 for tag, _ in expected),
            "actual_sealed_tcv2_scope_receipts_per_stock":sum(tag == 2 for tag, _ in expected),
            "native_tcv2_join_cases_per_stock":len(cases)}
