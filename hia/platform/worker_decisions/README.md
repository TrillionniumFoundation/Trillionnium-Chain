# Ordinary Worker HIA decisions

This component publishes thirty HIA value entries in an explicitly selected
Selfhost archive for the ordinary `trnm-worker-agent`. The ordinary product
requires twenty-nine entries; the retained scalar retry policy remains required by the
unit-test ELF.
The actual `StandardProofAdapter::verify`, `assigned_skip_reason`, transaction
transition, audit export, and LLM retry callers select the native functions.
The separate clock archive supplies the existing native clock owner.
TEE and ZK receipt
adapters retain their existing receipt handling and reach the selected standard
output classifier.

| Decision | Native entry | Preserved behavior |
| --- | --- | --- |
| Model output | `trnm_worker_model_output_hia_v1` | Original Unicode trim, empty-output precedence, control/filler exclusions, scalar limit, acceptance and reason strings |
| Assigned eligibility | `trnm_worker_assigned_eligibility_hia_v1` | Canonical RequestStatus parsing, status-first priority, absent versus empty assignment, exact worker bytes |
| Retained scalar retry policy | `trnm_worker_adapter_retry_policy_hia_v1` | Full-width saturating backoff, retriable/attempt priority, zero-delay no-sleep, unchanged terminal results and exact sleep ordering |
| Workflow templates | `trnm_worker_workflow_templates_hia_v1` | Complete commit/reveal text and checked output measurement |
| Diagnostic text | `trnm_worker_adapter_error_truncate_hia_v2` | Original Unicode scalar truncation over the complete input domain |
| Ack verdict | `trnm_worker_ack_flush_verdict_hia_v1` | Original flush outcome priority and result fields |
| Terminal control | `trnm_worker_adapter_terminal_strip_hia_v1` | Original terminal cleanup and Unicode behavior |
| Numeric configuration | `trnm_worker_adapter_retry_config_hia_v2` | CLI/environment/default precedence and full-width integer parsing |
| Transaction transition | `trnm_worker_adapter_attempt_transition_hia_v1` | Success before deterministic rejection, retry exhaustion, current/prior receipt priority, exact sleep |
| Audit reputation | `trnm_worker_audit_reputation_hia_v1` | All seven fields for the full optional signed delta domain; unknown deltas produce absent fields |
| LLM attempt transition | `trnm_worker_llm_attempt_transition_hia_v1` | Success, nonretriable failure, exhaustion and continuation; complete original response/error values and exact sleep ordering |
| Audit table tokens | `trnm_worker_audit_table_tokens_hia_v1` | Complete 18-column header, separators, row framing and full-width task ID |
| Audit text cell fragments | `trnm_worker_audit_cell_fragment_hia_v1` | None, empty text and byte-exact CR/LF/pipe escaping over arbitrarily many fragments |
| Audit numeric fragments | `trnm_worker_audit_reputation_fragment_hia_v1` | Six optional signed/unsigned fields, all presence masks and full numeric domains |

The additional audit entries cover selection, display labels, three index
construction/serialization entries, two JSONL entries, provenance, four query
formatting entries, generic index validation, opaque lookup normalization,
query-offset selection and raw Unix path-format classification. The last entry
now reaches the ordinary export handler at its original format-selection point.
See [audit path format](../../src/worker_agent/audit_path_format.md) for raw-path,
Selfhost u32 ABI and original-caller verification.

The output classifier borrows the existing UTF-8 string without copying it.
The eligibility boundary constructs one checked frame containing the three
strings. That frame has no policy length ceiling, but it adds an allocation
whose performance and allocation-failure parity require separate measurement.
The retained scalar-policy boundary uses a 17-byte stack request and a 9-byte result, checks the
unchanged output suffix and scratch, and rejects every nonzero native status or
non-Boolean retry result. Its raw native return type is `u32`, and the six
borrowed-buffer ABI arguments use `usize` extents on the admitted target. Every
HIA object is import-free and owns no filesystem, process or network state.

