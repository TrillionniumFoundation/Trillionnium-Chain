# M12 one-call linked Verified → Settlement → Payment candidate

A single native call starts at a projected **one-record** prepared,
dispatch-intent and bound-job state. It accepts the configuration's
first 96 bytes, prior anchor (176), exact selected record ID (32),
original Borsh statement (569), original funding obligation (LE u64),
Verified and Settlement lengths (LE u32 each), then exact Borsh
Verified, Settlement and Payment events. The prior owned operation
census is precisely the statement's provider operation. This is a
finite single-record projection, not the complete multi-record owner.

The verified reducer accepts the original statement binding and event.
The same native call uses its candidate flags and anchor to populate
the settlement reducer, then uses settlement's accepted flags, anchor,
record and exact operation to populate payment. The caller supplies
none of those later state values separately. The original statement
and funding fields remain fixed. Private native staging allocations
are released on refusal. Success publishes exactly 241 bytes: final
flags, anchor, record ID and settlement operation.

Status 101 means private framing, 102 output capacity and 103 allocation.
Other errors are the original stage's adapter status plus 1,000, 2,000
or 3,000. No partial output is published. The fixture executes the
exact retained Rust State::apply in sequence against the same prior
projection and checks both HIA backends. All verdict and payment
observations are synthetic typed values, not executed proofs or real
payments. The caller must supply a genuinely held initial state whose
record ID and statement were bound by Prepare. This component does not
establish that authority, advance a durable journal or qualify a live
owner or service budget.

An initial local smoke run failed native assembly admission because the
generated function reused SSA names across blocks. The corrected source
uses distinct names; the rejected attempt is not execution evidence.
The first locked fixture attempt also supplied a stale anchor to a case
intended to reach the settlement fence. The original reducer rightly
refused stale first; the case now uses a later anchor. A separate stale
fixture retains the precedence check.
