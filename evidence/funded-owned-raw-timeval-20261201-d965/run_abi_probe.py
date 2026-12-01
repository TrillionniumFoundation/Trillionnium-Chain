#!/usr/bin/env python3
"""Compare the real C headers with the narrow raw wait4 binding before evaluation."""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[2]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(output):
    output = output.absolute()
    output.mkdir(mode=0o700, parents=False, exist_ok=False)
    source = Path(__file__).with_name("rusage_layout.c")
    helper = ROOT / "scripts/dev_owned_wait4_timeval.py"
    metadata = dict(schema="trnm-raw-wait4-c-header-abi-observation-v1",
        c_source_sha256=digest(source), python_helper_sha256=digest(helper),
        python=str(Path(sys.executable).resolve()), python_sha256=digest(Path(sys.executable).resolve()),
        actual_C_layout_matches=False, raw_cpu_provenance_authenticated=False,
        funded_execution_qualified=False, native_payment_qualified=False, production_activation=False)
    compiler = shutil.which("cc")
    if compiler is None:
        metadata["error"] = "original system C compiler unavailable"
    else:
        compiler = str(Path(compiler).resolve())
        metadata["compiler"] = compiler
        metadata["compiler_version"] = subprocess.run([compiler, "--version"],
            capture_output=True, text=True, timeout=20).stdout
        command = [compiler, "-std=c11", "-Wall", "-Wextra", "-Werror", str(source),
                   "-o", str(output / "rusage-layout")]
        started = time.monotonic_ns()
        compiled = subprocess.run(command, capture_output=True, timeout=30)
        metadata["compile"] = dict(command=command, returncode=compiled.returncode,
                                   wall_ns=time.monotonic_ns()-started)
        (output / "compile.stdout").write_bytes(compiled.stdout)
        (output / "compile.stderr").write_bytes(compiled.stderr)
        if compiled.returncode == 0:
            binary = output / "rusage-layout"
            metadata["probe_binary_sha256"] = digest(binary)
            observed = subprocess.run([str(binary)], capture_output=True, timeout=10)
            (output / "probe.stdout").write_bytes(observed.stdout)
            (output / "probe.stderr").write_bytes(observed.stderr)
            metadata["probe_returncode"] = observed.returncode
            if observed.returncode == 0:
                sys.path.insert(0, str(ROOT / "scripts"))
                import dev_owned_wait4_timeval as raw
                metadata["actual_c_layout"] = json.loads(observed.stdout)
                metadata["runtime_abi"] = raw.runtime_abi()
                metadata["actual_C_layout_matches"] = metadata["actual_c_layout"] == metadata["runtime_abi"]["layout"]
    (output / "RESULT.json").write_text(json.dumps(metadata,sort_keys=True,indent=2)+"\n")
    print(json.dumps(metadata,sort_keys=True),flush=True)
    return metadata["actual_C_layout_matches"]


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    arguments=parser.parse_args()
    raise SystemExit(0 if run(arguments.output) else 1)
