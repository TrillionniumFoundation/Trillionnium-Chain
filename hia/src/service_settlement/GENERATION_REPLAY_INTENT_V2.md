# M12 typed Intent replay

[`generation_replay_intent_v2.hepta`](generation_replay_intent_v2.hepta)
ports the `Event::Intent` branch of the retained
[`State::apply`](../../../trillionnium/crates/trnm-service-settlement/src/native_generation_budget_v2.rs).
It binds the candidate anchor to the projected configuration, checks
generation monotonicity or exact same-anchor retry, selects the record
by the event's exact ID, verifies the original clock and deadline,
and refuses an already latched, cancelled, failed, late or
operation-conflicting dispatch. It scans every operation key presented,
rather than accepting a caller-supplied membership bit.

The immutable private frame is one exact Intent Borsh event and the
following typed projection of an existing replay state. Fixed positions
are zero-based with the endpoint excluded.

| Bytes | Input |
| --- | --- |
| 0–249 | Exact Intent event, tag 1 with original ID, anchor and clock. |
| 249–345 | Network, parameters and genesis identifiers, 32 bytes each. |
| 345–522 | Prior-anchor presence (0/1), then 176 original Borsh bytes. Ignored when absent. |
| 522–555 | Record flags (presence, intent, job, verified, failure, cancel, settlement; bits 0–6), then 32-byte record key. |
| 555–611 | Record's 32-byte clock-domain identifier, then little-endian u64 winner, original deadline, and chain deadline. |
| 611–647 | 32-byte provider operation and little-endian u32 operation-key count (at most 4,096). |
| 647–end | Exactly that many 32-byte operation keys. |

Success returns updated flags, the accepted Borsh anchor, the operation
key, and the record ID, totaling 241 bytes. The matched fields are
candidate updates, not a stored result. The caller must supply a complete
projection from the same held owner state; the kernel cannot authenticate
the supplied record, anchor or operation keys. Receipt and publication
are outside this API. Scratch is not touched.

Refusal precedence follows the original checks: context (1), stale
anchor (2), missing record (3), clock-domain mismatch (4), original
deadline (5), dispatch fence (6). Private frame errors (101) and short
output (102) are distinct. No refusal publishes an output candidate.
The original in-memory reducer can update its temporary anchor before a
subsequent refusal; the original replay owner discards that failed
candidate, not a new durable anchor.

The locked Rust witness executes the exact retained `State::apply` source
on typed projected states. Both HIA backends also compose the strict
native Borsh codec into the reducer for two actual Prepare-to-Intent
journal paths, after the original owner wrote and cold-reopened those
journals. This is not a SQLite owner, a persistent reducer, or dispatch,
production, funding, or proof authority.

The first local compile attempt reached the SHA-bound Rust oracle but
failed HIA assembly admission (duplicate SSA names, then an omitted
import-effect declaration). Those attempts emitted no native comparison
and are not counted as successful execution.
