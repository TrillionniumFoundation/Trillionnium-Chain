# Actual journal checkpoint reader, V22

This independent native component reads a real SQLite generation journal and
returns its complete original recovery checkpoint. It is the physical reader
needed before a mutation, after every mutation outcome, and after Witness CAS.
The standalone checkpoint image exports only this reader. The remaining V22
owned mutation interface in `api.h` is a separate integration task and is not
certified by the checkpoint gate.

The input is the unchanged V11 GCN1 frame: journal32, configuration100, a reserved
zero32, path length, independently configured recovery context64, and the exact
path. No historical snapshot, expected recovery checkpoint, oracle answer,
Witness response, or caller-selected acceptance decision is accepted as input.
Success publishes sequenceBE8 plus root64; every failure preserves the entire
caller output. `checkpoint.h` defines the synchronous ABI.

## Real native execution

The new carrier calls the unchanged V11 HIA continuation through initialization,
snapshot request, complete read-only physical snapshot, and full event replay.
It stops at that continuation's request for authenticated Current. It never
supplies a synthetic Current response. A separate HIA publication gate verifies
the exact continuation phase, requested action, output extent, quarantine word,
positive checkpoint and bound context before copying all 72 checkpoint bytes.

The physical snapshot transport retains the frozen V11 instructions apart from
local symbol names. It creates a real provider, admits only the original
read-only physical opcodes 2, 3, 5, 7, 8, 9 and 15, and preserves the 196640-call
limit. It uses the actual leaf completion and provider reset/free results.
Publication follows provider cleanup and erasure of the 1266496-byte arena.
An unexpected zero terminal result cannot publish an uninitialized checkpoint.

Both carrier and checkpoint gate are emitted through actual Direct or pinned
Selfhost HIA execution. The assembler object is an independent comparison only.
The final image has four HIA/native objects and three unchanged provider objects;
complete linked text, relocations and provider boundaries are checked. The
builder binds nine predecessor source identities without modifying them.

Optional audit events 60 and 61 expose the real closed snapshot and resulting
checkpoint respectively, with the frozen 65536-byte V11 continuation state.
They are read-only synchronous borrows and supply no decision or result.

## Independent checkpoint qualification

`checkpoint_qualify.py --original-root ... --output ...` builds fresh native
images for both backends and a fresh locked/offline original settlement library
from the genuine original44741f8 checkout. The small Rust oracle calls the
original public `NativeGenerationStoreV2::recovery_checkpoint_v3` directly.
Neither the original crate nor its source guards are patched.

The input corpus retains original prepare/cancel event bytes, without storing
their recovery checkpoint answers. A test-only SQLite materializer applies
empty, prepared, multiple-record and cancelled histories to the same actual
database path. These fixture writes are not a native mutation implementation.
The reader must observe every later physical history, and must refuse separate
head/root inconsistencies while preserving output. Every native observation
finishes before the first original oracle call; the oracle uses independently
materialized databases and receives no native image or result.

The required census is 12 native reads: eight valid checkpoints, four invalid
history refusals, and six observed changes of a live database's history. Six
separate original calls compare all checkpoint bytes or refusal outcomes. Raw
snapshots, HIA states, command streams, actual DB identities and both source
intervals remain in the evidence directory. `test_generation_checkpoint_v22.py`
requires the real original checkout and toolchain; missing inputs fail.

This component performs no authentication, journal initialization, durable
successor creation, external CAS or live effect authorization. Full error-domain
equivalence, the complete mutation coordinator, Node activation and whole-chain
retirement remain outside this checkpoint result.
