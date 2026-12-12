# Native canary observation prerequisites

The private kernel compares the candidate and canary window with a supplied
frozen snapshot, applies the original ordered height and measurement checks,
and searches a supplied prior operation list for exact replay. It reports
separate parent-match, consumer-separation, and measured-benefit bits. It
never consumes an operation or changes the attempt.

The `UPCAN001` packet starts with the eight-byte tag followed by nine
little-endian 64-bit fields, in order:

1. Completed evaluation height, canary deadline, recording height, observation height.
2. Use count, safety failure count, signed gain numerator, positive gain denominator.
3. Number of operation digests (0 through 1,024).

Nine raw 32-byte digests follow in order: frozen/observed candidate,
frozen/observed canary window, producer/consumer control, frozen/current
parent, and current operation. The exact extent is 368 + 32 times the
operation count. Earlier operation digests follow the fixed prefix,
including operations recorded in previous attempts. The caller is responsible
for supplying the real, complete durable history and authenticated snapshot;
absence from the supplied vector is not proof of freshness.

Heights satisfy evaluation < observation <= recording <= deadline and the
original signed-63-bit height maximum. Counts may not exceed 1,000,000.
Net gain must be a reduced rational with numerator within ±1,000,000,000
and denominator in 1–1,000,000,000. Zero is accepted only as 0/1.
A successful structural check writes a single byte: bit 0 for matching
parents, bit 1 for separate controls, and bit 2 for nonzero uses, positive
gain, and zero safety failures. The output suffix, input, and scratch never
change. Refusals are 100 (tag/extent), 102 (output capacity), 104 (time),
105 (candidate/window), 106 (measurement domain), 107 (unreduced gain),
and 108 (operation replay); none changes the output.

The differential exercises the real pinned formal policy callable with an
inert signing key; includes stale parent, zero and negative gain, time
boundaries, historical replay, and a receipt with an unqualified condition
despite all three favorable native bits. Additional native-only vectors
exercise fixed-width representation and loan boundaries. There is no
receipt validation, real-use attestation, durable replay reservation,
proposal, adoption, reward, or production authority at this boundary.

    python3 -B -m unittest -v hia.tests.test_upgrade_canary_prerequisite

## Private disposition comparison

The separate `UPCDSP01` mode retains all observation and prior-operation
fields and appends the untouched 288-byte `UPSIGR01` signed receipt after the
declared operation list. It reruns the canary observation time, frozen
identity, rational-domain and supplied replay checks before computing a
disposition. The signed frame is structurally tagged and its four condition
codes and reserved bytes are validated. It does not accept a caller boolean
claiming that the receipt is qualified. With structurally valid inputs the
one-byte result is, in the original priority order:

1. Stale parent.
2. Unqualified owner conditions or producer and consumer share control.
3. No measured benefit or a safety failure.
4. Conditional canary observation.

Malformed signed condition bytes return 112 and leave both loans unchanged.
The original `UPCAN001` prerequisite format and its three bits are unchanged.

The fixture consumes a disposition only after the actual native body and
signing bytes, strict Ed25519, and receipt-binding check agree for the same
signed frame. An invalid signature never becomes a successful disposition,
even on a stale parent. Prior-operation replay and malformed observation
identity/time retain their original ordering before a signature error. The
classifier alone does not authenticate the receipt or its relation to the
observation. Neither path admits an owner receipt, consumes a replay token,
writes an event, changes status, or approves adoption or rewards.

    python3 -B -m unittest -v hia.tests.test_upgrade_canary_disposition
