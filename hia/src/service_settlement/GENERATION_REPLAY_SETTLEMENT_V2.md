# M12 typed Settlement replay

[`generation_replay_settlement_v2.hepta`](generation_replay_settlement_v2.hepta)
ports the `Event::Settlement` branch of the original
[`State::apply`](../../../trillionnium/crates/trnm-service-settlement/src/native_generation_budget_v2.rs).
The original configuration, anchor, record, clock, and original deadline
checks precede the settlement fence. That fence requires a prior verdict,
no cancellation, failure or existing settlement, an unused event operation,
an unexpired chain deadline, and between 1 and 4,096 opaque wire bytes.
It does not require a separate dispatch-intent or job flag in this arm.
The operation census covers the shared operation map, not merely keys
from settlement events.

The immutable input frame is:

| Bytes (exclusive end) | Input |
| --- | --- |
| 0–96 | Projected network, parameters and genesis identifiers. |
| 96–273 | Prior-anchor presence (0/1), then 176 original Borsh bytes. |
| 273–306 | Selected record flags, then 32-byte key. Flags are present, intent, job, verified, failure, cancel, settlement (bits 0–6). |
| 306–875 | Exact original 569-byte Borsh statement of the selected record. |
| 875–event end | Exact Borsh Settlement event, at most 16,384 bytes. Its LE u32 wire count is at 1156; wire begins at 1160. |
| Event end–frame end | LE u32 operation-key count (at most 4,096), followed by that many 32-byte keys. |

Success returns the updated flags, 176-byte accepted Borsh anchor, event
operation, selected record ID, and same-loan wire offset and length
(two LE u32s). The result occupies 249 bytes. The kernel scans the
complete candidate census before admitting any operation and preserves
scratch and output suffixes. No output is published on refusal. The
statuses are private frame (101), output capacity (102), native context
(1), stale anchor (2), missing record (3), wrong clock domain (4),
original deadline (5), and settlement fence (6). A correctly encoded
empty wire, or one over the business limit but within the journal
payload cap, is an original settlement-fence refusal, not bad Borsh.

The locked Rust witness executes the verbatim retained `State::apply`
against projected states, and both HIA emitters also use same-loan
Settlement bytes from the native Borsh codec. Fixtures do not establish
the wire's validity, provider identity, signed authority or inclusion.
The existing owner must produce the projection and a complete census.
The kernel does not sign or send transactions, observe payment,
persist changes, or establish durable journal ownership.
