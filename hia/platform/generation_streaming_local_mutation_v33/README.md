# Streaming generation local mutations V33

This component implements the existing generation `bind_job`, `fail` and
`cancel` decisions in HIA. The original M12 public methods dispatch to it when
the explicit `hia-generation-local-mutation-native` feature is enabled. The
Node feature forwards that choice to M12. Default features remain disabled.

## Execution and ownership

`mutate.hepta` selects transaction phases, recovery fences, semantic errors and
journal writes. The V32 streaming fold replays the complete original journal
domain. The synchronous boundary borrows the caller's existing SQLite
connection. It transports bytes, executes the requested SQLite operation and
retains the actual original error object; it does not open another connection
or load another SQLite implementation.

These three methods do not require clock, funding or claim owner calls. The
local carrier rejects those action codes. It preserves the invocation's own
COMMIT observation independently of a later readback failure. A failed update
attempts the original rollback once. Existing durable recovery observations
remain distinct from operation results.

The source domain includes 4,096 records, 8,192 operations and the complete
original event codec. Variable-length UTF-8 job identifiers use their actual
length. The error mapping preserves invalid-argument, history, recovery and
store error precedence; the carrier does not replace a missing implementation
with a successful result.

## Feature configurations

| Configuration | Prepare implementation | Local mutation implementation |
| --- | --- | --- |
| Default | Original Rust | Original Rust |
| `hia-generation-prepare-native` | V32 HIA | Original Rust |
| `hia-generation-local-mutation-native` | Original Rust | V33 HIA |
| Both features | V32 HIA | V33 HIA |

The local feature adds no package or dependency. The existing 29-member
workspace and lockfile are retained. The versioned [graph checker](../../../scripts/ci/hia_exact_ci_graph_v33.py)
admits only the three reviewed feature declarations relative to committed V32
and checks actual Cargo metadata, including targets, dependencies and resolved
features. Local-only execution and combined execution require separate actual
test binaries.

## Native producer

[build_static.py](build_static.py) uses the repository's pinned toolchain and
an explicit `direct` or `selfhost` backend. It emits a deterministic archive
with the public entry `trnm_g33_mutate_step`. Its separately admitted fold
dependency is `trnm_g32_fold_step`. The mutation archive contains no SQLite
object. Selfhost requires the compiler path and exact SHA256.

The producer checks the actual V32 fold source identity from
[v32-inputs.json](v32-inputs.json), every composed source before and after
emission, and the normalized symbol roster. A producer receipt records
emission; actual consumer execution and final linked-object admission are
separate checks.

## Validation

[qualify_original.py](qualify_original.py) compares actual original public
methods with the native mutation and fold images. It compares return values,
exact errors, complete physical SQLite rows, configuration, journal roots and
the invocation's own committed checkpoint. The 58-case development fixture
includes 24 successful results, 34 exact invalid results and a 1,048,577-byte
UTF-8 job identifier. The actual original/native development comparison passed
on the frozen source cut; this is a bounded method comparison.

The checked-in M12 tests exercise the complete fixture through actual native
adapters, the full record/operation/event domain, cold reopen, held writers,
all three post-COMMIT error routes, rollback and malformed-history priority.
The Node tests exercise the existing terminal-owner routes. Each native
backend must run both feature configurations and strict Clippy on the exact
source being qualified. The four original funded heavy tests retain their
bodies and original ignore reasons; these method tests do not count them as
executed.

Full-package Rust retirement, default activation, complete fault/race/crash
coverage, cross-target behavior, resource accounting, chain throughput and
whole-chain production acceptance remain open. The migration inventory keeps
`node_integration_complete`, `retirement_accepted` and production flags false.
