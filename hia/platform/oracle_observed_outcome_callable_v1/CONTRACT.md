# Oracle observed outcome scalar boundary

This optional Linux x86-64 boundary classifies the result of the existing Oracle
validation call. It does not perform another validation, read memory, retain state,
change the clock, sort sources, or construct the final report.

The exported function is `trnm_oracle_observed_outcome_v1`. Its four arguments and
return value are unsigned 64-bit words:

| Word | Meaning |
| --- | --- |
| 0 | Result tag: success is 0; the twenty retained Oracle error variants are 1 through 20 |
| 1 | ABI revision, exactly 1 |
| 2 | Reserved, exactly 0 |
| 3 | Reserved, exactly 0 |

Any other revision, reserved word or tag returns 100. Inputs are checked at full
64-bit width before dispatch. There are no pointers, callbacks, imports, heap
allocations or error payloads in this ABI.

The complete legal output set is 8, 257, 514, 772, 1024, 1026 and 1280. The low
four bits are respectively stale, quorum, drift and accepted increments, each
zero or one. The upper byte selects no error, stale, quorum, drift, the original
Rust error's display text, or rate. The Rust adapter validates the finite output
set and that success agrees with the original validation result.

The mapping preserves the original distinction between SnapshotHashMismatch,
which increments quorum and retains its original text, and InvalidPolicy, which
retains its original text without incrementing a rejection counter. No payload
is copied into HIA or reconstructed from a tag.

The producer binds the complete current components registry, migration registry,
checker, five exact Rust caller witnesses, fixture and compiler inputs. It
verifies the retained original report method, error enum, observation type and
source-cardinality helper. The archive remains a single, import-free self-hosted
object with an exact symbol table and complete machine-code identity.

A standalone scalar result is not ordinary Oracle qualification. The ordinary
consumer contract requires its full predecessor and every supported feature
combination. No whole-chain completion, production activation or retirement is
claimed.
