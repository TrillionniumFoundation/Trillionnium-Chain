# Executor scheduler: actual native qualification, 28 December 2026

This package records the frozen 31-source scheduler publication tested by
HeptaRuntime job `1a2bcb9e420-49c7-8934`. Its authoritative result is
`succeeded`, exit 0, with complete durable stdout and stderr. The source
snapshot is based on Git commit `350b9d52cbe33ebdfe728065b0b261e37e7850a3`;
the new caller and publisher files were uncommitted during this run.
`source-map.json` identifies every actual tested byte and mode. This is
not a claim about a later committed Cargo graph, whole-crate retirement,
whole-chain native execution, or production activation.

## Recorded execution

| Boundary | Actual result |
| --- | --- |
| Selfhost production archive | 57 functions; 184,550 bytes; SHA-256 `0cb2c1c91da8ea8dedb15f6cc1800ef4e2a656880fac3ebda4e77da78a627c2b`; one `executor.o` member and one public callable entry; no imports or relocations |
| Static consumers | C11 and Rust each executed 5,319 cases; C++17 executed 47 selected ABI cases |
| ABI coverage | Three operations, seven scheduling strategies, all eight pointer residues, reused scratch, refusal atomicity, malformed frames and capacity controls, and a 1,970,199-byte maximum scratch span |
| Historical Rust | 5,282 real original comparisons: 5,074 exact results, 181 explicit reader high-water repairs, and 27 original version panics versus typed native refusals |
| Reader repair | All old/new results are retained; 131 changed cases contain an actual conflict in the original Rust grouping |
| Ordinary executor | Default 262 tests and selected 265 tests; both strict Clippy runs passed |
| Ordinary Bench | 15 tests, including existing CLI execution through `trnm-executor/hia-schedule-native`; strict Clippy passed |
| Admission controls | 11 publication test methods and 18 real ordinary-loader controls, including simultaneous archive/manifest replacement, links, canonical encoding, profile/target selection, output poisoning, and rollback |
| Final run | All 38 recorded commands passed; all 31 sources and both native products were identical before and after execution |

The selected ordinary executor test ELF and all three static consumer
ELFs contain the exact emitted HIA machine-code text. The original Rust
adapter was built with Rust 1.95.0 from 600 actual Git files: the complete
executor and Types dependency crates, the unchanged workspace and lock,
all 30 original member manifests, and their real Cargo target/build files.
No stub or dependency edit was used. Lazy object fetching is disabled.
The old six-pin oracle epoch remains unchanged; four dependency/workspace
identities in that older epoch differ from this explicitly identified
350b history, so this package does not relabel this run as that older epoch.

## Preserved failures and boundaries

The first native build refused inherited `0600` source modes. The subsequent
mode record proves unchanged bytes against actual Git before normalization.
An initial ordinary ABI declaration/order was corrected before actual
native integration execution; its earlier metadata-only typecheck remains
development evidence. The initial ordinary strict Clippy run refused a
constant assertion; its original stderr and the later successful run remain.

The first original-comparison development job was deliberately cancelled
after whole-workspace Git archive fetching produced no materialized files.
Its authoritative cancelled status, zero-byte streams, process observations,
and verified removal of the eight observed owned processes are retained.
The successor reads only the exact necessary local Git blobs. A separate
summary-wrapper `KeyError` is also retained; the formal qualification itself
completed successfully before that wrapper was run.

The existing optional Bench report formatter still binds the historical
executor source. A real Cargo invocation with that existing native report
feature returned 101 at `profile report source extent`, after reaching the
actual executor `src/lib.rs` pin. The unchanged guard and its 5,144-byte
original stderr are retained. That formatter requires a separate successor
before coexistence can be claimed. The ordinary Bench scheduler tests above
do not establish native report-formatter qualification.

## Files and verification

`observations.tar.gz` contains the complete selected raw command streams,
request bytes, per-case observations, actual emission receipts/Core data,
source maps, original Cargo/adapter compile records, preserved development
failures, and authoritative runtime status/read receipts. Original bytes
are preserved. The archive is deterministic: sorted regular members, fixed
metadata and gzip timestamp zero. `manifest.json` records each member's
uncompressed SHA-256 and size, the full uncompressed tar identity, and the
compressed archive identity. Repeated raw streams remain separate records.

Cargo targets, copied historical sources, isolated source-mutation fixtures,
and executable/object/archive working files are excluded. Their tested
identities remain in the actual reports; the two installed native publication
files are recorded in `source-map.json`. The report identifies the actual
original comparison inputs, rather than reconstructing missing history.

Run `python3 -B verify.py` to validate the saved package. Run
`python3 -B verify.py --repository /absolute/path/to/Trillionnium-Chain`
to additionally check the current 31 source bytes/modes and two installed
publication files. The verifier reads the archive without extracting it.
It validates recorded evidence and does not rerun native qualification.
The enclosing Git commit supplies the package's reviewable trust anchor.