## Build selection

The ordinary default build retains the original Rust behavior. Native selection
requires both the Cargo feature and the build profile:

```sh
bash scripts/project-preflight.sh
TRNM_WORKER_DECISIONS_PROFILE=selfhost cargo build \
  --locked --offline --manifest-path trillionnium/Cargo.toml \
  -p trnm-worker-agent --features worker-decisions-candidate
```

The qualified host and target are `x86_64-unknown-linux-gnu`. The build scripts
reject unknown profiles, missing feature selection, a different target, missing
verified dependency metadata, changed bound sources or changed archive bytes.
A malformed native result is an explicit contract error in the selected caller.

The archive contains thirty independently emitted objects from the repository's
pinned Selfhost compiler. Only their public `f0` symbols are renamed; the build
compares the complete original and renamed `.text` sections byte for byte.
The source manifest binds each actual composition dependency, the component
registry, toolchain lock, emitter tooling, and ordinary Rust caller/boundary.

## Reproduction

Set `HIA_TOOLCHAIN_ROOT` to a clean checkout of the commit in
`hia/toolchain.lock.json`, and set `HIA_NATIVE_COMPILER` and
`HIA_NATIVE_COMPILER_SHA256` to the retained qualified compiler. Rust 1.95 and
the retained Cargo lockfile are used for the original implementation and
ordinary Worker comparisons.

```sh
bash scripts/project-preflight.sh
python3 -B -m unittest hia.tests.test_worker_model_output_verify -v
python3 -B -m unittest hia.tests.test_worker_assigned_eligibility -v
TRNM_HIA_ASSIGNED_BACKEND=direct python3 -B -m unittest \
  hia.tests.test_worker_assigned_eligibility -v
python3 -B -m unittest hia.tests.test_worker_active_retry -v
TRNM_HIA_RETRY_BACKEND=direct python3 -B -m unittest \
  hia.tests.test_worker_active_retry -v
python3 -B -m hia.platform.worker_decisions.static_build \
  --output /tmp/trnm-worker-decisions-rebuild
python3 -B -m hia.platform.worker_clock.static_build \
  --output /tmp/trnm-worker-clock-rebuild
```

The build directory must be new and outside the source checkout. Reproduction
emits `worker_decisions_source.json`, `worker_decisions_binding.rs`, and
`worker_decisions_selfhost.hex` for comparison with the retained files under
`trillionnium/crates/trnm-worker-task-state-boundary/native/`. The optional
`--install` mode is create-only and is intended for the first publication of
those files.

The ordinary consumer qualification runs complete default and selected Worker
tests, compares their exact test rosters, checks all declared native
paired tests and the four retry comparisons present in both profiles, and
inspects both the executable and unit-test ELF. It also runs eight actual audit
CLI exports per profile, comparing complete JSONL, Markdown and both index
files for mixed, excluded, empty and oversized journals. The oversized report
contains selected cells above one MiB, output above two MiB and an excluded
large row between selected rows. It verifies
the complete emitted HIA text, including internal helpers, rather than only a
symbol name. Raw command output and exit codes remain in the qualification
directory together with source snapshots and structured results.

```sh
python3 -B -m hia.platform.worker_decisions.qualify \
  --output /tmp/trnm-worker-decisions-consumer \
  --target-dir /tmp/trnm-worker-decisions-default-target \
  --selected-target /tmp/trnm-worker-decisions-selected-target \
  --native /tmp/trnm-worker-decisions-rebuild \
  --clock-native /tmp/trnm-worker-clock-rebuild
```

Set `TRNM_HIA_RUSTC` to the pinned toolchain's actual `bin/rustc`, rather than
the rustup shim. `check_profiles.py` accepts the completed selected Cargo JSON
stream and the selected target directory. It executes that actual compiled
boundary build script in ten separate source copies, covering successful
selection, feature-only behavior, and eight configuration/source/archive
refusals before native staging.

