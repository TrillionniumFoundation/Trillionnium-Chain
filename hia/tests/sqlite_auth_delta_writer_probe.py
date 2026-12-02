"""Held test-only Record delta_root producer on original authenticated SQLite."""
from hashlib import sha256
from pathlib import Path
import subprocess
import sys

from hia.tests.native_support import NativeModule
from hia.tests.sqlite_auth_delta_root_probe import SOURCE
from hia.tests.sqlite_auth_borrowed_rows_probe import SOURCE as ABR_SOURCE, PINS as ABR_PINS
from hia.tests.sqlite_delta_tuple_json_probe import SOURCE as DTR_SOURCE
from hia.tests.sqlite_auth_delta_frontier_probe import SOURCE as FRONTIER_SOURCE
from hia.tests.sqlite_auth_delta_wide_probe import SOURCE as DTR2_SOURCE

DTR2_SHA="05e3ea3ca1f207e495e576b492960e6a955c2070ec99890504a10c36adc46222"
DTR2_PINS={"direct":"e929cdb7fbbdf7ed22ba1943fd12a5285fccf836e93f42eb461fb8883f43faaf","selfhost":"247d31bbea59abb41b53f13c50d386288a3583d30344aba4929390c825c45132"}
SIGNED_H1="store::native_ancestry_tests::private_native_auth_dtr2_signed_h1_streams_a_real_wide_row"

FRONTIER_SHA="0c21dea76292677da20a1fac246a2dfaf7ae08e726d50e2827870e4778e501b4"
FRONTIER_PINS={"direct":"ba3bc7cf86f0a92bd3f6fb27f71bea6b894822eb9f9011d2e5b4462a6231277e","selfhost":"15c5e4c92ec20f2054993911ddc036bc8a366a750f587681f9d164b3c2fc8075"}
FRONTIER_TEST="store::native_ancestry_tests::private_native_auth_frontier_writes_more_than_eight_original_deltas"

ADR_SHA="47cddd4414c7996bbcf95d99a09c568eba9c30150a177b946a6885181623e0d7"
ADR_PINS={
    "direct":"3dd6fee7f0ed19ce8720f6cc546823821dd3bf9ee84a78dc10117501722bd79e",
    "selfhost":"1ab8b5badb969e94ab4fc3f5117aadd5a9f1e55efa3b837a3777673deafe4f76",
}
DTR_SHA="ebd0ca7d13f12919e71e83126beffa13b9ead20ecef0dde886080bce094cced4"
DTR_PINS={
    "direct":"5ca38c82c2c987778ce05a49765d1fc3839111dfbf94ea05a36720b5a437b66b",
    "selfhost":"934cb0165a1bc55837eaa36bda2efa69bc3d18224d3275d3656d0c7f07a37ce3",
}

TEST = Path(__file__).with_name("rust_sqlite_auth_delta_writer_test.rs")
OVERLAY = Path(__file__).with_name("rust_sqlite_auth_delta_writer_overlay.rs")
WORKER = Path(__file__).with_name("sqlite_auth_delta_writer_worker.py")
PREFIX = "TRNM_TEST_NODE_ADR_WRITER_"
SELECT = "store::native_ancestry_tests::private_native_auth_record_delta_root_drives_original_writer"
FALLBACK = "store::native_authenticated::private_auth_writer_root_whole_original_fallback"
FIELD = b"        delta_root: delta_root_with_progress(&rows, progress)?,\n"
HELD_FIELD = b"""        #[cfg(test)]
        delta_root: adra_writer::root(&rows, progress)?,
        #[cfg(not(test))]
        delta_root: delta_root_with_progress(&rows, progress)?,
"""
LEAF = b"""    fn leaf(&self, row: &Delta) -> Result<Hash> {
        let encoded = canonical(row)?;
        Ok(hash(
            b"native-authenticated-deltas-v1-leaf",
            &[&(self.count as u64).to_le_bytes(), &encoded],
        ))
    }
"""
HELD_LEAF = b"""    fn leaf(&self, row: &Delta) -> Result<Hash> {
        let encoded = canonical(row)?;
        Ok(self.leaf_encoded(&encoded))
    }
    fn leaf_encoded(&self, encoded: &[u8]) -> Hash {
        hash(
            b"native-authenticated-deltas-v1-leaf",
            &[&(self.count as u64).to_le_bytes(), encoded],
        )
    }
"""


def instrument_auth(raw):
    swaps = [(FIELD, HELD_FIELD), (LEAF, HELD_LEAF)]
    changed = raw
    for before, after in swaps:
        if changed.count(before) != 1 or after in changed:
            raise ValueError("Original Auth write-only delta root overlay anchor differs")
        changed = changed.replace(before, after)
    suffix = b"\n" + OVERLAY.read_bytes()
    changed += suffix
    check = changed.removesuffix(suffix)
    for before,after in reversed(swaps):
        if check.count(after) != 1:
            raise ValueError("Auth write-only delta root overlay not unique")
        check = check.replace(after, before)
    if check != raw:
        raise ValueError("Original Auth delta root overlay inverse differs")
    return changed


