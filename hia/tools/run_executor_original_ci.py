"""Prepare the exact retained Executor tree, then execute its original qualifier."""
from __future__ import annotations

import os
import subprocess

COMMIT = "1309b9fd38d95090447a0e9c5f0dd7b52b52ac87"
SPARSE_PATHS = (
    '/trillionnium/Cargo.toml',
    '/trillionnium/Cargo.lock',
    '/trillionnium/crates/*/Cargo.toml',
    '/trillionnium/crates/*/README.md',
    '/trillionnium/crates/*/build.rs',
    '/trillionnium/crates/*/src/lib.rs',
    '/trillionnium/crates/*/src/main.rs',
    '/trillionnium/crates/*/src/bin/*.rs',
    '/trillionnium/crates/*/src/bin/*/main.rs',
    '/trillionnium/crates/*/tests/*.rs',
    '/trillionnium/crates/*/tests/*/main.rs',
    '/trillionnium/crates/*/examples/*.rs',
    '/trillionnium/crates/*/examples/*/main.rs',
    '/trillionnium/crates/*/benches/*.rs',
    '/trillionnium/crates/*/benches/*/main.rs',
    '/trillionnium/crates/trnm-executor/',
    '/trillionnium/crates/trnm-types/',
)

def invocation(environment):
    temporary = environment["RUNNER_TEMP"]
    run = environment["GITHUB_RUN_ID"]
    attempt = environment["GITHUB_RUN_ATTEMPT"]
    repository = f"{temporary}/executor-original-source-{run}-{attempt}"
    checkout = (
        (["git", "worktree", "add", "--detach", "--no-checkout", repository, COMMIT], None),
        (["git", "-C", repository, "sparse-checkout", "set", "--no-cone", "--stdin"],
         ("\n".join(SPARSE_PATHS) + "\n").encode()),
        (["git", "-C", repository, "checkout", "--detach", "HEAD"], None),
    )
    qualifier = [
        "python3", "-B", "hia/tools/qualify_executor_original.py",
        "--repository", repository,
        "--output", f"{temporary}/hia-observations/executor-original.json",
        "--work-dir", f"{temporary}/executor-original-{run}-{attempt}",
    ]
    return checkout, qualifier


def main():
    checkout, qualifier = invocation(os.environ)
    for argv, content in checkout:
        result = subprocess.run(argv, input=content)
        if result.returncode:
            raise SystemExit(result.returncode if result.returncode > 0 else 128 - result.returncode)
    os.execvp(qualifier[0], qualifier)


if __name__ == "__main__":
    main()
