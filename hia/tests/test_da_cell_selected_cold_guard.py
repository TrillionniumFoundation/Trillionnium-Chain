"""Frozen Cell CLI selected cold readback with exact native guard comparisons."""
from collections import Counter
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import subprocess
import tarfile
import tempfile
import unittest

from hia.tests.native_support import NativeModule
from hia.tests.test_da_cell_adoption_transition import ROOT, RUST_TREE, run

SOURCE = ROOT / "hia/src/data_availability/cell_selected_cold_guard.hepta"
DA = Path("trillionnium/crates/trnm-data-availability")
BOUNDARY = DA / "src/cell/adoption_boundary.rs"
STORE = DA / "src/cell/adoption/store.rs"
CLI = DA / "src/bin/trnm-cell-adoption.rs"
TEST = DA / "tests/cell_adoption_cli.rs"
PINS = {
    BOUNDARY: "0d874b199487eccb71d6a5ed9504614410668c2d698c268da0881d744fb6e4e6",
    STORE: "dcd93774d9ec68b730fb1cd120d5cc39a0a5a39006e73eae9e844f779a79e39c",
    CLI: "dbec211f4153adbd644af37ed98815be7119b21c9cede8ab1f4b8b519f604b32",
    TEST: "8ae39e6849c16117d74bb26a8b981e0621c61b7168cb783a4e2ee810007c496f",
}
PIN_ORIGINAL = b'''        current.validate()?;
        require(
            current == &self.execution,
            "adoption execution boundary changed",
        )'''
PIN_OBSERVED = b'''        let original = (|| {
            current.validate()?;
            require(
                current == &self.execution,
                "adoption execution boundary changed",
            )
        })();
        let code = match &original {
            Ok(()) => 0,
            Err(CellErrorV1::Invalid("adoption nonzero execution boundary")) => 10,
            Err(CellErrorV1::Invalid("adoption execution boundary changed")) => 11,
            _ => panic!("unexpected execution pin result {original:?}"),
        };
        let mut scg = b"SCG1".to_vec();
        scg.push(1);
        scg.extend(current.pins().concat());
        scg.extend(self.execution.pins().concat());
        let encoded: String = scg.iter().map(|b| format!("{b:02x}")).collect();
        eprintln!("HIA_SCG {code} {encoded}");
        original'''
STORE_ORIGINAL = b'''        require(
            audit.snapshot == *expected && audit.snapshot.selected == Some(commitment),
            "adoption selected use snapshot",
        )?;'''
STORE_OBSERVED = b'''        let original = require(
            audit.snapshot == *expected && audit.snapshot.selected == Some(commitment),
            "adoption selected use snapshot",
        );
        let (live, floor) = (audit.snapshot.encode(), expected.encode());
        let mut scg = b"SCG1".to_vec();
        scg.extend([2, u8::try_from(live.len()).unwrap(), u8::try_from(floor.len()).unwrap()]);
        scg.extend(commitment);
        scg.extend(live);
        scg.extend(floor);
        let encoded: String = scg.iter().map(|b| format!("{b:02x}")).collect();
        eprintln!("HIA_SCG {} {encoded}", if original.is_ok() {0} else {20});
        original?;'''
CLI_ORIGINAL = b"                candidate.verify_cached(&cache, &expected_loader, limits)"
CLI_OBSERVED = b'''                let original = candidate.verify_cached(&cache, &expected_loader, limits);
                match &original {
                    Ok(readback) => eprintln!("HIA_SCG_CACHE {} {} {} {} {}",
                        hex(&candidate.commitment()), hex(&readback.commitment),
                        hex(&readback.model_root), hex(&readback.environment_closure), readback.payload_bytes),
                    Err(_) => eprintln!("HIA_SCG_CACHE_REFUSED"),
                }
                original'''
OUTPUT_ORIGINAL = b"    let output = command.output().unwrap();\n"
OUTPUT_OBSERVED = OUTPUT_ORIGINAL + b'''    for line in String::from_utf8_lossy(&output.stderr).lines().filter(|s| s.starts_with("HIA_SCG")) {
        println!("{line}");
    }
'''
ZERO_BEFORE = b"    let connection = rusqlite::Connection::open(&f.cache).unwrap();"
ZERO_INSERT = b'''    let mut zero = original.clone();
    zero["network"] = json!(hex(&[0; 32]));
    write_json(&f.execution, &zero);
    bad(&mut f.verification(&floor, &floor, &f.anchor_file), "nonzero execution boundary");
    write_json(&f.execution, &original);
'''


