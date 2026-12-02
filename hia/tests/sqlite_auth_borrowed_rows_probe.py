"""Held original Auth borrower with a single same-process bounded HIA entry."""
from hashlib import sha256
from pathlib import Path
import platform
import subprocess

from hia.tests.native_support import NativeModule
from hia.tests.sqlite_auth_borrowed_rows_structure_probe import SOURCE
from hia.tests.sqlite_delta_tuple_json_probe import SOURCE as TUPLE_SOURCE
from hia.tests.sqlite_auth_delta_root_probe import SOURCE as ADR_SOURCE
from hia.tests.sqlite_auth_delta_frontier_probe import SOURCE as FRONTIER_SOURCE
from hia.tests.sqlite_auth_delta_wide_probe import SOURCE as DTR2_SOURCE

TEST = Path(__file__).with_name("rust_sqlite_auth_borrowed_rows_test.rs")
ROOT = Path(__file__).resolve().parents[2]
BOUNDARY = Path("trillionnium/crates/trnm-sqlite-io-boundary")
NODE_STORE = Path("trillionnium/crates/trnm-pon-node/src/store")
BOUNDARY_LEAF = Path(__file__).with_name("rust_sqlite_auth_borrowed_rows_boundary.rs")
SOURCE_PIN = "a3fed2b83d684702c4a3a6478d4b2dde1870a0c181aa5ab15022001c5c296bef"
PINS = {
    "direct": "683f43d47faf397854ba47c5acc3d31304cc4412eba4ca9d1e4418bbbc56c659",
    "selfhost": "bb20ba45b7d83f76221352436cbfe0e73dfe39237326b7dbaa2db76b3d54a5ef",
}
OVERLAY = Path(__file__).with_name("rust_sqlite_auth_borrowed_rows_overlay.rs")
SELECT = "store::native_ancestry_tests::private_borrowed_auth_delta_scan_keeps_original_transaction"
ORIGINAL = b"    let rows = deltas_with_progress(db, block, progress)?;\n"
HELD = b"""    #[cfg(all(test, target_os = "linux", target_arch = "x86_64"))]
    let rows = borrowed_auth_rows::publish_scan(db, block, progress)?;
    #[cfg(not(all(test, target_os = "linux", target_arch = "x86_64")))]
    let rows = deltas_with_progress(db, block, progress)?;
"""


def instrument_auth(raw):
    if raw.count(ORIGINAL) != 1 or HELD in raw:
        raise ValueError("Original Auth fixed scan call-site differs")
    suffix = b"\n" + OVERLAY.read_bytes()
    changed = raw.replace(ORIGINAL, HELD) + suffix
    if changed.count(HELD) != 1 or changed.removesuffix(suffix).replace(HELD, ORIGINAL) != raw:
        raise ValueError("Original Auth borrowed scan overlay inverse differs")
    return changed


def instrument_boundary(workspace):
    """Install only the fixed qualification leaf in the exact disposable clone."""
    if workspace.resolve()==ROOT.resolve():
        raise ValueError("refusing any original checkout write")
    source=SOURCE.read_bytes()
    if sha256(source).hexdigest()!=SOURCE_PIN:
        raise ValueError("fixed ABR1 HIA source differs")
    lib_rel=BOUNDARY/"src/lib.rs"
    manifest_rel=BOUNDARY/"Cargo.toml"
    node_lib=Path("trillionnium/crates/trnm-pon-node/src/lib.rs")
    node_raw=(workspace/node_lib).read_bytes()
    if node_raw!=(ROOT/node_lib).read_bytes() or b"#![forbid(unsafe_code)]" not in node_raw:
        raise ValueError("original Node unsafe prohibition differs")
    path=workspace/lib_rel
    lib=path.read_bytes()
    manifest=(workspace/manifest_rel).read_bytes()
    old_lint=b"#![deny(unsafe_op_in_unsafe_fn)]"
    if (lib!=(ROOT/lib_rel).read_bytes() or manifest!=(ROOT/manifest_rel).read_bytes()
            or lib.count(old_lint)!=1 or b"#![forbid(unsafe_code)]" in lib):
        raise ValueError("original FFI boundary owner or lint differs")
    fixed=b"""
// Disposable frozen private ABR1 fixture; never in a tracked original crate.
#[cfg(all(target_os = "linux", target_arch = "x86_64"))]
mod private_auth_abr1_fixture;
#[cfg(all(target_os = "linux", target_arch = "x86_64"))]
pub use private_auth_abr1_fixture::{PrivateAuthAbr1Fixture,PrivateAuthDtrFixture,PrivateAuthAdrFixture,PrivateAuthDeltaFrontierFixture,PrivateAuthDtr2Fixture};
"""
    section=b'[dependencies]\n'
    pinned=section+b'sha2 = "=0.10.9"\n'
    if manifest.count(section)!=1 or pinned in manifest or fixed in lib:
        raise ValueError("fixed ABR1 compile binding collision")
    # The same sha2 version is already a locked boundary build dependency.
    changed=manifest.replace(section,pinned,1)
    if changed.replace(pinned,section,1)!=manifest or (lib+fixed).removesuffix(fixed)!=lib:
        raise ValueError("fixed ABR1 clone inverse differs")
    leaf=workspace/BOUNDARY/"src/private_auth_abr1_fixture.rs"
    source_leaf=workspace/NODE_STORE/"abr1_private_fixture_source.hepta"
    tuple_leaf=workspace/NODE_STORE/"dtr_private_fixture_source.hepta"
    tuple_source=TUPLE_SOURCE.read_bytes()
    if sha256(tuple_source).hexdigest()!="ebd0ca7d13f12919e71e83126beffa13b9ead20ecef0dde886080bce094cced4":
        raise ValueError("fixed DTR HIA source differs")
    adr_leaf=workspace/NODE_STORE/"adr1_private_fixture_source.hepta"
    adr_source=ADR_SOURCE.read_bytes()
    if sha256(adr_source).hexdigest()!="47cddd4414c7996bbcf95d99a09c568eba9c30150a177b946a6885181623e0d7":
        raise ValueError("fixed ADR source differs")
    frontier_leaf=workspace/NODE_STORE/"frontier_private_fixture_source.hepta"
    frontier_source=FRONTIER_SOURCE.read_bytes()
    if sha256(frontier_source).hexdigest()!="0c21dea76292677da20a1fac246a2dfaf7ae08e726d50e2827870e4778e501b4":
        raise ValueError("fixed ADF HIA source differs")
    wide_leaf=workspace/NODE_STORE/"dtr2_private_fixture_source.hepta"
    wide_source=DTR2_SOURCE.read_bytes()
    if sha256(wide_source).hexdigest()!="05e3ea3ca1f207e495e576b492960e6a955c2070ec99890504a10c36adc46222":
        raise ValueError("fixed DTR2 HIA source differs")
    for new in (leaf,source_leaf,tuple_leaf,adr_leaf,frontier_leaf,wide_leaf):
        if new.exists() or new.is_symlink():
            raise ValueError("fixed ABR1 clone leaf already exists")
    leaf.write_bytes(BOUNDARY_LEAF.read_bytes())
    source_leaf.write_bytes(source)
    tuple_leaf.write_bytes(tuple_source)
    adr_leaf.write_bytes(adr_source)
    frontier_leaf.write_bytes(frontier_source)
    wide_leaf.write_bytes(wide_source)
    path.write_bytes(lib+fixed)
    (workspace/manifest_rel).write_bytes(changed)


