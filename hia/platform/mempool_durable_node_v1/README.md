# Ordinary Node durable mempool decisions

This publication connects the previously executed HIA retained-group selection
and terminal-GC decisions to the ordinary Node caller through the safe M05 API.
The Node owns its SQLite connection, transaction, candidate loading, nonce
observations, validated transaction objects, and writes. Native HIA receives an
immutable bounded observation and returns ordered indices and counts. It does
not receive a database pointer or acquire transaction ownership.

The default Cargo profile retains the original Rust decisions. Selecting
`trnm-pon-node/hia-mempool-durable-native` together with
`TRNM_MEMPOOL_DURABLE_PROFILE=selfhost` selects both native decisions. Either
selector alone, unknown profile values, and the Direct comparison ABI are
rejected. There is no automatic fallback after a selected native refusal.

## Native publication

`publish.py` calls the original batch and terminal-GC native builders. It
requires the sealed 673903-byte Selfhost compiler with SHA-256
`87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54`.
It checks the actual archive, its sole member, x86-64 ELF text, sole public
symbol, empty undefined-import roster, and absence of relocations. The emitted
archive bytes must equal the qualified standalone production archives. Direct
GC output remains a comparison artifact and is never installed for Node.

The exact sorted source roster comes from the M05 `durable_build.rs` loader.
It includes the callers, loader, HIA programs, typed bridges, original oracle,
native tests, publisher, qualification runner, toolchain pin, and Cargo inputs.
Every source is read as a canonical single-link regular file with descriptor
and path identity checks before and after reading. The historical Rust owner
at commit `d2fdf1054ac7ad6682b5bdc7c538be4971284d7a` is recorded separately from
the current owner. The GC oracle independently checks both the current full
owner file and the unchanged 1237-byte original decision loop.

The manifest begins with `trnm-mempool-durable-selfhost-v1`, the compiler line,
two ordered archive lines (`batch`, then `gc`), and all sorted source lines.
All lines terminate with LF. Archive hex is lowercase with no whitespace.
The three outputs are installed under
`trillionnium/crates/trnm-mempool/native/`. Installation stages regular files,
checks the previous publication interval, replaces only these outputs, and
restores its own replacements on failure. Historical publications and builder
guards remain unchanged.

From the repository root, with the pinned Hepta environment selected:

```sh
python3 -B -m hia.platform.mempool_durable_node_v1.publish \
  --compiler "$HIA_NATIVE_COMPILER" --output /absolute/external/fresh-publication \
  --install
python3 -B -m hia.platform.mempool_durable_node_v1.qualify \
  --output /absolute/external/fresh-qualification
```

## Qualification boundary

The runner requires actual Rust 1.95.0 for x86-64 Linux. It preserves every
command, exit status, stdout, stderr, and source interval outside the source
tree. It queries that exact compiler for its sysroot, verifies its canonical
`lib` directory, and supplies that directory to Cargo through
`LD_LIBRARY_PATH`. Cargo supplies its normal target and host-library directories;
the unchanged SQLite boundary checks the complete derived set. Inherited loader
overrides are removed from the qualification environment. The standalone native
oracles do not receive this Cargo-only setting. Any successful Cargo command
that reports an unqualified SQLite boundary still fails qualification.
It runs publication refusal controls; retained standalone original-Rust,
Direct, Selfhost, C and Rust bridge suites; both default and selected ordinary
M05/Node tests; and strict Clippy in both profiles. It also executes exact
missing, mismatched, and noncanonical profile rejection controls.
The Direct packed-GC comparison ABI is separately compiled as an expected
rejection. The final runner captures the full integrated Node v2 source closure
before and after execution. `--target-dir` can reuse an existing canonical
external Cargo build cache; command execution, native linkage inspection, and
source validation are still repeated for the current sources.
Cargo-produced executable files have a separate reader: only a regular ELF
inside the selected target directory with one link or the exact two ordinary
Cargo aliases is admitted. Streamed full-file identities and descriptor/path
checks surround a bounded, read-only mapped `.text` extraction. Source files
retain their stricter single-link rule.
The actual selected M05 build-script executable reported by Cargo is also run
against isolated exact input copies. One canonical fixture must emit both
qualified archives. Nine refusals check changed source bytes, CRLF, uppercase
or whitespace in hex, separately self-consistent replacements of each archive
and its manifest row, multiply linked and symlinked sources, and a trailing
manifest row. Every refusal must leave its output directory empty. These checks
execute the production Rust loader and never modify the active publication.

The ordinary test context retains the existing real Linux Host predicate. Its
Cargo runner executes the seven protected public test targets in an actual
bounded, non-root systemd service beneath the original fixed parent. Other test
ELFs run directly. Cargo and Rust compilation stay outside that service. The
context refuses an existing parent it does not own, records kernel properties,
original arguments, output streams and actual exit codes, and restores its own
temporary parent/unit state before a final PASS. CI markers and source receipts
are not fabricated to bypass the kernel predicate. `host/report.json` records
setup, executions and cleanup; each command supplies its actual timeout.

A complete `cargo test --all-targets` command runs many independent test
executables. Its default total timeout is 7200 seconds, selected explicitly
with `--full-suite-timeout-seconds` in the range 2400 through 14400. Each
individual test ELF retains its original 2400-second limit, including the
actual constrained service runner. Command reports record both limits. This
separates the total suite duration from per-test execution and leaves fixtures,
test selection, compiler optimization, assertions, and Host resource controls
unchanged. An expired interval remains a failure with its original streams.

The base CI command is the ordinary default/selected gate and may use
`--skip-standalone` because the independent native differential workflow owns
that separate repetition. An explicit `--extended` run additionally executes
durable plus QoS coexistence, the re-emitted six-archive Node boundary together
with durable selection, their strict Clippy checks, and the normally ignored
4500-admission/563-block bounded-cache lifecycle with native durable selection.
That full signed lifecycle runs first inside the actual Host context, before
the long default and selected all-targets suites. Every later suite and
composition control still executes before the final success result.
Those scopes have separate report flags. Filtered adapter tests must execute
the four exact named tests; the lifecycle filter must execute exactly its one
named test. Zero-match success is refused. Unfiltered Cargo test commands record
their real summaries, and empty bin/example targets add no passed tests.

```sh
python3 -B -m hia.platform.mempool_durable_node_v1.qualify \
  --output /absolute/external/fresh-extended-qualification --extended \
  --target-dir /absolute/external/owned-cargo-cache
```

The actual ordinary Node binary is built in each profile. Its symbol table and
executable `.text` are inspected: both complete emitted native text blocks and
their public symbols must be present for the selected profile and absent for
the default. This checks actual linked machine code alongside execution of the
ordinary caller tests. A successful emitter receipt alone does not qualify
ordinary Node execution. `--skip-standalone` records that the separate original
oracle suites were not repeated in that run; it does not imply they passed.

Changes to M05 or Node Cargo inputs require re-emitting their existing bound
QoS, transport, Worker, and Node archives. The separate
`node_integrated_source_v2` successor orchestrates that source refresh without
relaxing old parent or historical publication guards. Full source freeze and
native regeneration precede the final ordinary Node run.

This module establishes selected ordinary-caller integration. It does not
retire the default Rust profile, replace SQLite, enable production activation,
or claim whole-chain native completion.