## Complete Markdown consumer

The selected `render_enterprise_audit_markdown` composes the existing table-token,
text-cell and numeric-fragment entries. Every output byte, including header,
punctuation, escapes and decimal numbers, comes from those HIA entries. Rust
supplies the typed field order, ABI frames and complete byte accumulation.

A text fragment has at most 524,288 payload bytes and at most one MiB of returned
output. The full cell and full report have no additional wire-length or row-count
ceiling. `Some("")` is a successful zero-byte fragment; `None` emits its native
placeholder. UTF-8 scalars may straddle fragments, so only the complete accumulated
report is converted to a String. The selected caller preserves the original
`File::create` before full materialization, followed by one `write_all`; it does
not stream fragments into the destination file. Index generation remains after
the report write in the original active CLI route.

## Original behavior and tests

Model-output tests extract the exact retained Rust declarations and their
complete original regression test from unchanged Worker source. Assigned-task
tests build a copy of the complete current Rust workspace and append only an
observer. The observer verifies the retained original function body, strips
native-profile variables, disables default features, and rejects accidental
native selection at compile time. Source bytes are checked before and after
observation.

The retry integration retains all four original declarations as `*_original`
helpers. Default production calls these helpers; selected tests also retain
them. The original transaction loop calls `backoff_delay_ms_original`, and the
original LLM loop calls `exp_backoff_delay_ms_original`, which itself calls the
original backoff. No retained reference loop reaches a selected wrapper. The
source guard allows only these exact identifier changes before comparing the
frozen original declaration hashes. The complete Worker observer still builds
separate original and native-consumer copies.

The integrated retry tests compare every returned field and the full operation
and sleep trace with the original loop: 1,380 LLM cases and 2,049 transaction
cases. They include terminal and execution failures, retry-budget exhaustion,
zero-delay schedules, attempt 63/64 saturation, and full-width retry limits with
early termination. Scalar checks cover both sides of every saturation threshold
and compare the selected typed policy predicate at full-width attempt limits.

The complete transaction consumer adds 2,112 comparisons of real loop results
and operation/sleep traces. They cross receipt absence, stdout/stderr priority,
receipt carry between attempts, all terminal outcomes, signal exits, zero delay
and full-width saturation. The independent HIA transition uses a 23-byte request
and returns action, receipt source and sleep in ten bytes. Receipt strings and
process handles remain caller-owned.

The audit consumer is reached through `main.rs`'s active `mod audit` and
`audit.rs::handle_export_audit`. It applies the seven-field native projection inside
the actual `to_enterprise_audit_export` conversion. Two selected tests compare 1,128 complete
records and JSON byte sequences with the retained Rust conversion, including
all four recognized deltas, unknown values, signed extremes, and provenance
combinations. The native boundary checks its nine-byte input, result framing,
output suffix and scratch. Actual CLI observations include 193 mixed input
records, of which 184 must be exported in the same order, nine excluded records,
and an empty journal. They verify all complete export and index bytes across
both profiles. The complete default and selected suites and final ELF inspection
remain the integration acceptance criteria.

The output and eligibility kernels execute against Direct and Selfhost. Their tests cover malformed
UTF-8, frame/configuration truncation, full-width limits, result-capacity
priority, unchanged caller buffers, Unicode boundary cases and large strings.
Selfhost tests exercise actual spans above one MiB; the Direct foreign-buffer
test wrapper retains its existing one-MiB extent limit. The eligibility suite
declares that one Direct fixture limitation explicitly.

## Retained two-core qualification — 2026-12-19

