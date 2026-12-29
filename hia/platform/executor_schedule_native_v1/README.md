# M06 Selfhost scheduler static publication

This module emits the retained [scheduler HIA](../../src/executor/schedule.hepta)
and [binary64 operations](../../src/math/binary64.hepta) as one Linux x86-64
static archive. It provides real C11, C++17, and Rust 2021 consumers and an
executable qualification tool. The ordinary typed caller lives in
[trnm-executor](../../../trillionnium/crates/trnm-executor/src/schedule_native.rs).

The production archive is exactly 184,550 bytes, SHA-256
`0cb2c1c91da8ea8dedb15f6cc1800ef4e2a656880fac3ebda4e77da78a627c2b`.
It contains one `executor.o`, exports only `trnm_executor_schedule_hia_v1`,
and has no undefined imports or relocations. The real 673,903-byte Selfhost
compiler is pinned to
`87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54`.
The builder genuinely emits the 57-function object, renames its one export
with `objcopy`, executes deterministic `ar`, and inspects the actual ELF and
archive. A source receipt does not establish execution.

## ABI and memory contract

[abi.h](abi.h) declares the six-word borrowed-span Selfhost entry with a
`uint32_t` return; Rust declares the same return as `u32`. Input, output, and
scratch must be disjoint, live, non-null spans owned by the caller. Byte
alignment is sufficient. There is no packed Direct wrapper status word.

The retained `EXSCH001` frame has a 128-byte header, followed by each
transaction's four u64 descriptor words, object/version reference pairs,
and opaque payload bytes. Words are little endian. Operation 0 groups
transactions, operation 1 checks a pair for conflict, and operation 2
computes the adaptive decision. Strategies 0 through 6 are Original,
FootprintDesc, WriteFirst, WriteLast, HotBucketInterleave, AutoAdaptive,
and AggressiveGreedy.

For `N` transactions and `R` raw references, callers check arithmetic before
allocating `4096 + 168*N + 72*R` scratch bytes. Grouping requires output
capacity `264 + 16*N`; the other operations require 256 bytes. These are
capacity formulas, not a new transaction-count ceiling. Success returns
`EXSCOUT1`, operation, count, group count, selected strategy, all 17 profile
words, all 10 decision words, and ordered offsets/indices for grouping.

| Return | Meaning | Output | Scratch |
| --- | --- | --- | --- |
| 0 | Complete result | Declared result prefix only | Required prefix only |
| 1 | Invalid or truncated frame | Unchanged | Unchanged |
| 2 | Wrong magic | Unchanged | Unchanged |
| 3 | Invalid effective configuration or operation | Unchanged | Unchanged |
| 5 | Inconsistent versions in one transaction | Unchanged | Validated prefix may change |
| 100 | Arithmetic or capacity refusal | Unchanged | Unchanged |

Input and bytes outside each borrowed span remain unchanged on every
return. Success preserves the output suffix. Qualification separately
checks scratch's required prefix and preparation-free rejection atomicity.
It exercises every pointer residue modulo eight, reused allocations, zero
and short capacities, and 8,192 transactions with scratch beyond 1 MiB.
The independent ABI consumers' 8 MiB extent and 16,384-row limits are test
transport budgets, not hidden scheduler limits.

## Publication and ordinary selection

The unique literal `SOURCES` list in
[build_schedule_native.rs](../../../trillionnium/crates/trnm-executor/build_schedule_native.rs)
defines the current producer, caller, type, Cargo, and test closure. The
publisher requires the full set and excludes its two outputs. Sources must
be canonical regular files with one hard link. Descriptor and path
identities are checked before, during, and after reads.

`native/executor_schedule_selfhost.hex` is lowercase hex without whitespace.
Its decoded archive must match the fixed production identity above.
`native/executor_schedule_selfhost.manifest` is canonical LF text:

```text
trnm-executor-schedule-selfhost-v1
compiler <fixed compiler sha256>
archive schedule <fixed archive bytes> <fixed archive sha256>
source <repository-relative-path> <bytes> <sha256>
```

