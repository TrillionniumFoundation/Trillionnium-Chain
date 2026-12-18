# Streaming settlement preparation V42

This component implements the original public `prepare_settlement` decision and
durable update in HIA. Its independent `GS42` frame and
`trnm_g42_settlement_step` machine entry leave the frozen V32/V33/V34 programs
unchanged. The retained V34 fold still decodes and admits the complete original
Settlement event. This producer is separate from M12/Node consumer acceptance.

## Preserved behavior

The coordinator begins the original immediate SQLite transaction, checks its
schema and identity, folds the complete journal, applies the recovery fence and
reads the selected record from its bank. An existing settlement compares the
entire exact wire and returns Pending or Done without owner callbacks. A new
settlement requires a verified, uncancelled, nonfailed record.

Clock, original deadline, receipt-only funding observation, typed task identity,
funding fields and the full retained pin are checked in original order. The
owner then checks the complete wire. HIA checks the returned source, subject,
beneficiary and whole obligation before the event's original anchor and
settlement fence. It constructs the ordinary Borsh event, uses the unchanged
fold, appends, compares and swaps the journal head, compares complete state,
observes the first successful COMMIT and performs the original fresh readback.

Empty and oversized wires retain the original callback and error ordering.
Context and stale-anchor errors retain priority over the final wire-size fence;
an invalid returned owner query precedes both. Wire limits remain the original
1 through 4,096 bytes for an admitted event.

## Private transport

The first borrowed frame has a 268-byte header followed by
`min(full_wire_length, 4096)` bytes. It includes the original journal identity,
100-byte configuration, operation 6, record identity, 80-byte recovery fence and
the full wire length as little-endian u64. The mechanical carrier must retain
the caller's complete original wire across the call. Action 18 requests the
569-byte statement and full wire length; the carrier checks this identity and
passes the complete retained wire to the original owner method. Its result is
the exact 137-byte typed payment query. The transport performs no settlement
predicate and invents no owner response.

The largest admitted event is 4,381 bytes. Its private buffer starts at offset
720,000, separate from the journal heads, success packet and error packet.
This avoids overlapping the smaller legacy event buffer with retained head
coordinates. The success result is 80 bytes: record, sequence/root, and the
original New/Pending/Done discriminant. The coordinate and fold-state buffers
are each one MiB; private-bank access uses the retained mechanical protocol.

## Actual native qualification

The 116-function program has been executed using both Direct and the pinned
Selfhost E3 compiler. The final producer run executes the same 80 scenarios and
18,785 actual machine calls per backend. Complete observations agree, including
all metadata columns, every journal row, callback order, typed errors, success
decisions and commit/readback order. The cases include the 4,096-byte boundary,
empty/oversized wire precedence, owner failures, pending/paid replay and the
181-record bank crossing.

Independent raw-object, archive and actual executed ELF readback and inert
corrupted-byte refusal pass. The producer binds 72 actual source inputs,
including the original M12 file read by schema-literal extraction, before the
relevant derivation and throughout emission/execution. The earlier first run is
retained separately; the complete second run adds this explicit input binding.

`qualify.py` writes fresh observations outside the checkout. `run_original.py`
compiles an external caller against the actual retained original Rust public
method; `compare_original.py` admits only completed original and native runs
with strict Clippy and source/registry/caller identity checks. Original Rust
comparison results are recorded separately from this producer qualification.
The actual original a78f public-method run matches all 80 cases on both native
backends, including 12 New, two Pending, one Done and 65 refused outcomes.
Its owner receives and checks the complete wire through the 8,192-byte case.
Twenty original Git source files and 60 actually compiled registry packages
are bound; all 76 resolved packages match the original lockfile. Strict Clippy
passes. Nine mutations of real observations are refused, and the first
disk-full build failure remains retained separately from the successful rerun.

M12/Node carrier integration, all current feature combinations, full physical
COMMIT uncertainty cases, cross-target execution, performance acceptance,
default activation and original Rust retirement remain separate obligations.
The component does not sign, submit, include or pay a transaction.