| Check | Actual result |
| --- | --- |
| Model-output original differential and ABI suite | 5 tests passed; 5,640 native calls across Direct and Selfhost |
| Assigned eligibility | Selfhost 8 passed; Direct 7 passed with the one declared fixture-extent skip |
| Genuine active original assigned decision | 4,091 cases matched; retained original regression passed |
| Default ordinary Worker | 390 unit tests and 10 integration tests passed |
| Selected ordinary Worker | 393 unit tests and 10 integration tests passed |
| Exact complete test roster | Three named native paired tests added; no retained test removed |
| Strict Clippy and workspace rustfmt | Both Clippy modes and workspace format check passed |
| Native build selection | All seven isolated actual build-script checks passed |
| Source and branch integrity tests | 28 boundary tests and 43 source-integrity tests passed |

The complete emitted output-verifier text is 15,678 bytes; the eligibility text
is 35,601 bytes. Both complete code regions matched in the ordinary dev Worker,
test-profile Worker and unit-test ELF, each inside a read-only executable load
segment. Default artifacts contained neither selected native entry.

The retained qualification records include the first profile-tool failure
(missing pinned-toolchain initialization), its correction, and the successful
subsequent run. Inventory-reference and sparse-checkout setup failures are also
retained with their corrections. Successful later results do not replace those
earlier observations.

These retained results cover the output and eligibility integration before the
retry entry was added. The retry increment has a separate three-object archive,
full default/selected qualification and renewed build-profile checks, recorded
in [the retry qualification report](../../qualification/worker-retry-decisions-20261219/report.json).
The previous archive remains the evidence for the two-core baseline.

The migration inventory registers the output and eligibility additions without accepting any original
Rust package retirement. Whole-chain default activation, package retirement,
cross-target equivalence and composition with the older independently bound
Worker profiles retain their existing qualification requirements.

## Retry source compatibility and fixture permissions

The current complete Worker source is recorded independently from the retained
original. `worker_retry_main_original.py` checks all four retained bodies,
their original-only call graph, and the exact selected regions before reversing
only the named integration edits. The complete recovered file must match the
existing historical SHA256; existing original pins are unchanged. Eight controls
check this recovery and reject unrelated changes.

Run qualification with process-local `umask 077` so the existing private-file
fixtures have owner-only creation permissions. The initial Mac SSH qualification
inherited `umask 0002` and failed twelve existing permission checks in each mode.
That failure remains in the evidence; product permission checks are unchanged.

## Transaction and audit consumer qualification — 2026-12-22

The preceding ten-entry integration passed 407 default and 418 selected unit
tests, ten integration tests in each profile, both strict Clippy checks, the
workspace format check, twelve actual audit CLI calls and all ten build-profile
cases. The complete source guards passed 48 tests. The first sparse-checkout
format failure and the subsequent full PASS are retained in
[the qualification report](../../qualification/worker-transition-audit-consumer-20261222/README.md).

## Complete LLM transition and artifact roles

The LLM transition consumes a 17-byte typed request and returns an action plus
an eight-byte sleep duration. Its outcomes distinguish successful execution,
retriable errors and nonretriable errors. The complete transition preserves
success-first behavior, nonretriable-before-exhaustion priority, inclusive retry
budgets, zero-delay schedules and full-width saturating backoff. Original
response and error objects remain owned by the caller.

The native archive still retains the original scalar policy for its historical
full-width differential tests. Ordinary execution reaches the complete
transaction and LLM transitions. Inspection uses two fixed artifact roles:

| Artifact | Exact required native decision roster |
| --- | --- |
| Selected ordinary Worker, including the ordinary binary emitted during test builds | Thirteen production entries, excluding the retained scalar policy |
| Selected unit-test executable | All fourteen entries, including the retained scalar policy |
| Default profile | All fourteen selected entries and both clock symbols must be absent |

If an ordinary image retains the scalar policy, its complete code and executable
segment are still verified and reported separately from required consumption.
No arbitrary symbol subset is accepted. The qualifier uses the actual Cargo
artifact kind to choose the fixed role and checks every archive object even
when the linker discards its unused entry from the ordinary executable.

