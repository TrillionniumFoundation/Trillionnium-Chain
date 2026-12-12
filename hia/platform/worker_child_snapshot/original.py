"""Compile the complete original child_ids and its real native qualification caller."""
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

from hia.platform.worker_subreaper_install import original as dependencies
from hia.platform.worker_child_snapshot.contract import BORROWED_ENTRY, BORROWED_RELEASE, validate_image

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
ORIGINAL = dependencies.ORIGINAL
ORIGINAL_SHA256 = dependencies.ORIGINAL_SHA256


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def require(value, message):
    if not value:
        raise ValueError(message)


def fixture_source():
    raw = ORIGINAL.read_bytes()
    require(digest(raw) == ORIGINAL_SHA256, "Retained complete Worker child_ids source changed")
    patterns = {
        "maximum": rb"(?m)^        const MAX_PROC_BYTES: u64 = [^\n]+;\n",
        "read_bounded": rb"(?ms)^        fn read_bounded\(path: &Path\) -> Result<Vec<u8>> \{\n.*?^        \}\n",
        "child_ids": rb"(?ms)^        fn child_ids\(deadline: Instant\) -> Result<\(BTreeSet<u32>, bool\)> \{\n.*?^        \}\n",
    }
    driver = (HERE / "rust_reference.rs").read_bytes()
    selected = {}
    for name, pattern in patterns.items():
        rows = re.findall(pattern, raw)
        marker = ("include_original_" + name + "!();").encode()
        require(len(rows) == 1 and driver.count(marker) == 1,
                "Ambiguous complete snapshot original declaration: " + name)
        driver = driver.replace(marker, rows[0])
        selected[name] = digest(rows[0])
    for marker, value in ((b"NATIVE_ENTRY_OFFSET!()", BORROWED_ENTRY),
                          (b"NATIVE_RELEASE_OFFSET!()", BORROWED_RELEASE)):
        require(driver.count(marker) == 1, "Ambiguous native caller offset")
        driver = driver.replace(marker, str(value).encode())
    return driver, selected


def compile_original(directory, image):
    selected_libc = current_profile()
    validate_image(image)
    directory = Path(directory)
    driver, selected = fixture_source()
    source, executable = directory / "snapshot-reference.rs", directory / "snapshot-reference"
    source.write_bytes(driver)
    embedded = directory / "native-snapshot.elf"
    embedded.write_bytes(image)
    rustc_name = os.environ.get("RUSTC", "rustc")
    rustc = Path(shutil.which(rustc_name) or rustc_name).resolve(strict=True)
    pin = tomllib.loads((ROOT / "rust-toolchain.toml").read_text())["toolchain"]["channel"]
    version = subprocess.check_output([rustc, "--version"], timeout=10).decode().split()
    rustc_sha256 = digest(rustc.read_bytes())
    require(version[:2] == ["rustc", pin], "Exact retained Rust compiler required")
    full_lock, packages = dependencies.locked_packages()
    capture = os.environ.get("HIA_WORKER_INSTALL_DEPS")
    if capture:
        deps, closure, dependency_proof = dependencies.captured_dependencies(Path(capture), full_lock, packages)
    else:
        deps, closure, dependency_proof = dependencies.build_dependencies(directory, rustc, full_lock, packages)
    externs = []
    for name in ("anyhow", "rustix"):
        paths = list(deps.glob("lib" + name + "-*.rlib"))
        require(len(paths) == 1, "Ambiguous exact snapshot original dependency")
        externs += ["--extern", name + "=" + str(paths[0])]
    command = [str(rustc), "--edition=2021", "-Dwarnings", str(source), "-L", "dependency=" + str(deps),
               *externs, "-o", str(executable)]
    result = subprocess.run(command, capture_output=True, timeout=30)
    (directory / "rustc.stdout").write_bytes(result.stdout)
    (directory / "rustc.stderr").write_bytes(result.stderr)
    require(result.returncode == 0 and not result.stdout and not result.stderr,
            "Complete original snapshot/caller build failed; see rustc.stderr")
    require(digest(ORIGINAL.read_bytes()) == ORIGINAL_SHA256
            and all(not p.is_symlink() and digest(p.read_bytes()) == value for p, value in closure.items())
            and embedded.read_bytes() == image,
            "Original snapshot dependency or embedded native image changed during compilation")
    require_current(selected_libc)
    require(digest(rustc.read_bytes()) == rustc_sha256, "Exact Rust compiler changed during compilation")
    proof = {"libc_profile": selected_libc, "rustc_sha256": rustc_sha256,
             "rustc_path": str(rustc), "original_source_sha256": ORIGINAL_SHA256, "declarations_sha256": selected,
             "driver_sha256": digest(driver), "rustc_version": " ".join(version),
             "original_executable_sha256": digest(executable.read_bytes()),
             "embedded_actual_native_image_sha256": digest(image),
             "dependency_construction": dependency_proof,
             "dependency_inputs": {str(p): value for p, value in closure.items()},
             "qualification_host_passes_only_absolute_deadline_to_native": True,
             "qualification_host_supplies_no_proc_or_pid_list": True,
             "qualification_host_is_not_normal_native_runtime": True}
    (directory / "original-build.json").write_text(json.dumps(proof, indent=2, sort_keys=True) + "\n")
    return executable, proof
