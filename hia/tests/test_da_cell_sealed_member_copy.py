"""Compare native member assembly to the original complete sealed memfd bytes."""
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import struct
import tarfile
import tempfile
import unittest
from unittest.mock import patch

from hia.tests.native_support import NativeModule
from hia.tests import sealed_member_cursor_probe as cursor
from hia.tests import sealed_member_metadata_probe as metadata
from hia.tests import sealed_member_pread_probe as pread
from hia.tests import sealed_parser_spout_probe as spout
from hia.tests import sealed_parser_on_demand_probe as demand
from hia.tests import sealed_reader_session_probe as reader_session
from hia.tests import sealed_bundle_native_flow_probe as bundle_flow
from hia.tests import sealed_member_creator_probe as creator
from hia.tests import sealed_member_digest_probe as dual_digest
from hia.tests import sealed_content_join_probe as sealed_join
from hia.tests import sealed_member_write_probe as sealed_write
from hia.tests import sealed_member_finalize_probe as sealed_finalize
from hia.tests import sealed_member_rewind_probe as sealed_rewind
from hia.tests import sealed_verifier_read_probe as verifier_read
from hia.tests import sealed_verifier_stream_probe as verifier_stream
from hia.tests import sealed_verifier_admission_probe as verifier_admission
from hia.tests import cell_host_handoff_descriptor_probe as host_descriptor
from hia.tests import cell_host_handoff_relation_probe as host_relation
from hia.tests import cell_host_research_frame_probe as host_frame
from hia.tests import cell_sealed_roster_lookup_probe as sealed_roster
from hia.tests.test_da_cell_adoption_transition import BUILD_INPUTS, ROOT, RUST_TREE, compile_original, run
from hia.tests.test_da_cell_resident_task_usage import REOPEN, COLD, SELECTED

SOURCE = ROOT / "hia/src/data_availability/cell_sealed_member_copy.hepta"
PROBE = Path(__file__).with_name("rust_da_cell_sealed_member_copy_probe.rs")
LOADER = SELECTED.with_name("sealed_loader.rs")
LOADER_PIN = "5aa3eb47e0f1e380a89e785b6e4f42745a4f3e55d0f7618c52735d47d410889d"
SELECTED_PIN = "c5a10da16623bd916356f6fcf1253c3052f932dbfc235cf104bc46ce95eed72c"
SEAL = b"            let payload_sha512 = verify_sealed_member(&file, declared, deadline, cancelled)?;\n"
OBSERVE = SEAL + b'''            #[cfg(test)]
            observe_hia_sealed_copy(&file, declared.payload_bytes, &source.chunks);
'''
CALLBACK = b"                    assert_eq!(view.commitment(), version.commitment());\n"
AFTER_CALLBACK = CALLBACK + b'''                    let model = pool.seal_declared_loader(current.model, crate::cell::CellSealedLoaderLimitsV1 {
                        max_snapshot_bytes: limits().max_resident_bytes, max_files: 16,
                    }, deadline(), &cancelled).unwrap();
                    let environment = pool.seal_declared_loader(current.environment, crate::cell::CellSealedLoaderLimitsV1 {
                        max_snapshot_bytes: limits().max_resident_bytes, max_files: 16,
                    }, deadline(), &cancelled).unwrap();
                    assert_eq!(model.closure_id(), version.model().closure().id());
                    assert_eq!(environment.closure_id(), version.environment().id());
                    assert_eq!(model.file_count(), view.model().files().len());
                    assert_eq!(environment.file_count(), view.environment().files().len());
'''


def digest(raw):
    return sha256(raw).hexdigest()


