"""Bind the complete unchanged Rust reaper, never a rewritten reference oracle."""
from __future__ import annotations

import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tomllib

from hia.platform.worker_subreaper_install import original as dependencies
from hia.platform.worker_descendant_reap.contract import BORROWED_ENTRY, BORROWED_RELEASE, digest, validate_image
from hia.platform.worker_subreaper_install.libc_profile import current_profile, require_current

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
ORIGINAL = dependencies.ORIGINAL
ORIGINAL_SHA256 = dependencies.ORIGINAL_SHA256


def require(value, message):
    if not value:
        raise ValueError(message)


def fixture_source():
    raw = ORIGINAL.read_bytes()
    require(digest(raw) == ORIGINAL_SHA256, "Complete retained Worker reaper source changed")
    patterns = {
        "maximum": rb"(?m)^        const MAX_PROC_BYTES: u64 = [^\n]+;\n",
        "identity_type": rb"(?ms)^        #\[derive\([^\n]+\)\]\n        struct Identity \{\n.*?^        \}\n",
    }
    for name in ("read_bounded", "parse_identity", "identity", "vanished_after_pidfd_srch",
                 "child_ids", "retry_malformed_proc_numbers", "reap_one_complete_scan"):
        patterns[name] = rb"(?ms)^        fn " + name.encode() + rb"\(.*?^        \}\n"
    patterns["reap"] = rb"(?ms)^        pub\(super\) fn reap\(.*?^        \}\n"
    driver = (HERE / "rust_reference.rs").read_bytes()
    selected = {}
    for name, pattern in patterns.items():
        matches = re.findall(pattern, raw)
        marker = ("include_original_" + name + "!();").encode()
        require(len(matches) == 1 and driver.count(marker) == 1,
                "Ambiguous original reaper declaration: " + name)
        driver = driver.replace(marker, matches[0])
        selected[name] = digest(matches[0])
    for marker, value in ((b"NATIVE_ENTRY_OFFSET!()", BORROWED_ENTRY),
                          (b"NATIVE_RELEASE_OFFSET!()", BORROWED_RELEASE)):
        require(driver.count(marker) == 1, "Ambiguous native reaper call offset")
        driver = driver.replace(marker, str(value).encode())
    return driver, selected


def compile_original(directory, image):
    directory = Path(directory)
    selected_libc = current_profile()
    validate_image(image, profile=selected_libc["profile"])
    driver, selected = fixture_source()
    source, executable = directory / "descendant-reference.rs", directory / "descendant-reference"
    source.write_bytes(driver)
    embedded = directory / "native-reaper.elf"
    embedded.write_bytes(image)
    rustc_name = os.environ.get("RUSTC", "rustc")
    rustc = Path(shutil.which(rustc_name) or rustc_name).resolve(strict=True)
    pin = tomllib.loads((ROOT / "rust-toolchain.toml").read_text())["toolchain"]["channel"]
    version = subprocess.check_output([rustc, "--version"], timeout=10).decode().split()
    require(version[:2] == ["rustc", pin], "Exact retained Rust compiler required")
    full_lock, packages = dependencies.locked_packages()
    captured = os.environ.get("HIA_WORKER_INSTALL_DEPS")
    if captured:
        deps, closure, dependency_proof = dependencies.captured_dependencies(Path(captured), full_lock, packages)
    else:
        deps, closure, dependency_proof = dependencies.build_dependencies(directory, rustc, full_lock, packages)
    externs = []
    for name in ("anyhow", "rustix"):
        libraries = list(deps.glob("lib" + name + "-*.rlib"))
        require(len(libraries) == 1, "Ambiguous original reaper dependency: " + name)
        externs += ["--extern", name + "=" + str(libraries[0])]
    command = [str(rustc), "--edition=2021", "-Dwarnings", str(source),
               "-L", "dependency="+str(deps), *externs, "-o", str(executable)]
    result = subprocess.run(command, capture_output=True, timeout=30)
    (directory / "rustc.stdout").write_bytes(result.stdout)
    (directory / "rustc.stderr").write_bytes(result.stderr)
    require(result.returncode == 0 and not result.stdout and not result.stderr,
            "Complete original reaper/caller build failed; see rustc.stderr")
    require(digest(ORIGINAL.read_bytes()) == ORIGINAL_SHA256 and embedded.read_bytes() == image
            and all(not p.is_symlink() and digest(p.read_bytes()) == value for p, value in closure.items()),
            "Original reaper inputs changed during compilation")
    require_current(selected_libc)
    proof = {"original_source_sha256": ORIGINAL_SHA256, "declarations_sha256": selected,
             "libc_profile": selected_libc,
             "driver_sha256": digest(driver), "rustc_version": " ".join(version),
             "executable_sha256": digest(executable.read_bytes()),
             "embedded_native_sha256": digest(image), "dependency_construction": dependency_proof,
             "dependency_inputs": {str(p): value for p, value in closure.items()},
             "host_supplies_only_group_and_deadline": True, "original_operation_body_unchanged": True}
    (directory / "original-build.json").write_text(json.dumps(proof, indent=2, sort_keys=True)+"\n")
    return executable, proof