def digest(raw):
    return sha256(raw).hexdigest()


def overlay(root):
    git = ["git", "-C", ROOT]
    if run([*git, "rev-parse", "HEAD:trillionnium"]).stdout.decode().strip() != RUST_TREE:
        raise ValueError("frozen Rust workspace differs")
    run([*git, "diff", "--quiet", "HEAD", "--", "trillionnium"])
    (root / "trillionnium").mkdir()
    raw = run([*git, "archive", "--format=tar", RUST_TREE], timeout=45).stdout
    with tarfile.open(fileobj=BytesIO(raw), mode="r:") as archive:
        archive.extractall(root / "trillionnium", filter="data")
    external = "config/pon/work-profile-v1.json"
    dest = root / external
    dest.parent.mkdir(parents=True)
    dest.write_bytes(run([*git, "show", "HEAD:" + external]).stdout)
    observed = []
    for path, before, after in ((BOUNDARY, PIN_ORIGINAL, PIN_OBSERVED),
                                (STORE, STORE_ORIGINAL, STORE_OBSERVED),
                                (CLI, CLI_ORIGINAL, CLI_OBSERVED),
                                (TEST, OUTPUT_ORIGINAL, OUTPUT_OBSERVED)):
        leaf = root / path
        original = leaf.read_bytes()
        if original != (ROOT / path).read_bytes() or digest(original) != PINS[path]:
            raise ValueError(f"original selected cold source differs: {path}")
        wanted = 2 if path == TEST else 1
        if original.count(before) != wanted:
            raise ValueError(f"observation anchor differs: {path}")
        candidate = original.replace(before, after)
        if path == TEST:
            # Extend the exact existing pin case to exercise original
            # nonzero validation; preserve the original cache corruption check.
            section = candidate.index(b"fn cli_selected_readback_rejects_changed_execution_pins")
            cut = candidate.index(ZERO_BEFORE, section)
            candidate = candidate[:cut] + ZERO_INSERT + candidate[cut:]
        restored = candidate.replace(after, before).replace(ZERO_INSERT, b"")
        if restored != original:
            raise ValueError("test overlay modified original behavior")
        leaf.write_bytes(candidate)
        observed.append((leaf, candidate))
    return observed


def build(root):
    supplied = os.environ.get("TRNM_HIA_RUSTC", os.environ.get("RUSTC", "rustc"))
    pin = run([supplied, "--version"]).stdout
    sysroot = Path(run([supplied, "--print", "sysroot"]).stdout.decode().strip()).resolve()
    cargo, rustc = sysroot / "bin/cargo", sysroot / "bin/rustc"
    if (not pin.startswith(b"rustc 1.95.0 (59807616e ")
            or run([rustc, "--version"]).stdout != pin
            or run([cargo, "--version"]).stdout.split()[:2] != [b"cargo", b"1.95.0"]):
        raise ValueError("required original pinned Rust/Cargo")
    target = root / "target"
    answer = subprocess.run([cargo, "test", "--locked", "--offline", "--no-run",
                             "-p", "trnm-data-availability", "--test", "cell_adoption_cli",
                             "--manifest-path", root / "trillionnium/Cargo.toml", "--target-dir", target,
                             "--message-format=json"], cwd=root,
                            env={**os.environ, "RUSTC": str(rustc), "CARGO_BUILD_JOBS": "2",
                                 "CARGO_INCREMENTAL": "0", "CARGO_PROFILE_DEV_DEBUG": "0",
                                 "LD_LIBRARY_PATH": str(sysroot / "lib")},
                            timeout=300, capture_output=True)
    events = [json.loads(line) for line in answer.stdout.splitlines()]
    if answer.returncode:
        diagnostics = "\n".join(r["message"].get("rendered") or r["message"]["message"]
                                for r in events if r.get("reason") == "compiler-message")
        raise ValueError(answer.stderr.decode(errors="replace") + "\n" + diagnostics)
    out = []
    for name, path in (("trnm-cell-adoption", CLI), ("cell_adoption_cli", TEST)):
        [artifact] = [event for event in events if event.get("reason") == "compiler-artifact"
                      and event["target"]["name"] == name and event["executable"]]
        binary = Path(artifact["executable"])
        if (events[-1] != {"reason": "build-finished", "success": True} or artifact["fresh"]
                or artifact["features"] != ["default"] or Path(artifact["target"]["src_path"]) != root / path
                or not binary.resolve(strict=True).is_relative_to(target)):
            raise ValueError("not the original locked Cell CLI and test")
        out.append(binary)
    return out


