# Ordinary Worker proc children consumer

This explicit candidate selects the retained HIA child-list parser inside the
ordinary Worker's `descendant_owner::child_ids` scan. Every existing bounded
`/proc/self/task/<tid>/children` read is passed to HIA once. The caller unions
the returned ascending, unique `u32` IDs into the original scan's `BTreeSet`.

## Selection and retained ownership

Both `worker-proc-children-candidate` and
`TRNM_WORKER_PROC_CHILDREN_PROFILE=selfhost` are required. Missing, unsupported,
or noncanonical profiles refuse the build. Host and target must both be
`x86_64-unknown-linux-gnu`. The default cfg retains the exact original Rust
token loop; the selected cfg does not call that loop on success or refusal.

The original one-MiB reader runs before parser admission. Task enumeration,
task-ID validation, `NotFound` handling, partial-task detection, set union,
numeric whole-scan retry, original cleanup deadline, process identity checks,
pidfd acquisition and wait/reap ownership remain at their original call sites.
An error still returns from the complete scan before any partial child set can
be used as an ownership snapshot.

[publish.py](publish.py) verifies the preserved child scan after removing only
the two cfg branches. The restored function SHA-256 is
`0d5cb1268dbd2f82bb2f970f78a244b0734cac9ef40133d72c4119f38201b6a1`.
The retained vanished-pidfd check, whole-scan retry and two reap functions have
combined SHA-256
`19e624a2ea720fab35ff56942cd9e8202f5dbc82c99474ddc112eb0245a448d3`.
The original child declaration and token loop retain the callable's binding
`eb521d4b7660a52c3b9fb7c7476780f0b620e6e0bb92b437c151d7d2af946297`.

## Native transport and concrete errors

The adapter reuses the [callable binding](../worker_proc_children_callable_v1/binding.rs).
`trnm_worker_proc_children_hia_v1` receives three borrowed pointer/length pairs
and returns an exact `u32` status. The native parser validates the entire UTF-8
input, parses every token with the retained integer-error precedence, sorts
and deduplicates IDs, and returns a `u64` count plus little-endian `u32` values.
The complete one-MiB input domain and existing output/scratch guards remain in
force. No external provider, Rust parser or guessed empty list substitutes for
a native error.

The adapter recovers concrete `Utf8Error`, `ParseIntError` and native-integrity
errors before constructing `anyhow::Error`. Typed downcasts remain visible
through the ordinary scan's added context. Numeric errors therefore reach the
existing whole-scan retry classifier; UTF-8 errors remain nonretryable. Standard
error details are reconstructed only after the corresponding native refusal.

## Source-bound native publication

The [publisher](publish.py) invokes the existing
[callable producer](../worker_proc_children_callable_v1/static_build.py) for a
new selfhost emission from clean toolchain commit
`f33d8da316de8fdf27b504371f1a5310997ff548` and compiler SHA-256
`87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54`.
It independently inspects the deterministic GNU archive, its one object and
symbol, and the import-free, relocation-free ELF instruction bytes.

| Worker `native/` file | Encoding |
| --- | --- |
| `worker_proc_children_selfhost.manifest` | UTF-8, LF only, one final LF |
| `worker_proc_children_selfhost.hex` | Lowercase hex, no whitespace or newline |

The manifest has header `trnm-worker-proc-children-selfhost-v1`, a compiler row,
an archive row and exactly 32 sorted `source <bytes> <sha256> <path>` rows. The
roster includes the original HIA source/dependencies, callable producer and
fixtures, ordinary adapter/caller/tests, consumer producer/qualifier, exact
Cargo documents and CI workflow. Publication outputs never bind themselves.

The fixed archive is 55,030 bytes with SHA-256
`6ac2935e5cd07495d191b5299415db355dc1ca2c754c15a731da3ec067be04a5`.
Its complete native text is 54,168 bytes with SHA-256
`5c518828ddb7bc0a7d257e22ab84f2082795899868242980c6b3ce4c6c050f6a`.
The Rust loader verifies every input and the fixed artifact independently of
manifest claims before staging its archive or enabling the selected cfg.

Source and tool identities are checked across emission and readback. Only the
two named outputs are staged; concurrent destination changes are refused.
Failed installation restores its own prior replacement and preserves evidence.

```bash
bash scripts/project-preflight.sh
python3 -B -m hia.platform.worker_proc_children_consumer_v1.publish \
  --output "$CHILDREN_PUBLICATION_OUTPUT" --install
python3 -B -m unittest -v hia.tests.test_worker_proc_children_consumer
```

The compiler is selected by `HIA_NATIVE_COMPILER`, with its clean source at
`HIA_TOOLCHAIN_ROOT`. Output directories must be fresh, canonical and outside
the checkout. Publication alone does not qualify the ordinary Worker.

## Actual ordinary qualification

[qualify.py](qualify.py) uses actual Rust/Cargo 1.95.0 and the locked, verified
`anyhow` 1.0.103 source. It runs default and selected all-target tests and strict
Clippy. Both profiles execute the nine child-list adapter/scan tests; selection
also executes the concrete-error conversion test. Controls cover Unicode
whitespace, number/error precedence, the full one-MiB input, complete-union
retry, expired deadline, nonretryable UTF-8, bounded-reader and `NotFound`
precedence, actual live/unreaped/reaped children, and child lists from distinct
live tasks. Selected physical scans must increment the actual adapter's
per-thread test-only call counter. The original ordinary ownership tests remain
part of each all-target run.

Actual CLI ELF checks require the complete 54,168-byte native text at the exact
exported symbol only in selection. The original Cargo loader executable is run
against an accepted input and 13 refusals, each requiring an empty output
directory. Four further Cargo calls reject invalid feature/profile pairs.
Canonical source admission, precise Cargo artifact aliases, source and tool
interval checks, actual command streams and exit codes are retained.

```bash
python3 -B -m hia.platform.worker_proc_children_consumer_v1.qualify \
  --output "$CHILDREN_QUALIFICATION_OUTPUT" \
  --target-dir "$CHILDREN_CARGO_TARGET" --extended
```

The default also reruns all nine retained standalone callable tests.
`--skip-standalone` records that the standalone gate was not rerun while still
executing the ordinary callers and loader controls. `--extended` composes with
the six existing identity, collector, pipe, pidfd, waitid and group-signal
profiles separately and together, then runs combined strict Clippy. Their
current-source publications must be regenerated first; stale sources refuse.

Run one physical Worker qualification at a time for a UID, with
`RUST_TEST_THREADS=1`. Other Worker suites' malformed child records must not
overlap ownership scans. These opt-in consumer gates do not establish physical
ARM64 execution, complete-Worker retirement, whole-chain completion or
production activation. Exact committed-source gates remain separate.
