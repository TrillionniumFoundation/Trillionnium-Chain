# Isolate the funded native compiler store

## Original failure

[PR 1058 job 143451453845](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/46878607429/job/143451453845)
checked source `98a5b3d09ce9c55619c05ae6e72670803c33e16e` on
Ubuntu 22.04 image `20261122.372.1`. Rustup reported a partially installed
1.95.0 toolchain, attempted recovery, and rolled back because installation of
`clippy-preview-x86_64-unknown-linux-gnu` conflicted with `bin/cargo-clippy`.
The install command exited 1. The native execution step was never reached.

The [original failure excerpt](original-rustup-failure.log) preserves source
log lines 773 through 803. [ORIGINAL_FAILURE.json](ORIGINAL_FAILURE.json)
records its hash, the hash of the complete decoded job-log capture, source
identity, and the qualification limits. This was an observed install failure;
it is not a native-test failure or evidence that the native test passed.

The workflow exported private `CARGO_HOME` and `CARGO_TARGET_DIR` paths but did
not override `RUSTUP_HOME`. Thus the compiler install still selected the
inherited Rustup store. The job log establishes the preexisting partial
installation and the exact file conflict; it does not establish what originally
damaged that installation. At remote source
`972c6e42f88bd978cbec5ac5714c3d3212b2053d`, the latest change to this workflow was
`ffc45b158ddca823c812ee214f751cdd09fecd0f`, which still lacked this isolation.

## Change

The [funded workflow](../../.github/workflows/chain-funded-namespace-observation.yml)
now exports `RUSTUP_HOME` inside the fresh per-run observation directory.
The existing `mkdir(exist_ok=False)` protects reuse of that directory. The
original native launcher copies `os.environ`, so its Cargo child inherits
the same Rustup store. No inherited toolchain directory is deleted or repaired.

Rust 1.95.0 remains pinned. The install explicitly requests the `clippy` and
`rustfmt` components already required by `rust-toolchain.toml`. The original
install log, compiler version, Cargo version, and installed component list are
retained under the existing uploaded `install/` directory. `set -euo pipefail`
keeps an install failure fatal even though its output passes through `tee`.
No required check, test command, timeout, runner, permission, or native
acceptance condition changes.

## Bounded validation

[CONTROLS.json](CONTROLS.json) binds the controls to the exact workflow SHA-256.
Both changed shell blocks pass `bash -n`; parsed YAML differs only in their
two `run` strings. The actual inline setup Python was executed against an
inherited-store fixture. Before the change it retained that inherited store;
after the change it exported the fresh private path and left the inherited
marker unchanged. Reusing the observation directory still raises
`FileExistsError`.

The actual install shell was executed with a Rustup fixture that recorded its
environment and arguments and exited 17. The shell also exited 17, retained
the failure log, and did not execute any following version/component probes.
The recorded invocation included Rust 1.95.0, Clippy, and Rustfmt. Namespace
and Git queries in the setup control were stubbed; all Rust command fixtures
were explicitly synthetic. The controls did not install Rust, execute a native
test, replay a paid transaction, or qualify the hosted CI gate. That gate
remains unqualified until the unchanged native checks run on the fixed source.