The qualifier checks the full section text and the bytes actually mapped by
each executable PT_LOAD segment. Twenty-three exact refusals cover each missing
production entry, missing retained policy in the test executable, complete LLM,
Markdown-fragment or optional-policy text drift, aligned executable-mapping drift, selected
symbols in a default image, and an unknown artifact role. Twenty-two cases modify
exact bytes of retained real ELF images; the remaining case passes an unknown
role. Each edit, original identity and exact diagnostic is retained. Original
binaries remain unchanged, and modified images are never executed.

The earlier composition qualifiers retain their frozen source and object
rosters. They describe those historical revisions; this fourteen-object
qualification uses the current single-profile observer above.


## Complete LLM consumer qualification — 2026-12-22

The complete LLM transition passed 407 default and 418 selected unit tests,
ten integration tests per profile, both strict Clippy checks, workspace format,
twelve actual audit CLI calls, ten actual build-profile cases and seventeen
exact ELF refusals. The original-source guards passed 53 tests; all five native
kernel tests executed Direct and pinned Selfhost. See
[the complete qualification](../../qualification/worker-llm-transition-consumer-20261222/README.md).

## Complete Markdown consumer qualification — 2026-12-22

The actual 18-column audit export now obtains table tokens, escaped cell fragments
and numeric reputation fragments from the three existing HIA kernels. The caller
retains complete in-memory materialization, a single file write and subsequent
index creation. Fragment sizing adds no new cell or complete-report size limit.

The fourteen-object integration passed 407 default and 420 selected unit tests,
ten integration tests per profile, both strict Clippy checks, workspace format,
sixteen actual audit CLI calls and ten actual build-profile cases. All 23 exact
ELF refusals passed. Sixty original-source guards and twelve native/original
oracle tests passed; table and composition suites exercised both Direct and
Selfhost, while cell and numeric ABI suites used pinned Selfhost. Large CLI
fixtures cross both UTF-8 fragment boundaries and the one-MiB cell threshold.
All 587 complete qualification inputs match their staged Git blobs. See
[the complete Markdown qualification](../../qualification/worker-markdown-consumer-20261222/README.md).

## Combined decisions, task state and clock — 2026-12-22

The current fourteen decision objects, the retained native task-state object and
the two separately bound clock objects passed together in the actual Worker.
The complete selected roster ran 430 tests, followed by the original 25 task-state
CLI processes, all 52 clock inputs and eight complete audit CLI exports. Both
strict Clippy and workspace formatting passed. Thirty-two exact diagnostic
controls exercised the actual ELF and Cargo observations; eighteen independent
validator tests also passed. All 612 local qualification inputs match staged Git
blobs, and 57 external reference files retain their exact formal identities.

The ordinary artifact requires sixteen combined native objects and the unit-test
artifact requires seventeen. Original internal concurrency and the 500 ms journal
deadline remain unchanged. See
[the complete combined qualification](../../qualification/worker-complete-clock-state-composition-20261222/README.md).


## Complete audit selection consumer — 2026-12-22

The selected audit export sends every original UTF-8 status, in source order,
to the existing HIA selection entry before record conversion or output I/O.
That entry owns every selection bit. The caller retains complete journal
parsing, the original journal byte bound, output materialization and index
creation. The typed borrowed-buffer boundary preserves empty, NUL, Unicode and
very long excluded statuses without adding a one-MiB or seventeen-MiB cap.
Native refusal remains an error; there is no Rust predicate fallback.

This increment adds the audit selection object to the retained fourteen-object
archive. The fifteen-object archive requires fourteen decision entries in an
ordinary selected Worker and fifteen in its unit-test executable. The original
fourteen objects and separately bound clock artifacts remain unchanged.

Qualification passed 407 default and 424 selected unit tests plus ten integration
tests per profile: 851 Rust test executions. Both strict Clippy modes, workspace
formatting, sixteen retained audit CLI calls, 104 clock observations, twenty-six
exact ELF controls and all ten build-profile cases passed. Sixty-six source
guards and thirty native/pure oracle tests also passed in their retained runs.