def prepare(root):
    git = ["git", "-C", ROOT]
    if run([*git, "rev-parse", "HEAD:trillionnium"]).stdout.decode().strip() != RUST_TREE:
        raise ValueError("retained Rust workspace differs")
    run([*git, "diff", "--quiet", "HEAD", "--", "trillionnium"])
    raw = run([*git, "archive", "--format=tar", RUST_TREE], timeout=45).stdout
    (root / "trillionnium").mkdir()
    with tarfile.open(fileobj=BytesIO(raw), mode="r:") as archive:
        archive.extractall(root / "trillionnium", filter="data")
    for name in BUILD_INPUTS:
        dst = root / name
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(run([*git, "show", "HEAD:" + name]).stdout)
    original = (root / LOADER).read_bytes()
    if digest(original) != LOADER_PIN or original != (ROOT / LOADER).read_bytes() or original.count(SEAL) != 1:
        raise ValueError("retained sealed memory owner differs")
    selected = (root / SELECTED).read_bytes()
    if digest(selected) != SELECTED_PIN or selected != (ROOT / SELECTED).read_bytes():
        raise ValueError("retained selected fixture differs")
    begin = selected.index(b"fn two_nodes_consume_different_actual_bytes_after_adopt_and_defer")
    end = selected.index(b"\n#[test]", begin)
    raw_test = selected[begin:end]
    if raw_test.count(COLD) != 1 or raw_test.count(CALLBACK) != 1:
        raise ValueError("unexpected selected callback hooks")
    cold = raw_test.replace(COLD, REOPEN + COLD).replace(CALLBACK, AFTER_CALLBACK)
    if cold.replace(REOPEN, b"").replace(AFTER_CALLBACK, CALLBACK) != raw_test:
        raise ValueError("unexpected test-only changes to existing selected fixture")
    observed = {
        root / LOADER: verifier_admission.instrument(verifier_read.instrument(sealed_rewind.instrument(sealed_finalize.instrument(sealed_write.instrument(dual_digest.instrument(metadata.instrument(cursor.instrument(original.replace(SEAL, OBSERVE) + b"\n" + PROBE.read_bytes())))))))),
        root / SELECTED: selected[:begin] + cold + selected[end:],
        root / pread.TESTS: bundle_flow.instrument(reader_session.instrument(creator.instrument(
            demand.instrument(spout.instrument(pread.instrument(root)))))),
        root / host_descriptor.TESTS: sealed_roster.original_fixture(
            (root / host_descriptor.TESTS).read_bytes(),
            host_relation.original_fixture(host_descriptor.instrument(root))),
        root / host_descriptor.MODULE: host_relation.instrument(root),
        root / sealed_join.VERSION: sealed_rewind.bind_join(sealed_join.instrument(root)),
    }
    observed[root / LOADER] = sealed_roster.instrument(original, observed[root / LOADER])
    observed[root / LOADER] = verifier_stream.instrument(observed[root / LOADER])
    observed[root / LOADER] = reader_session.instrument_loader(observed[root / LOADER])
    observed.update(host_frame.instrument(root))
    for path, blob in observed.items():
        path.write_bytes(blob)
    return observed


def run_original(root, binary, case, *, env=None):
    result = run([binary, "--exact", case, "--nocapture", "--test-threads=1"], cwd=root, env=env, timeout=50)
    if b"1 passed; 0 failed" not in result.stdout or result.stderr:
        raise ValueError(f"untested original actual sealed descriptor: {case}")
    records = []
    for line in result.stdout.splitlines():
        if b"HIA_CSC1 " in line:
            frame, payload = line.split(b"HIA_CSC1 ", 1)[1].split()
            records.append((bytes.fromhex(frame.decode("ascii")), bytes.fromhex(payload.decode("ascii"))))
    return records, result.stdout


