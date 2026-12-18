# Streaming generation payment V41

V41 implements the original `NativeGenerationStoreV2::record_payment` decision
and journal update in HIA. The archive contains the coordinator and selects the
separately admitted V34 complete-journal fold. It borrows the original SQLite
connection, record banks and typed owner boundary through mechanical actions.

The coordinator reads the complete journal under `BEGIN IMMEDIATE`. An existing
payment replays without an owner call. An absent settlement produces the original
`GENERATION_SETTLEMENT_UNKNOWN` error before querying the owner. Otherwise HIA
constructs the exact 137-byte payment query from the retained task, record,
provider, settlement operation and whole obligation. Action 18 calls the owner.
HIA constructs the 354-byte Payment event from the typed 321-byte observation.
The original context, generation, payment fence and full amount/binding checks
retain their order in the admitted fold. The append, root, compare-and-swap,
first COMMIT observation and complete postcommit state comparison retain the
V32/V33 mechanics. Payment recording has no extra clock or deadline query.

## Native interface

`trnm_g41_payment_step` uses the six-argument borrowed-buffer ABI. Coordinate and
state buffers are each 1 MiB; the retained two sets of 23 record banks keep the
complete original service envelope. Its initial input is exactly 260 bytes:

| Offset | Field |
| --- | --- |
| 0 | GP41, version 1, three zero bytes |
| 8 | Original journal identity, 32 bytes |
| 40 | Original configuration, 100 bytes |
| 140 | Operation 7, little-endian u64 |
| 148 | Requested record ID, 32 bytes |
| 180 | Optional original recovery fence, 80 bytes |

Success is the original 72-byte record ID and acknowledged durable head. Failure
uses the original GE32 typed error and COMMIT phase. The owner action number is
local to this distinct GP41 protocol. The original stored event schema is unchanged.

## Qualification

`authoring/generate.py --check` verifies the structured source against the
immutable V32/V33 inputs. `build_static.py` requires the exact generated HIA,
composition, Core identity and all 105 functions. It produces one deterministic
archive with the public payment symbol and no SQLite implementation.

`qualify.py` compiles fresh Direct and explicitly pinned Selfhost objects,
independently reads the raw object, archive member and final ELF, then executes
40 SQLite scenarios for each backend. It checks complete journal rows and
metadata, owner queries and call counts, replay, typed errors, first COMMIT,
recovery fences, original error precedence, later owner generations and the
181-record bank crossing. It captures the actual loaded observer/readback
modules and semantic data files and refuses source changes during execution.
Byte-corruption readback controls use inert files.

`run_original.py` creates an external observer against the clean original
`a78f1e44e1818fa0cf75662ff65e0abb5bbcfb3c` checkout. The Rust observer calls the
actual public method; it contains no copied State or Event implementation.
It retains command logs, the actual compiled source dep-info, exact Rust identity,
original lockfile dependencies, every extracted package's comparison with its
locked crate archive, the executed binary, fixtures and output. Strict Clippy
runs on that external observer and all its targets. `compare_original.py` checks
the actual Rust results against both native case streams, including complete
persistent metadata and journal bytes. These reference fixtures perform no
signing, payment submission or live-chain operation.

The final comparison requires both qualification reports to have their successful
terminal status and literal JSON `true` execution, source-interval and capture
flags. The original report must also have passed strict Clippy and registry
validation and identify its compiled caller. Failed runs remain useful historical
observations, including executed Rust observations followed by a Clippy
failure; they cannot satisfy this final admission. Reader refusal controls run
with `python3 -B hia/tests/test_generation_payment_comparison_admission_v41.py -v`.

The 2026-12-18 executor replacement lost the earlier unpublished V41 source and
raw logs. This directory is a newly reconstructed version with fresh identities
and qualification. Earlier commit hashes and numeric summaries do not establish
execution of this source.

Native M12/Node payment-carrier integration, full current-consumer execution,
settlement preparation, payment reobservation, cross-target and performance
qualification, original Rust retirement and activation remain separate gates.