The additional real CLI qualification contains twenty successful processes and
thirty-two exact exit-code-1 refusals. It retains complete near-64-MiB and
64-MiB-plus-one journals, late malformed tails, original input bytes and
unchanged pre-existing export/index files. Its binaries are the actual ordinary
test-profile artifacts from formal qualification. All 593 union source files
match the qualified snapshots and staged Git blobs. See
[the complete audit selection qualification](../../qualification/worker-audit-selection-consumer-20261222/README.md).

Whole-Worker and whole-chain native completion, production activation and
package retirement remain false. The original eight-worker concurrency and
500 ms journal deadline remain unchanged.


## Complete audit display consumer — 2026-12-22

The selected audit converter delegates the original optional schema, provider,
model and adapter normalization to the existing HIA display-label entry. It
passes complete optional UTF-8 values through the borrowed-buffer boundary.
The canonical schema is used at the original shared normalization point, so
the existing v2 metadata and fingerprint calculation consume the same result
as the four displayed fields. The caller preserves the remaining eighteen-field
export, journal ownership, output rendering and index creation.

The boundary preserves None separately from native refusal, validates response
tags and ASCII payloads, and introduces no one-MiB or seventeen-MiB raw input
limit. Rust Unicode trimming, printable ASCII labels, provider/adapter length
64 and model length 128 retain their original semantics. There is no Rust
normalizer fallback after native refusal.

The sixteen-object decision archive preserves all fifteen previous objects.
Ordinary selected Worker artifacts require fifteen entries; unit-test artifacts
require sixteen. The two separately bound clock objects and their archive
remain unchanged.

Formal qualification passed 407 default and 428 selected unit tests plus ten
integration tests per profile: 855 actual Rust test executions. Both strict
Clippy modes, workspace formatting, sixteen retained audit CLI invocations,
104 clock observations, twenty-nine exact ELF controls and ten actual build
profiles passed. The retained prevalidation contains 73 source guards and
22 native/display CLI oracle tests. Eight independent Rust ABI tests also
passed under their separately recorded earlier boundary scope.

The additional real display CLI qualification contains 32 successful processes
across eight fixtures, both profiles and JSONL/Markdown output. It checks all
eighteen exported fields and index bytes, Unicode/length boundaries, optional
aliases, duplicates, fields of 17,829,889 bytes and a complete near-64-MiB
journal. All 600 union sources match the retained snapshot and staged Git
blobs. See [the complete audit display qualification](../../qualification/worker-audit-display-consumer-20261222/README.md).

Whole-Worker and whole-chain native completion, production activation and
package retirement remain false. The original eight-worker concurrency and
500 ms journal deadline remain unchanged.


## Complete audit index consumer — 2026-12-22

The selected ordinary Worker now builds the complete eight-map audit index
through HIA after the primary JSONL or Markdown file has finished writing.
The new WIG2 owner performs leaf grouping, global ordinal rebasing, key
comparison, merging and hit concatenation for up to the original 100,000
selected-row limit. Rust frames canonical rows and validates the complete
returned WIX1 structure. It retains the original first-task query, then
measures and emits the original pretty JSON through the native WIX1 owner
before the existing index file write.

The original 64-row leaf and WIX1 serializer remain byte-for-byte unchanged.
Two new HIA components expose global grouping and exact JSON measurement;
the existing wire serializer supplies the third newly linked object. The
selected path has no host grouping, sorting, merging or serialization
fallback. The default path, eighteen-field primary export, original generic
index helpers, query behavior and file-operation order remain available and
preserved by the strict source inverse.

The complete final qualification executed 407 default and 432 selected unit
tests, plus ten integration tests in each profile: 859 actual Rust test
executions. Both strict Clippy passes and formatting passed. All 38 exact
ELF refusal controls, the original 16 audit CLI processes and 104 clock
observations passed. Additional evidence contains 48 actual export processes
and 30 actual query processes, ten build-profile observations, 82 source
guards, 27 native/CLI oracle tests, ten independent Rust ABI tests and a
separate 100,000-row high-cardinality ABI test. All 620 union sources match
the captured snapshot and integrated Git blobs.

