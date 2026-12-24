# Native canary event value

The private event-value emitter produces the canonical value nested in
the original policy's recorded canary event. Its 88-byte `UPEVNT01` input
contains an eight-byte magic, observed and recorded heights as LE64, and two
raw 32-byte native outputs: the observation body commitment and complete
signed receipt commitment. The heights must satisfy
`0 <= observed <= recorded <= 2^63 - 1`.

The event value's exact sorted keys are `observation`, `observed_at`,
`receipt`, and `recorded_at`; digests use lowercase hexadecimal and
heights are minimal decimal integers. Output requires 235 bytes and is a
length word (LE64) plus exact canonical JSON bytes. Unwritten output
and scratch remain unchanged. Status 100 is malformed shape, 102 is
insufficient capacity, and 111 is invalid height; refusals change no
loans.

The signed-record kernel's additional `UPRCPT01` mode takes the same
288-byte record/signature layout as `UPSIGR01` with different magic.
It serializes the complete original canonical `{"record":...,"signature":"..."}`
object from typed fields, then hashes the original
`TRNM-PON1\0 || LE16(29) || continuous-upgrade-receipt-v1 || LE32(length) ||
canonical_receipt` preimage. Output requires 901 bytes and contains length,
digest and canonical receipt, with the same scratch requirements as the
signing-record modes. The digest commits to signature bytes, whether valid
or invalid, and by itself creates no authorization.

Qualification uses actual native canary body, record signing digest,
strict signature, expected snapshot binding and disposition before feeding
the two native commitments to the event-value stage. It compares both
complete receipt and event-value bytes to genuine recorded original events,
including same/different observed and recorded heights, the height limit,
and signed events ending in conditional observation or in NoUpdate.
The original rejects an altered-signature receipt without recording an
event even though it has a well-defined canonical digest. None of these
kernels writes a ledger event, advances an attempt, reserves a replay
token, proves owner pin provenance, or confers adoption authority.

    python3 -B -m unittest -v hia.tests.test_upgrade_canary_event_value
