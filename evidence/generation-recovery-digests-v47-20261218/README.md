# Native recovery digests: actual consumer execution and repeat builds

The V47 implementation was published as
[`5b2685d4201a03ca605463d51d6b7f0e2a37f263`](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/5b2685d4201a03ca605463d51d6b7f0e2a37f263).
This record binds the complete original Rust test executions to the actual
HIA-linked images and documents the subsequent V37 Cargo output repair.

## Complete library execution

Both retained backends were transferred without stripping or changing their
Cargo profiles and executed on the configured desktop Linux host. Each test
binary ran without a name filter. All four executable hashes stayed identical
before and after execution.

| Backend | Complete library | Passed | Failed | Original ignored | Filtered |
| --- | --- | ---: | ---: | ---: | ---: |
| Direct | M12 | 225 | 0 | 1 | 0 |
| Direct | Boundary | 22 | 0 | 0 | 0 |
| Selfhost | M12 | 225 | 0 | 1 | 0 |
| Selfhost | Boundary | 22 | 0 | 0 | 0 |

The original ignored M12 entry is `store::snapshot_tests::process_death_child_fixture`.
Its parent test explicitly executes that child fixture. No new ignored entry
was introduced. All six V47 regressions execute in both backends.

The exact results, original commands and stream identities are in
[Direct execution](direct-execution.json),
[Selfhost execution](selfhost-execution.json) and
[the cross-checked desktop summary](desktop-summary.json).
Complete raw stdout and stderr for each library are retained beside this file.

Earlier cloud executions are preserved separately: each complete M12 image
reported 224 passed, one failed and the same original ignored entry. The failure
occurred while the original path-control fixture attempted `UnixListener::bind`,
before it exercised the opener, and returned `EPERM`. That exact original test
passes in both complete desktop executions. The separately preserved earlier
default M12 image also passed all 136 active tests on ai395; its older source
interval remains identified in [its own record](default-baseline-execution.json).

## Ordinary Cargo rebuild repair

An ordinary repeated Direct Cargo build had failed because the V37 producer
correctly requires an empty output directory, while its Rust wrapper left the
previous `v37-bulk-prepare` directory populated. The wrapper now removes and
recreates only that Cargo-owned child before invoking the unchanged producer.
The adjacent native outputs, source tree and retained evidence are untouched.
All original source, Core, archive and fresh-output checks still execute.

Both backend targets were explicitly observed to contain their previous V37
outputs. Without running `cargo clean`, the repaired source completed the
original all-features test build and strict all-targets Clippy on both targets.
Each command's 5,189 captured inputs stayed unchanged during its observation.

For each backend, all 35 raw objects, normalized objects and static archives
match the prior retained build byte for byte. The four resulting complete Rust
test executables are also byte-identical to the images that passed on desktop.
This is a new build observation and an explicit identity binding to the prior
execution, not an invented second execution. See
[the nonempty-output preconditions](repeat-preconditions.json),
[the actual repeated builds and comparisons](repeat-build.json), and
[the compact observation record](observation.json).

## Other completed checks and current scope

The native digest driver executed 1,961 calls per backend, covering all input
bits and sequence/overflow/buffer boundaries against an independent `hashlib`
oracle. Both actual M12 ELF readers verified complete G47 text and call targets
and passed 22 rejection controls each; both boundary images also passed the
pair readback and six ELF rejection controls. The final source controls passed
817 refused invocations and 114 current-route tests. Original Cargo profiles,
the lockfile and graph authorities are unchanged. Strict Clippy, workspace
formatting, the CI contract and the final local Markdown link checks pass.
Large original images, Cargo outputs and full build/readback/control receipts
are preserved separately from Git and bound by their recorded byte identities.

The [first publication record](publication-first.json) preserves successful
ProfHepta fast-forward publication and all preceding initialization/network
failures. The new
[V47 public workflow](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/50424550249)
was triggered on that exact commit; its five groups were queued when first
observed. The 31-context M12/Node/boundary join, other target architectures and
whole-chain acceptance remain separate gates. This increment retires no
original package and does not activate production consensus.