The original journal limits remain 64 MiB and 100,000 rows. Internal Worker
concurrency remains eight and the journal lock deadline remains 500 ms.
The full-domain native grouping scratch bound is 93,027,440 bytes; that is
scratch alone, not a process-memory or service-budget qualification. Whole
Worker/chain completion, production activation and package retirement remain
false. See [the complete audit index qualification](../../qualification/worker-audit-index-consumer-20261222/README.md).


## Complete eighteen-field audit JSONL consumer — 2026-12-22

The selected ordinary Worker now serializes each complete audit export row
through the HIA JSON-only measure and emit entries. The borrowed Rust boundary
frames all eighteen original fields, including all optional-presence bits and
full integer widths. HIA owns field order, JSON escaping, decimal formatting
and explicit nulls. Its result contains no newline: the existing JSON write
and separate newline write remain in their original order for every row.

The actual handler still finishes journal loading and row selection before
creating the output file, then serializes one row at a time. It retains the
previous native eight-map index phase after primary output completes. The
default serde expression, original tests, Markdown path, query behavior and
prior selected consumers remain preserved by the strict source inverse.
The selected JSONL path has no serde fallback or fixture-size cap.

The final v9 qualification executed 407 default and 436 selected unit tests,
plus ten integration tests in each profile: 863 actual Rust executions.
Both strict Clippy passes, formatting, 44 exact ELF refusals, the original
16 audit CLI processes and 104 clock observations passed. Additional evidence
contains 40 actual exports and 30 queries, ten build profiles, 90 source
guards, 16 native/CLI oracle tests, eleven standalone Rust ABI tests and
eighteen large-input native calls. All 634 union sources match the captured
snapshot and integrated Git blobs. The previous nineteen decision objects
and both clock objects remain unchanged.

Original journal limits remain 64 MiB and 100,000 rows. JSON expansion can
exceed the input size; the typed ABI evidence explicitly exercises output and
framed input above 64 MiB without claiming those oversized frames are accepted
journal files. Eight internal workers and the 500 ms journal-lock deadline
remain unchanged. Whole Worker/chain completion, production activation and
package retirement remain false. See [the complete audit JSONL qualification](../../qualification/worker-audit-jsonl-consumer-20261222/README.md).



## Complete audit provenance consumer — 2026-12-22

The selected ordinary Worker now projects the provider request ID, agent
protocol and compliance profile through the HIA provenance entry. The typed
boundary passes each complete optional UTF-8 string to the native owner.
Unicode trimming, invisible fillers, protocol aliases, character rules and
the original normalized length limits follow the actual main-module
functions. There is no host normalization fallback or fixture-length cap.

The converter retains its existing v2 short circuit for protocol and profile
projection and the original record-field position for provider request IDs.
Fingerprint inputs, fingerprint construction and reputation ordering stay in
their original positions. The prior native JSONL row serializer, eight-map
index and all historical audit tests remain preserved by the strict inverse.

The final v10 qualification executed 407 default and 440 selected unit tests,
plus ten integration tests in each profile: 867 actual Rust executions.
Both strict Clippy passes, formatting, 47 exact ELF refusals, the original
16 audit CLI processes and 104 clock observations passed. Additional evidence
contains 48 actual exports, 72 queries, ten build profiles, twelve standalone
Rust ABI tests and the original-main oracle comparison with 21,198 actual
Direct/Selfhost native calls. The complete 645-source union is bound to the
qualified snapshots and actual staged Git blobs.

The [qualification record](../../qualification/worker-audit-provenance-consumer-20261222/README.md)
contains the original reports, complete large fixtures, native and ordinary
ELF artifacts, and the sealed runtime history. Its 33 qualification and
diagnostic jobs retain 29 successful exits and four original failures.
This component evidence does not close the nine global migration gates;
whole Worker, whole chain, production activation and package retirement
remain unaccepted.


