# Atomic raw Release Finality V2 committee admission

One linked native HIA entry takes immutable raw committee JSON. It runs pure
canonical projection, strict roster point and ordering checks, and the
original quorum and committee identity derivation in fixed order. The
intermediate typed frames are owned and read only within the same native
call. No host-provided intermediate verdicts, pointers or typed frames are
used. All temporary heap buffers are released on success or refusal.

This is a bounded committee admission component, not a committee trust
source, a raw release-bundle reader, a certificate verifier, or activation
authority. The caller supplies an independently trusted committee, and
retains responsibility for anchoring the resulting identity.

Caller scratch requires 140800 bytes and may be modified within that
prefix. The output is at least 32 bytes: on success the first 32 bytes are
the immutable-format committee hash, and the suffix is unchanged. Every
refusal preserves all output. Status 1 is an original-ineligible raw
projection or local syntax refusal; 2 is capacity; 3 is allocation refusal;
4 is inconsistent private projection extent; 16 and 17 retain typed
Integer and Committee refusals. Private syntax and capacity status classes
are not a full reproduction of the original malformed error ordering.

The differential compares one native call against the original unchanged
Rust reader's committee admission and identity on both pinned emitters.
