# Private cutover arithmetic and agreement pin

This private leaf checks arithmetic and byte commitment of supplied values.
The original Rust verifier obtains its signed total and signer set only after
external signature verification. Neither input is trusted here, and status
zero does not mean a signature was verified, a quorum was authorized, an
agreement was issued, or a node may activate.

Input is NCAP0001, the projection plan/root/genesis identities (32 bytes
each), big-endian u64 signed and required weights, a 32-byte signer-set
digest, and the 32-byte expected pin. Shape and nonzero projection/weight
checks (100) precede an unsigned comparison (106 when insufficient), before
scratch capacity (102), then exact digest binding (107 when unequal).
The signed total is nonzero because the original accepts only a nonempty set
of positive verified weights. The supplied signer digest has no additional
structural restriction. The exact transcript is the original length-framed
trnm.migration.cutover-agreement.v0 domain and all six values, not the
public agreement-record canonical domain. Scratch needs 1448 bytes; no
output is written, and the scratch tail remains unchanged.

The differential exercises the actual original verifier with a test-only
weight callback and includes its complete returned commitment, wrong pins,
domain separation, unsigned boundaries and error precedence.