class CellSealedMemberCopy(unittest.TestCase):
    def test_actual_cold_selected_and_ordered_original_sealed_members_both_stock(self):
        with tempfile.TemporaryDirectory(prefix="trnm-csc1-") as tmp:
            root = Path(tmp)
            overlay = prepare(root)
            demand_images = demand.build(self, root)
            _, readers = demand_images
            reader_bindings = {"TRNM_TEST_M09_CREATOR_READER_" + stock.upper(): str(path)
                               for stock, path in readers.items()}
            with patch.dict(os.environ, reader_bindings):
                binary = compile_original(root)
            original_binary = digest(binary.read_bytes())
            selected, _ = run_original(root, binary,
                "cell::residency::version::selected_tests::two_nodes_consume_different_actual_bytes_after_adopt_and_defer")
            owner_env, images = metadata.build(self, root)
            original, raw_metadata = run_original(root, binary,
                "cell::residency::sealed_loader::tests::complete_bundle_binds_declaration_and_real_kernel_seals",
                env=owner_env)
            metadata_evidence = metadata.verify(self, raw_metadata, images)
            positions = cursor.collect(self, root, binary)
            pread_evidence = pread.verify(self, root, binary)
            spout_evidence = spout.verify(self, root, binary)
            demand_evidence = demand.verify(self, root, binary, demand_images)
            session_evidence = reader_session.verify(self, root, binary)
            creator_evidence = creator.verify(self, root, binary)
            digest_evidence = dual_digest.verify(self, root, binary)
            stream_evidence = dual_digest.stream.verify(self, root, binary)
            join_evidence = sealed_join.verify(self, root, binary)
            write_evidence = sealed_write.verify(self, root, binary)
            finalize_evidence = sealed_finalize.verify(self, root, binary)
            verifier_read_evidence = verifier_read.verify(self, root, binary)
            verifier_stream_evidence = verifier_stream.verify(self, root, binary)
            verifier_admission_evidence = verifier_admission.verify(self, root, binary)
            rewind_evidence = sealed_rewind.verify(self, root, binary)
            flow_evidence = bundle_flow.verify(self, root, binary)
            host_descriptor_evidence = host_descriptor.verify(self, root, binary)
            host_relation_evidence = host_relation.verify(self, root, binary)
            host_frame_evidence = host_frame.verify(self, root, binary)
            roster_evidence = sealed_roster.verify(self, root, binary)
            self.assertTrue(all(digest(path.read_bytes()) == demand.IMAGE for path in readers.values()))
            self.assertEqual(digest(binary.read_bytes()), original_binary)
            self.assertTrue(all(p.read_bytes() == v for p, v in overlay.items()))
        self.assertGreaterEqual(len(selected), 4)
        self.assertEqual(len(original), 3)
        self.assertTrue(any(frame[8] > 1 for frame, _ in original))
        # The same subsequent task actually consumes candidate and predecessor
        # bytes after reopening the two owner databases independently.
        self.assertTrue({21, 81} <= {raw[0] for _, raw in selected})
        self.assertTrue(all(len(raw) == struct.unpack_from("<I", frame, 4)[0]
                            for frame, raw in selected + original))
        checks = [(f, b"\xa5"*(len(v)+7), 0, v+b"\xa5"*7) for f, v in selected+original]
        f, original_data = max(original, key=lambda row: len(row[1]))
        canary = b"\xa5"*(len(original_data)+7)
        for raw, status in ((f[:-1], 10), (f + b"x", 10), (b"BAD!" + f[4:], 256),
                            (f[:8] + b"\0" + f[9:], 256),
                            (f[:9] + b"\xff"*4 + f[13:], 10),
                            (f[:9] + b"\0"*4 + f[13:], 10)):
            checks.append((raw, canary, status, canary))
        checks.append((f, canary[:len(original_data)-1], 102, canary[:len(original_data)-1]))
        for backend in ("direct", "selfhost"):
            with NativeModule(SOURCE, byte_exports=("f0",), backend=backend) as native:
                self.assertEqual(native.exports, frozenset({"f0"}))
                for frame, out, status, expected in checks:
                    actual = native.call("f0", (frame,out,b"guard")).require_returned()
                    self.assertEqual(actual.value, status)
                    self.assertEqual(tuple(actual.arguments), (frame, expected, b"guard"))
        cursor_evidence = cursor.verify(self, positions)
        print(json.dumps({**cursor_evidence, **metadata_evidence, **pread_evidence, **spout_evidence, **demand_evidence, **session_evidence, **creator_evidence, **digest_evidence, **stream_evidence, **join_evidence, **write_evidence, **finalize_evidence, **rewind_evidence, **flow_evidence, **verifier_read_evidence, **verifier_stream_evidence, **verifier_admission_evidence, **host_descriptor_evidence, **host_relation_evidence, **host_frame_evidence, **roster_evidence, "original_cli_test_sha256":original_binary,
                          "cold_selected_memfd_members":len(selected), "ordered_original_memfd_members":len(original),
                          "native_cases_per_backend":len(checks),
                          "sealed_payload_bytes":sum(len(v) for _,v in selected+original),
                          "sealed_payload_roster_sha256":digest(b"".join(v for _, v in selected + original))},
                         sort_keys=True), flush=True)
