# Selected bounded RequestStatus lexical value (M00)

`hia-request-status-native` with explicit `TRNM_REQUEST_STATUS_PROFILE=selfhost`
selects a source-bound native Linux x86-64 value leaf. The feature alone is
inactive; ordinary defaults remain Rust. The sole selected operation is
`RequestStatus::parse` for Rust UTF-8 strings of at most 4096 input bytes.
Longer inputs are intentionally outside this bounded native domain and run
the original unbounded Rust parser before any native attempt. Native refusal,
unexpected wire bytes, geometry, output, or canary change is a contract
failure, never a fallback to Rust.

The unchanged HIA `request_status.hepta` RQS1 op0 produces RQSR0001.
The typed host admits only a complete positive state or exact UnknownState
detail/display/stable code. Disjoint borrowed spans, exact input and scratch
retention, output geometry, canonical state tags and typed flag checks remain
mandatory. No queue, owner, assignment, transition, persistence or network
authority is transferred. The original Rust `transition` /
`can_transition_to` / `is_terminal` remain unchanged; Worker callers continue
to apply their original state-transition and assignment checks. No Worker or
Node feature forwarding is added.

The producer re-emits the exact pinned compiler object, namespaces its
single export, checks the deterministic archive and complete source interval.
The static archive is selected only on `x86_64-unknown-linux-gnu`.
Unsupported target, invalid profile, missing feature or changed source/archive
must fail closed. This is experimental value parity, not production or
cross-target qualification.