## Complete audit query JSON formatter — 2026-12-22

The selected ordinary Worker formats the complete audit-query result through
four HIA row/layout entries, assembling the entire string before the existing
single print. Validation, reads, lookup, normalization, fingerprint decisions
and I/O ordering remain unchanged. All eighteen export fields and three query
decorators are retained, with no host formatting fallback or new fixture cap.

The final v11 qualification passed 871 actual Rust executions, both strict
Clippy passes and formatting, 59 exact ELF refusals, 16 retained audit CLI
processes and 104 clock observations. Additional evidence records 96 query
successes, 40 exact refusals, ten profiles, sixteen standalone tests and
6,796 Direct/Selfhost calls. All 662 reviewed source inputs bind to qualified
snapshots and exact staged/committed blobs.

The [fixed qualification reports](../../qualification/worker-audit-query-consumer-20261222/README.md)
include the original final report, source/CLI/profile bindings and the explicit
failed-run recovery and allocation-unit correction. Complete raw archive
publication is deferred to a separate evidence commit; this commit does not
claim to include the raw streams. Original failures and external packaging
state changes remain preserved separately. Whole Worker, whole chain,
production activation and retirement remain unaccepted; all nine global
gates remain open.


## Audit-index validation through HIA - 2026-12-22

The selected ordinary Worker preserves the original audit-index validation
contract through HIA. Desktop v12 qualification passed 875 Rust executions,
both strict Clippy profiles and workspace formatting, 62 ELF refusals,
16 retained audit CLI calls and 104 clock observations. Additional actual CLI
passed 126 successes and 82 exact refusals; ten build profiles include eight
configuration refusals. All 672 reviewed source inputs bind exact Git blobs.

The [fixed reports](../../qualification/worker-audit-index-validation-consumer-20261222/README.md)
preserve actual desktop execution, two original failed runs, cache and
sparse-file formatting recovery, and final source/CLI/profile bindings.
Complete raw evidence is published separately. Whole Worker/chain completion,
production activation and retirement remain unaccepted; nine gates stay OPEN.


## Audit lookup through HIA - 2026-12-22

The selected ordinary Worker preserves the original audit lookup
contract through HIA. Desktop v13 qualification passed 879 Rust executions,
both strict Clippy profiles and workspace formatting, 65 ELF refusals,
16 retained audit CLI calls and 104 clock observations. Additional actual CLI
passed 306 successes and 130 exact refusals; ten build profiles include eight
configuration refusals. All 682 reviewed source inputs bind exact Git blobs.

The [fixed reports](../../qualification/worker-audit-lookup-consumer-20261222/README.md)
preserve actual desktop execution, isolated parent evidence, the original
lock-timeout failure and diagnostic setup failure, and final source/CLI/profile
bindings. The second full qualification used unchanged inputs and ten unchanged
executable images; the initial timeout cause remains undetermined.
Complete raw evidence is published separately. Whole Worker/chain completion,
production activation and retirement remain unaccepted; nine gates stay OPEN.


## Audit query-offsets through HIA - 2026-12-22

The selected ordinary Worker preserves the original audit query-offsets
contract through HIA. Desktop v14 qualification passed 883 Rust executions,
both strict Clippy profiles and workspace formatting, 68 ELF refusals,
16 retained audit CLI calls and 104 clock observations. Additional actual CLI
passed 306 successes and 130 exact refusals; ten build profiles include eight
configuration refusals. All 692 reviewed source inputs bind exact Git blobs.

The [fixed reports](../../qualification/worker-audit-query-offsets-consumer-20261222/README.md)
preserve actual desktop execution, isolated parent evidence, and final
source/CLI/profile bindings.
Complete raw evidence is published separately. Whole Worker/chain completion,
production activation and retirement remain unaccepted; nine gates stay OPEN.
