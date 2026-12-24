# Streaming generation dispatch V40

V40 implements the original NativeGenerationStoreV2::begin decision in HIA.
The nondefault hia-generation-dispatch-native feature selects its synchronous
Rust carrier in M12 and Node. The caller's SQLite connection, original owner,
typed errors and recovery authority remain borrowed from the original system.

The HIA coordinator reads and folds the complete journal under BEGIN IMMEDIATE.
Cancellation, verification and failure select Done before the intent flag
selects Pending; neither replay calls the owner. A fresh dispatch checks the
original clock/deadline and funding row, compares the complete retained task pin,
calls the original durable claim, and applies the original Intent semantics.
Anchor/context and duplicate-operation checks retain their original position
after the claim. HIA constructs the exact 249-byte Borsh Intent event, its root,
the append and compare-and-swap, complete state comparison and postcommit read.

## Native interface

The trnm_g40_dispatch_step entry has the retained six-argument borrowed-buffer ABI.
Its first 260-byte input is:

| Offset | Value |
| --- | --- |
| 0 | GD40, version 1, three zero bytes |
| 8 | Original journal identity, 32 bytes |
| 40 | Original configuration, 100 bytes |
| 140 | Operation 1 as little-endian u64 |
| 148 | Requested record ID, 32 bytes |
| 180 | Optional original recovery fence, 80 bytes |

The 1 MiB coordinate and state buffers and two sets of 23 record banks retain
the V32/V34 full-state layout. Success at coordinate offset 4096 contains the
32-byte ID, 8-byte event count, 32-byte event root and 8-byte decision:
0 = New, 1 = Pending and 2 = Done. Failure retains the original GE32 error
domain, first error token, cleanup sequence and COMMIT phase.

Actions 16, 17 and 18 call the original clock, funding and claim respectively.
Action 20 projects original JSON values mechanically. Actions 32 and 34 use the
separately compiled checked V34 fold and actual record banks. Action 33 observes
only the acknowledged write transaction COMMIT. The carrier never implements
a second business predicate or an alternate state transition.

## Source and execution checks

The structured authoring input is mechanically translated into dispatch.hepta.
Frozen V32/V33 mechanics are hash checked before derivation.
The emitter checks exact generated source, registered component imports,
composed source, Core identity and all 116 functions; it normalizes only the
public symbol and constructs one deterministic static archive member.

Run authoring/generate.py with --check to verify derivation. The qualify.py
driver builds fresh Direct and pinned Selfhost dispatch and fold archives,
independently reads the raw object, normalized member and final ELF, and executes
40 SQLite scenarios. It compares complete observed outputs between both backends,
including all journal rows, callback order, errors and COMMIT observations.
No changed native binary is executed by the readback controls.

The qualifier captures the actually imported repository observer and readback
modules, including transitive imports, and their semantic JSON inputs. It checks
their canonical source paths and unchanged identities before observation and at
completion. A successful fresh report sets
`observer_and_readback_inputs_captured` and records `observation_input_sha256`.
Earlier reports remain scoped to their original captured input maps; this added
claim requires a fresh execution on the source snapshot that includes the check.

The Rust tests separately compare the feature-selected public method with the
retained original Rust method, including callback object identity, journal
state, storage failures and recovery checkpoints. Node's existing trusted
owner and Witness path remain in use.

This component does not activate the feature by default or retire an original
package. Settlement preparation, payment recording/reobservation, full Node
migration, arbitrary allocation/crash coverage, other machine targets and
whole-chain qualification remain separately tracked obligations.

## Current consumer CI

The separately versioned
[`generation-current-consumers-v40.yml`](../../../.github/workflows/generation-current-consumers-v40.yml)
route uses the exact V6 inputs and V40 producer graph. Its seven contexts are
current default, Direct and Selfhost verification, Direct and Selfhost dispatch,
and Direct and Selfhost verification plus dispatch. Every context builds and
executes the complete active M12 and Node library registries using the original
Cargo test profiles, preserves existing ignore declarations and reasons, and
runs strict Clippy for both packages and all their targets.

Verification archives pass the unchanged V39 source/Core authority and fresh
independent emission/readback. Dispatch archives must match a fresh same-run
Direct/Selfhost component qualification with complete observer input capture.
Both selected coordinator objects are independently checked in the actual M12
and Node test ELFs; combined contexts also preserve each individual registry.

The frozen V39 workflow, input readers, manifests and gates remain unchanged.
This route does not reuse a historical qualification or claim comparison with
the historical Rust libraries, original 59-case verification corpus or PQ
profile. It leaves ignored tests, all retained native objects, whole-chain
qualification and production activation unqualified.

After a context has passed all its gates, the runner retains its actual executed
ELFs, native archives and outputs, compiler dep-info, build-script logs and raw
command evidence before removing only that context's rebuildable Cargo target.
An incomplete context keeps its target and failure evidence. Python admission
controls alone do not set any native execution qualification flag.

The current route's libtest reader keeps the outer named registry separate from
inherited child-process output. An interrupted test line can receive a detached
status only while it is the unique pending named test; child failures, missing
named results and ambiguous statuses are refused. The original failed ai395
stdout is retained as a refusal fixture and is not relabelled as a passing run.
Before Cargo execution, every context checks its actual temporary path against
the retained Unix-socket suffix and performs a real bind/connect/accept round
trip. The workflow uses a short `/tmp/gc40-.../current` evidence path; all test
temporary files and both successful and failed observations remain inside the
evidence tree.