class CellSelectedColdGuard(unittest.TestCase):
    def test_exact_original_cli_sqlite_and_cache_holds_same_native_guards(self):
        rows = []
        caches = []
        refused_cache = 0
        with tempfile.TemporaryDirectory(prefix="trnm-scg1-") as tmp:
            root = Path(tmp)
            overlay_rows = overlay(root)
            cli, test = build(root)
            bin_hash = digest(cli.read_bytes())
            for case in (
                "cli_nodes_can_adopt_or_defer_the_same_candidate_independently",
                "cli_same_proposal_allows_adopt_defer_and_parent_retention_without_relabelling",
                "cli_selected_readback_rejects_changed_execution_pins_and_corrupted_cache_bytes",
            ):
                result = run([test, "--exact", case, "--nocapture", "--test-threads=1"],
                             cwd=root, timeout=70)
                self.assertIn(b"1 passed; 0 failed", result.stdout)
                self.assertEqual(result.stderr, b"")
                lines = result.stdout.splitlines()
                accepted = []
                for line in lines:
                    if b"HIA_SCG " in line:
                        status, wire = line.split(b"HIA_SCG ", 1)[1].split()
                        raw = bytes.fromhex(wire.decode("ascii"))
                        code = int(status)
                        rows.append((raw, code))
                        if raw[4] == 2 and code == 0:
                            accepted.append(raw[7:71].hex().encode())
                    if line.startswith(b"HIA_SCG_CACHE "):
                        ask, observed, model, environment, total = line.split()[1:]
                        self.assertEqual(ask, observed)
                        self.assertTrue(accepted and accepted[-1] == ask)
                        self.assertGreater(int(total), 0)
                        self.assertTrue(all(len(bytes.fromhex(x.decode("ascii"))) in (32, 64)
                                            for x in (model, environment)))
                        caches.append((observed, model, environment))
                    refused_cache += line == b"HIA_SCG_CACHE_REFUSED"
            self.assertEqual(digest(cli.read_bytes()), bin_hash)
            self.assertTrue(all(p.read_bytes() == b for p, b in overlay_rows))
        self.assertEqual(set(status for _, status in rows), {0, 10, 11, 20})
        self.assertGreaterEqual(len({x[0] for x in caches}), 2)
        self.assertEqual(refused_cache, 1)
        # Cover malformed private frame extents without changing original policy.
        good = next(raw for raw, code in rows if raw[4] == 2 and code == 0)
        pin = next(raw for raw, code in rows if raw[4] == 1 and code == 0)
        checks = rows + [(raw, 256) for raw in (
            pin[:-1], pin + b"x", b"BAD!" + pin[4:], good[:-1], good + b"x",
            good[:5] + b"\0" + good[6:], good[:71] + b"BAD!" + good[75:],
        )]
        for backend in ("direct", "selfhost"):
            with NativeModule(SOURCE, byte_exports=("f0",), backend=backend) as native:
                self.assertEqual(native.exports, frozenset({"f0"}))
                results = native.call_many([("f0", (raw, b"sentinel", b"guard")) for raw, _ in checks])
                for actual, (raw, code) in zip(results, checks, strict=True):
                    self.assertEqual(actual.require_returned().value, code)
                    self.assertEqual(tuple(actual.arguments), (raw, b"sentinel", b"guard"))
        print(json.dumps({"source_bound_cli_sha256": bin_hash, "original_codes": Counter(c for _, c in rows),
                          "actual_original_cache_success": len(caches), "actual_original_cache_refusal": refused_cache,
                          "native_cases_per_backend": len(checks)}, sort_keys=True), flush=True)