def verify(test, workspace, binary, env):
    def run(name, options):
        p = subprocess.run([binary, "--exact", name, "--nocapture", "--test-threads=1"],
                           cwd=workspace, env=options, capture_output=True, timeout=70)
        test.assertEqual(p.returncode, 0, (p.stdout + p.stderr).decode())
        test.assertIn(b"1 passed; 0 failed", p.stdout)
        test.assertEqual(p.stderr, b"")
        marker = b"HIA_AUTH_ADR_WRITER "
        return [line.partition(marker)[2] for line in p.stdout.splitlines() if marker in line]

    clean = {k:v for k,v in env.items() if not k.startswith((PREFIX,'TRNM_TEST_DTR_WRITER_','TRNM_TEST_LINKED_ADR1_','TRNM_TEST_AUTH_FRONTIER_','TRNM_TEST_WIDE_DTR2_'))
             and k not in {'LD_PRELOAD','LD_AUDIT','LD_LIBRARY_PATH'}}
    expected = [b"exact-durable-record-early-late-cancel-cold"]
    test.assertEqual(run(FALLBACK,clean), [])
    test.assertEqual(run('store::native_authenticated::private_auth_composition_keeps_whole_original_fallback',clean),[])
    test.assertEqual(run(SELECT,clean),expected)
    for backend in ("direct","selfhost"):
        with NativeModule(SOURCE, backend=backend, byte_exports=("f0",)) as native:
            expected_exports = {"f0", "tr_sha_rotr"} if backend == "direct" else {"f0"}
            test.assertEqual(native.exports, frozenset(expected_exports))
            armed = {**clean, PREFIX+"PYTHON":sys.executable, PREFIX+"WORKER":str(WORKER),
                     PREFIX+"IMAGE":str(native.library), PREFIX+"SHA":native.artifact_sha256}
            test.assertEqual(run(SELECT,armed),expected)
            wrong = {**armed, PREFIX+"SHA":"0"*64, PREFIX+"BAD_PIN":"1"}
            test.assertEqual(run(SELECT,wrong),[b"bad-pin-rollback-cold-original-retry"])
            with (NativeModule(ABR_SOURCE,backend=backend,byte_exports=("f0",)) as abr,
                  NativeModule(DTR_SOURCE,backend=backend,byte_exports=("f0",)) as dtr):
                modules = (abr,dtr,native)
                test.assertEqual(native.artifact_sha256,ADR_PINS[backend])
                test.assertEqual(sha256(SOURCE.read_bytes()).hexdigest(),ADR_SHA)
                test.assertEqual(sha256(DTR_SOURCE.read_bytes()).hexdigest(),DTR_SHA)
                test.assertEqual(abr.artifact_sha256,ABR_PINS[backend])
                test.assertEqual(dtr.artifact_sha256,DTR_PINS[backend])
                test.assertEqual(abr.exports,frozenset(("f0",)))
                expected_tuple = {"f0","json_short_escape","value_integer_size"} if backend == "direct" else {"f0"}
                test.assertEqual(dtr.exports,frozenset(expected_tuple))
                def verify_pins():
                    for native_module in modules:
                        library=native_module.library
                        test.assertEqual(library.resolve(strict=True),library)
                        test.assertEqual(library.name,"module.so")
                        test.assertTrue(library.parent.name.startswith("trnm-hia-native-"))
                        test.assertEqual(native_module.receipt["chain_migration"]["backend"],backend)
                        test.assertEqual(sha256(library.read_bytes()).hexdigest(),native_module.artifact_sha256)
                verify_pins()
                composed={**clean,"TRNM_TEST_LINKED_ADR1_IMAGE":str(native.library),
                          "TRNM_TEST_LINKED_ADR1_SHA":native.artifact_sha256,"TRNM_TEST_DTR_WRITER_IMAGE":str(dtr.library),
                          "TRNM_TEST_DTR_WRITER_SHA":dtr.artifact_sha256,
                          "TRNM_TEST_DTR_WRITER_ABR_IMAGE":str(abr.library),
                          "TRNM_TEST_DTR_WRITER_ABR_SHA":abr.artifact_sha256}
                test.assertEqual(run(SELECT,composed),[b"exact-abr-dtr-adr-linked-record-cold"])
                test.assertEqual(run(SELECT,{**composed,"TRNM_TEST_DTR_WRITER_SHA":"0"*64,
                                            "TRNM_TEST_DTR_WRITER_BAD":"1"}),
                                 [b"dtr-bad-pin-rollback-cold-original-retry"])
                test.assertEqual(run(SELECT,{**composed,"TRNM_TEST_LINKED_ADR1_SHA":"0"*64,
                                            "TRNM_TEST_LINKED_ADR1_BAD":"1"}),
                                 [b"adr1-linked-bad-pin-rollback-cold-original-retry"])
                verify_pins()
                test.assertEqual(sha256(SOURCE.read_bytes()).hexdigest(),ADR_SHA)
                test.assertEqual(sha256(DTR_SOURCE.read_bytes()).hexdigest(),DTR_SHA)
                print(f"Original Auth ABR/DTR/ADR Record {backend}: native tuple bytes consumed by "
                      f"same-process linked fold; same original transaction and cold readback",flush=True)
            print(f"Original Auth Record root writer {backend}: actual admission, first/final original "
                  f"cancellation, cold independent verification and pin rollback; image={native.artifact_sha256}",
                  flush=True)
        with NativeModule(FRONTIER_SOURCE,backend=backend,byte_exports=("f0",)) as frontier:
            test.assertEqual(sha256(FRONTIER_SOURCE.read_bytes()).hexdigest(),FRONTIER_SHA)
            test.assertEqual(frontier.receipt["chain_migration"]["backend"],backend)
            wanted={"adf_append_level","adf_finish_next","adf_offset","f0","tr_sha_rotr"} if backend=="direct" else {"f0"}
            test.assertEqual(frontier.exports,frozenset(wanted))
            lib=frontier.library
            test.assertEqual(lib.resolve(strict=True),lib)
            test.assertEqual(lib.name,"module.so")
            test.assertTrue(lib.parent.name.startswith("trnm-hia-native-"))
            digest=sha256(lib.read_bytes()).hexdigest()
            test.assertEqual(digest,frontier.artifact_sha256)
            test.assertEqual(digest,FRONTIER_PINS[backend])
            opts={**clean,"TRNM_TEST_AUTH_FRONTIER_IMAGE":str(lib),"TRNM_TEST_AUTH_FRONTIER_SHA":digest}
            test.assertEqual(run(FRONTIER_TEST,opts),[b"frontier-original-nine-transfer-cold"])
            maximal={**opts,"TRNM_TEST_AUTH_FRONTIER_TRANSFERS":"256"}
            test.assertEqual(run(FRONTIER_TEST,maximal),[b"frontier-original-256-transfer-cold-after-256"])
            with NativeModule(DTR2_SOURCE,backend=backend,byte_exports=("f0",)) as dtr2:
                test.assertEqual(sha256(DTR2_SOURCE.read_bytes()).hexdigest(),DTR2_SHA)
                library=dtr2.library
                test.assertEqual(library.resolve(strict=True),library)
                test.assertEqual(library.name,"module.so")
                test.assertTrue(library.parent.name.startswith("trnm-hia-native-"))
                test.assertEqual(dtr2.receipt["chain_migration"]["backend"],backend)
                exports={"f0","json_short_escape","value_integer_size"} if backend=="direct" else {"f0"}
                test.assertEqual(dtr2.exports,frozenset(exports))
                sha=sha256(library.read_bytes()).hexdigest()
                test.assertEqual(sha,dtr2.artifact_sha256)
                test.assertEqual(sha,DTR2_PINS[backend])
                wide={**opts,"TRNM_TEST_WIDE_DTR2_IMAGE":str(library),"TRNM_TEST_WIDE_DTR2_SHA":sha}
                [line]=run(SIGNED_H1,wide)
                head,extent=line.rsplit(b" ",1)
                test.assertEqual(head,b"dtr2-signed-h1-wide-cold")
                test.assertTrue(4096<int(extent)<=33736)
                test.assertEqual(run(SIGNED_H1,{**wide,"TRNM_TEST_WIDE_DTR2_SHA":"0"*64,
                                                "TRNM_TEST_WIDE_DTR2_BAD":"1"}),
                                 [b"dtr2-signed-h1-bad-pin-cold"])
                test.assertEqual(sha256(library.read_bytes()).hexdigest(),sha)
                test.assertEqual(sha256(DTR2_SOURCE.read_bytes()).hexdigest(),DTR2_SHA)
                print(f"Original Auth real signed h1 wide Delta {backend}: {int(extent)} bytes "
                      f"consumed by streaming HIA in original Record transaction",flush=True)

            print(f"Original Auth streaming pulse {backend}: actual 256-transfer packet, cancels exactly "
                  "after 256 appends before fold, original rollback and cold parity",flush=True)
            test.assertEqual(sha256(lib.read_bytes()).hexdigest(),digest)
            test.assertEqual(sha256(FRONTIER_SOURCE.read_bytes()).hexdigest(),FRONTIER_SHA)
            print(f"Original Auth streaming Record {backend}: real >8 Delta rows, original warm/cold and both cancels",flush=True)
