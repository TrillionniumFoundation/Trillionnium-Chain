# M12 generation SQLite journal metadata and head gates

[generation_journal_boundary_v2.hepta](generation_journal_boundary_v2.hepta)
ports the journal ID, nullable-root, canonical configuration, and count checks
of retained [Generation V2 load](../../../trillionnium/crates/trnm-service-settlement/src/native_generation_budget_v2.rs),
then separately checks the replayed head against admitted metadata. It is the
unfenced (`expected=None`) value gate. It does not use a host-provided accept
flag, own a SQLite handle, authenticate metadata, replay rows, or publish a
stable external state. Values have to come from the current transaction.

Private metadata frame (308 bytes): tag 0, pinned journal identity (32), actual
journal-presence bit and bytes (1+32), canonical configuration (100), actual
configuration-presence bit and bytes (1+100), applied count (LE64), root-presence
bit and bytes (1+32). Presence represents SQL's exact known BLOB projection.
Count is already admitted as an unsigned integer, not raw SQLite type bytes.
Success copies count, root and journal (72 bytes) without authority.

Private head frame (81 bytes): tag 1, SQL expected then native replayed counts
(LE64 each), SQL expected then native replayed roots (32 each); success emits
the replayed count/root only. A stale or inconsistent replay refuses. Native
readback equality and V3 fencing still require the corresponding owner state.
Statuses 1–4 select original journal-ID, root-size, configuration/limit, and
head errors; 101/102 are private framing/capacity errors. No refusal writes the
output; scratch is unused.

The [locked test](../../tests/test_settlement_generation_journal_boundary_v2.py)
runs the exact retained load and SQL on two cold-reopened disposable databases
and isolated altered copies. Direct and Selfhost consume the corresponding
observed metadata and independently retained row heads. An initial assembly
refusal rejected names on zero-result copies; explicit resultless syntax fixed it.
