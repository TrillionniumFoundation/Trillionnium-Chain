"""Run the unchanged original private page validator with a bounded typed adapter.

No Node or packet replay is involved. The original validator sees real Rust
String packet lengths, not a second implementation of its decisions.
"""
from hashlib import sha256
import os
from pathlib import Path
import re
import subprocess
import tomllib

ROOT = Path(__file__).resolve().parents[2]
PREFIX = "trillionnium/crates/trnm-pon-node/src/"
SOURCES = {
    "ingress/history_import.rs": "79c092cfd3cddec2c72553619669df5e13208e69f4e6bbead016f4d3571cf884",
    "ingress.rs": "e8a0c96ac18c53f04143559f8ce93a44e6a1b55b5642a76060b6788ff9e5b964",
    "lib.rs": "baafb16f125fda88b09d2342a0b6badb253497742c9a106921e8416e930f108d",
}
# The current ingress adds the optional native authentication route. Its
# MAX_FRAME and the original ensure/validate_page dependencies are byte-identical
# to the previously pinned source. Keep that extracted comparator independently
# fixed as well as the complete current files; a later full-file repin must not
# silently change the original validator being compared.
EXTRACTED_SHA256 = "e6d9164795436f424b37b4c093a8f049f8e70b977237d5d2cc2341027d91dc63"
REFERENCE = Path(__file__).with_name("rust_history_import_page_reference.rs")


def run(command, *, input=None, timeout=30, cwd=ROOT, env=None):
    return subprocess.run(command, cwd=cwd, env=env, check=True, capture_output=True,
                          input=input, timeout=timeout)


def exact_source():
    # The standalone comparator links no Cargo packages. Bind each exact
    # original source file rather than an unrelated mutable dependency graph.
    paths = [PREFIX + name for name in SOURCES]
    run(["git", "diff", "--quiet", "HEAD", "--", *paths])
    raw = {name: (ROOT / (PREFIX + name)).read_bytes() for name in SOURCES}
    if {name: sha256(data).hexdigest() for name, data in raw.items()} != SOURCES:
        raise ValueError("Frozen history validator source changed")

    def once(name, pattern):
        matches = re.findall(pattern, raw[name], re.MULTILINE | re.DOTALL)
        if len(matches) != 1:
            raise ValueError("Missing unique original validation dependency")
        return matches[0]

    extracted = (once("ingress.rs", rb"^const MAX_FRAME: usize = [^\n]+;\n")
                 + once("lib.rs", rb"^pub\(crate\) fn ensure\(.*?^}\n")
                 + once("ingress/history_import.rs", rb"^fn validate_page\(.*?^}\n"))
    if sha256(extracted).hexdigest() != EXTRACTED_SHA256:
        raise ValueError("Frozen history validator dependency bytes changed")
    return extracted


def original(directory, frames):
    """Compile the original body with pinned rustc and return one verdict per projection."""
    directory = Path(directory).resolve(strict=True)
    if any(directory.iterdir()):
        raise ValueError("Expected private empty build directory")
    rows = tuple(frames)
    if len(rows) > 256 or any(type(row) is not bytes or len(row) > 8192 for row in rows):
        raise ValueError("Original comparator fixture batch out of bounds")
    payload = b"".join(len(row).to_bytes(4, "little") + row for row in rows)
    frozen, driver = exact_source(), REFERENCE.read_bytes()
    extracted, adapter = directory / "frozen_validate_page.rs", directory / "main.rs"
    extracted.write_bytes(frozen)
    adapter.write_bytes(driver)
    tool = os.environ.get("TRNM_HIA_RUSTC", "rustc")
    pin = tomllib.loads((ROOT / "rust-toolchain.toml").read_text())["toolchain"]["channel"]
    version = run([tool, "--version"]).stdout
    sysroot = Path(run([tool, "--print", "sysroot"]).stdout.decode().strip()).resolve(strict=True)
    rustc = sysroot / "bin/rustc"
    if version.decode().split()[:2] != ["rustc", pin] or run([rustc, "--version"]).stdout != version:
        raise ValueError("Pinned original rustc required")
    binary = directory / "original-history-import-page"
    compiled = run([rustc, "--edition=2021", "-Dwarnings", adapter, "-o", binary])
    actual = run([binary], input=payload, cwd=directory, env={}, timeout=10)
    if (compiled.stderr or actual.stderr or len(actual.stdout) != len(rows)
            or any(status not in (0, 1, 2, 3, 4, 100) for status in actual.stdout)
            or exact_source() != frozen or REFERENCE.read_bytes() != driver
            or extracted.read_bytes() != frozen or adapter.read_bytes() != driver):
        raise ValueError("Invalid or changed exact original history comparator")
    return list(actual.stdout)