def verify(test, workspace, binary, env):
    if platform.system()!="Linux" or platform.machine()!="x86_64":
        raise ValueError("fixed in-process ABR1 Linux x64 qualification unavailable")
    prefix = "TRNM_TEST_ABR1_LINK_"
    clean = {k:v for k,v in env.items() if not k.startswith(prefix)
             and k not in {"LD_PRELOAD","LD_AUDIT","LD_LIBRARY_PATH"}}
    marker = b"HIA_AUTH_BORROWED_ROWS "

    def run(options):
        # No Python worker or Python traffic in the original Rust process.
        result = subprocess.run([binary, "--exact", SELECT, "--nocapture", "--test-threads=1"],
                                cwd=workspace, env=options, capture_output=True, timeout=70)
        test.assertEqual(result.returncode,0,(result.stdout+result.stderr).decode())
        test.assertEqual(result.stderr,b"")
        test.assertIn(b"1 passed; 0 failed",result.stdout)
        return [line.partition(marker)[2] for line in result.stdout.splitlines() if marker in line]

    expected = b"staged-visible-passive-hidden-cancel-cold "
    source_sha = SOURCE_PIN
    test.assertEqual(sha256(SOURCE.read_bytes()).hexdigest(), source_sha)
    test.assertEqual(run(clean),[expected+b"0"])
    for backend in ("direct","selfhost"):
        with NativeModule(SOURCE,backend=backend,byte_exports=("f0",)) as module:
            library = module.library
            test.assertTrue(library.is_absolute())
            test.assertEqual(library.resolve(strict=True),library)
            test.assertEqual(library.name,"module.so")
            test.assertTrue(library.parent.name.startswith("trnm-hia-native-"))
            test.assertEqual(module.source,SOURCE)
            test.assertEqual(module.exports,frozenset(("f0",)))
            test.assertEqual(module.receipt["chain_migration"]["backend"],backend)
            def identity():
                st = library.stat()
                return (st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,sha256(library.read_bytes()).hexdigest())
            pin = identity()
            test.assertEqual(pin[-1],module.artifact_sha256)
            test.assertEqual(pin[-1],PINS[backend])
            armed = {**clean,prefix+"IMAGE":str(library),prefix+"SHA":pin[-1]}
            test.assertEqual(run(armed),[expected+b"1"])
            wrong = {**armed,prefix+"SHA":"0"*64,prefix+"BAD":"1"}
            test.assertEqual(run(wrong),[b"pin-refused-before-node-open"])
            other = "selfhost" if backend=="direct" else "direct"
            wrong_stock = {**wrong,prefix+"SHA":PINS[other]}
            test.assertEqual(run(wrong_stock),[b"pin-refused-before-node-open"])
            test.assertEqual(identity(),pin)
            test.assertEqual(sha256(SOURCE.read_bytes()).hexdigest(),source_sha)
            print(f"Original Auth ABR1 same-process read-only bridge {backend}: held row "
                  f"continuation/cancellation and cold original parity; image={pin[-1]}",flush=True)
