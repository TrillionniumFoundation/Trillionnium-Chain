"""Compile the complete unchanged original install with exact locked libraries."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tomllib

from hia.platform.worker_subreaper_install.libc_profile import current_profile, require_current

from hia.tests.test_worker_proc_identity import ORIGINAL, ORIGINAL_SHA256

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
CAPTURED_MANIFEST = "cba674c8f3ad8bc7d9dabeed6036040be224dee09aa4d7b29fef28e0912d8f83"
MANIFEST = '''[package]
name = "trnm-worker-install-oracle-deps"
version = "0.0.0"
edition = "2021"
publish = false

[dependencies]
anyhow = "=1.0.103"
rustix = { version = "=1.1.6", features = ["fs", "process"] }
'''


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def fixture_source():
    raw = ORIGINAL.read_bytes()
    require(digest(raw) == ORIGINAL_SHA256, "Retained Worker install source changed")
    patterns = {
        "maximum": rb"(?m)^        const MAX_PROC_BYTES: u64 = [^\n]+;\n",
        "installed": rb"(?m)^        static INSTALLED: OnceLock<[^\n]+;\n",
        "identity_type": rb"(?ms)^        #\[derive\([^\n]+\)\]\n        struct Identity \{\n.*?^        \}\n",
        "read_bounded": rb"(?ms)^        fn read_bounded\(path: &Path\) -> Result<Vec<u8>> \{\n.*?^        \}\n",
        "parse_identity": rb"(?ms)^        fn parse_identity\(bytes: &\[u8\]\) -> Result<Identity> \{\n.*?^        \}\n",
        "identity": rb"(?ms)^        fn identity\(pid: u32\) -> Result<Option<Identity>> \{\n.*?^        \}\n",
        "install": rb"(?ms)^        pub\(super\) fn install\(\) -> Result<\(\)> \{\n.*?^        \}\n",
    }
    driver = (HERE / "rust_reference.rs").read_bytes()
    selected = {}
    for name, pattern in patterns.items():
        found = re.findall(pattern, raw)
        require(len(found) == 1, "Ambiguous original install declaration: " + name)
        marker = ("include_original_" + name + "!();").encode()
        require(driver.count(marker) == 1, "Ambiguous original fixture marker: " + name)
        driver = driver.replace(marker, found[0])
        selected[name] = digest(found[0])
    return driver, selected


def locked_packages():
    raw = (ROOT / "trillionnium/Cargo.lock").read_bytes()
    packages = tomllib.loads(raw.decode())["package"]

    def find(spec):
        fields = spec.split()
        found = [row for row in packages if row["name"] == fields[0]
                 and (len(fields) == 1 or row["version"] == fields[1])]
        require(len(found) == 1, "Ambiguous locked dependency: " + spec)
        return found[0]

    wanted = {}
    remaining = ["anyhow 1.0.103", "rustix 1.1.6"]
    while remaining:
        package = find(remaining.pop())
        key = package["name"], package["version"]
        if key not in wanted:
            wanted[key] = package
            remaining.extend(package.get("dependencies", []))
    return raw, wanted


def check_dependency_lock(raw, expected):
    lock = tomllib.loads(raw.decode())
    rows = {(row["name"], row["version"]): row for row in lock["package"]
            if row.get("source") is not None}
    require(rows == expected, "Original install dependency graph differs from exact retained lock")
    roots = [row for row in lock["package"] if row.get("source") is None]
    require(len(roots) == 1 and roots[0]["name"] == "trnm-worker-install-oracle-deps"
            and roots[0]["dependencies"] == ["anyhow", "rustix"], "Unexpected dependency-only root")


def check_features(raw):
    metadata = json.loads(raw)
    nodes = metadata["resolve"]["nodes"]
    for name, version, features in (("rustix", "1.1.6", {"alloc", "default", "fs", "process", "std"}),
                                    ("anyhow", "1.0.103", {"default", "std"})):
        found = [row for row in nodes if row["id"].endswith(f"#{name}@{version}")]
        require(len(found) == 1 and set(found[0]["features"]) == features,
                "Original install dependency features differ: " + name)


def captured_dependencies(path, full_lock, packages):
    path = path.absolute()
    require(not any(p.is_symlink() for p in (path, *path.parents)), "Linked captured dependencies")
    manifest_raw = (path / "MANIFEST.json").read_bytes()
    require(digest(manifest_raw) == CAPTURED_MANIFEST, "Unqualified captured dependency manifest")
    manifest = json.loads(manifest_raw)
    captures = {path / "MANIFEST.json": digest(manifest_raw)}
    for member in manifest["members"]:
        relative = Path(member["name"])
        require(not relative.is_absolute() and ".." not in relative.parts,
                "Noncanonical captured dependency member")
        leaf = path / relative
        require(leaf.is_file() and not leaf.is_symlink(), "Missing captured dependency member")
        raw = leaf.read_bytes()
        require(len(raw) == member["bytes"] and digest(raw) == member["sha256"],
                "Captured dependency member changed: " + str(relative))
        captures[leaf] = digest(raw)
    require((path / "deps-source/Cargo.toml").read_text() == MANIFEST,
            "Captured dependency request differs")
    require((path / "original-lock-sha256.txt").read_text().strip() == digest(full_lock),
            "Captured dependency source lock differs")
    check_dependency_lock((path / "deps-source/Cargo.lock").read_bytes(), packages)
    check_features((path / "command-0.stdout").read_bytes())
    receipt = json.loads((path / "receipt.json").read_bytes())
    require(receipt["status"] == "PASS" and all(row["exit_code"] == 0 for row in receipt["commands"]),
            "Captured dependency construction did not succeed")
    return path / "deps", captures, {"mode": "exact-captured-dependencies",
                                      "manifest_sha256": CAPTURED_MANIFEST,
                                      "original_lock_sha256": digest(full_lock)}


def build_dependencies(directory, rustc, full_lock, packages):
    """Build only the pinned libraries offline; no alternative oracle is allowed."""
    source = directory / "dependencies"
    source.mkdir()
    (source / "src").mkdir()
    (source / "Cargo.toml").write_text(MANIFEST)
    (source / "src/lib.rs").write_text("#![forbid(unsafe_code)]\n")
    sections = re.split(r"(?m)(?=^\[\[package\]\])", full_lock.decode())
    selected = []
    for section in sections[1:]:
        row = tomllib.loads(section)["package"][0]
        if (row["name"], row["version"]) in packages:
            selected.append(section.rstrip() + "\n")
    root = ('[[package]]\nname = "trnm-worker-install-oracle-deps"\nversion = "0.0.0"\n'
            'dependencies = [\n "anyhow",\n "rustix",\n]\n')
    lock = ("version = 4\n\n" + "\n".join([*selected, root])).encode()
    check_dependency_lock(lock, packages)
    (source / "Cargo.lock").write_bytes(lock)
    cargo = shutil.which(os.environ.get("CARGO", "cargo"))
    require(cargo is not None, "Pinned Cargo or HIA_WORKER_INSTALL_DEPS is required")
    env = dict(os.environ)
    env["RUSTC"] = str(rustc)
    env.pop("RUSTFLAGS", None)
    env.pop("CARGO_ENCODED_RUSTFLAGS", None)
    commands = ([cargo, "metadata", "--offline", "--locked", "--format-version=1",
                 "--filter-platform", "x86_64-unknown-linux-gnu", "--manifest-path", str(source / "Cargo.toml")],
                [cargo, "build", "--offline", "--locked", "--lib", "--manifest-path", str(source / "Cargo.toml"),
                 "--target-dir", str(directory / "dependency-target"), "--message-format=json"])
    for index, command in enumerate(commands):
        result = subprocess.run(command, capture_output=True, timeout=60, env=env)
        (directory / f"dependency-{index}.stdout").write_bytes(result.stdout)
        (directory / f"dependency-{index}.stderr").write_bytes(result.stderr)
        require(result.returncode == 0, "Exact offline dependency build failed; see dependency logs")
    check_features((directory / "dependency-0.stdout").read_bytes())
    require((source / "Cargo.lock").read_bytes() == lock, "Locked dependency build changed lockfile")
    target = directory / "dependency-target/debug/deps"
    captures = {p: digest(p.read_bytes()) for p in target.glob("*.rlib")}
    captures.update({source / "Cargo.toml": digest(MANIFEST.encode()), source / "Cargo.lock": digest(lock)})
    return target, captures, {"mode": "exact-offline-build", "original_lock_sha256": digest(full_lock),
                             "dependency_lock_sha256": digest(lock)}


def compile_original(directory):
    selected_libc = current_profile()
    driver, declarations = fixture_source()
    source, binary = directory / "original-install.rs", directory / "original-install"
    source.write_bytes(driver)
    rustc_name = os.environ.get("RUSTC", "rustc")
    rustc = Path(shutil.which(rustc_name) or rustc_name).resolve(strict=True)
    pin = tomllib.loads((ROOT / "rust-toolchain.toml").read_text())["toolchain"]["channel"]
    version = subprocess.check_output([rustc, "--version"], timeout=10).decode().split()
    rustc_sha256 = digest(rustc.read_bytes())
    require(version[:2] == ["rustc", pin], "The exact retained Rust compiler is required")
    full_lock, packages = locked_packages()
    captured = os.environ.get("HIA_WORKER_INSTALL_DEPS")
    if captured:
        deps, closure, dependency_proof = captured_dependencies(Path(captured), full_lock, packages)
    else:
        deps, closure, dependency_proof = build_dependencies(directory, rustc, full_lock, packages)
    externs = []
    for name in ("anyhow", "rustix"):
        paths = list(deps.glob("lib" + name + "-*.rlib"))
        require(len(paths) == 1, "Ambiguous locked original library: " + name)
        externs += ["--extern", name + "=" + str(paths[0])]
    command = [str(rustc), "--edition=2021", "-Dwarnings", str(source),
               "-L", "dependency=" + str(deps), *externs, "-o", str(binary)]
    result = subprocess.run(command, capture_output=True, timeout=30)
    (directory / "rustc.stdout").write_bytes(result.stdout)
    (directory / "rustc.stderr").write_bytes(result.stderr)
    require(result.returncode == 0 and not result.stdout and not result.stderr,
            "Complete original install compilation failed; see rustc.stderr")
    require(digest(ORIGINAL.read_bytes()) == ORIGINAL_SHA256
            and (ROOT / "trillionnium/Cargo.lock").read_bytes() == full_lock
            and all(not path.is_symlink() and digest(path.read_bytes()) == value
                    for path, value in closure.items()),
            "Original install source or dependency closure changed during compilation")
    require_current(selected_libc)
    require(digest(rustc.read_bytes()) == rustc_sha256, "Exact Rust compiler changed during compilation")
    proof = {"libc_profile": selected_libc, "rustc_sha256": rustc_sha256,
             "rustc_path": str(rustc), "original_source_sha256": ORIGINAL_SHA256,
             "declarations_sha256": declarations, "driver_sha256": digest(driver),
             "rustc_version": " ".join(version), "original_executable_sha256": digest(binary.read_bytes()),
             "dependency_construction": dependency_proof,
             "dependency_inputs": {str(path): value for path, value in closure.items()},
             "complete_original_install_executed": False}
    (directory / "original-build.json").write_text(json.dumps(proof, indent=2, sort_keys=True) + "\n")
    return binary, proof