Source rows follow the loader's exact sorted list. CRLF, extra rows,
changed sources, linked inputs, noncanonical hex, and a mutually consistent
archive-plus-manifest substitution are refused. Final verification is
inside the installation rollback boundary. A concurrent conflict on one
output does not prevent restoring every other owned output.

Ordinary selection requires `hia-schedule-native` and
`TRNM_EXECUTOR_SCHEDULE_PROFILE=selfhost`. Profile-only, feature-only,
Direct, unknown, and cross-target selections fail closed. The std-only
loader supplies captured bytes to fixed `/usr/bin/sha256sum` on stdin and
validates its exact output. It adds no Cargo dependency or lockfile change.
Ordinary Bench can select `trnm-executor/hia-schedule-native` without
changing its historical profile guards.

## Historical Rust differential

This suite explicitly uses actual commit
`350b9d52cbe33ebdfe728065b0b261e37e7850a3`, tree
`a99e011b83f73024c5cde2a7d7b5837afddc0ecd`. Its original executor library is
260,802 bytes, SHA-256
`d5cf48dfe4daa00bd739b39bd3dbbc2148f6bddf171eb0e356b0f1df434db5f4`.
The qualifier materializes real historical Git files, preserves the whole
original executor body, and uses the retained Rust adapter and
`compile_original` helper to build and execute that Cargo library.
It reads complete `trnm-executor` and `trnm-types` trees, the original
workspace Cargo manifest and lock, all 30 original member manifests and
their actual Cargo target/build files. It records each real Git blob,
SHA-256, and file mode. No stub, shortened member list, dependency edit,
or network-driven lazy object fetch is used. A required absent Git object
is a failure; unrelated native publication archives are outside this
historical Rust build closure.

The older [six-source table](../../tests/oracles/executor_original_sources.json)
remains unchanged. Four dependency/workspace identities from that older
epoch differ from 350b. This suite records the six actual 350b blobs and
does not claim a rerun of the older six-pin epoch. It checks Rust 1.95.0
x86-64 and retains the actual compiler, Cargo filenames, adapter binary,
commands, and original execution streams.

Every common case is an exact original result, an original version panic
versus native typed refusal, or the explicit reader high-water repair
already present in HIA. The legacy implementation updates a reader's last
group; HIA preserves its maximum group. The retained four-transaction
counterexample shows why a later reader must not move that dependency
backward and admit a writer into a conflicting group. Both independent
models are checked against actual execution. Native groups must satisfy
the raw pairwise conflict graph and contain every transaction index once.
Differences retain complete old/new results and original conflicting
pairs. Unexplained differences fail qualification.

## Reproduction and limits

Use a source-complete repository, the pinned Hepta environment, and Rust
1.95.0. Every destination must be fresh, canonical, and outside the repo.

```bash
python3 -B -m hia.platform.executor_schedule_native_v1.publish \
  --output /absolute/fresh-executor-publication --install
python3 -B -m hia.platform.executor_schedule_native_v1.qualify \
  --output /absolute/fresh-executor-qualification --bench
```

Qualification compiles real C11/C++17/Rust consumers and verifies their
complete linked HIA machine code. It executes original/native comparisons,
borrowed-memory controls, and the actual ordinary build script's isolated
refusal cases, followed by default/selected executor tests and strict
Clippy. `--bench` adds ordinary Bench tests and strict Clippy through the
selected dependency feature. Positive commands must run at least one test.
Selected executor test ELFs must contain the pinned native code.
`--skip-ordinary` is an explicit ABI-development mode with ordinary claims
kept false.

Requests, responses, stdout/stderr, exit codes, actual binary/compiler
identities, per-case observations, historical differences, and source maps
before and after remain in the output directory. Cargo targets and the
historical source mirror are working inputs, excluded from compact delivery
evidence. Failed and interrupted runs remain failed observations.

This boundary does not replace the complete executor crate, derived
logarithmic metrics, environment parsers, the complete Bench runtime,
Node, or chain. Publication and ABI qualification do not activate
production or retire the original implementation. Ordinary execution
claims require their own completed commands.
