# Canonical raw committee JSON projection

This bounded HIA parser requires the exact six-field Release Finality V2
committee JSON form: sorted fixed field order, exact punctuation, canonical
unsigned decimal below 2^63, lowercase fixed-width hex, 1–32 keys, and the
original schema string. There is no normalization. The native key-validation
and identity stages still check curve points, order, and quorum predicates.
A parsed committee is not necessarily admitted or trusted.

The input is raw bytes. Scratch is 1088 bytes (only the prefix is mutable).
Success publishes an eight-byte little-endian typed-frame length followed by
the RLFI0001 frame, preserving the output suffix. Status 1 is a local syntax
or projection refusal, not an original JSON error classification. Status 2
is capacity refusal. All refusals leave output unchanged. Input stays immutable.

Tests feed the actual native parser output to the actual native key checker
and committee identity kernel. The signed fixture's committee identity and
targeted malformed inputs are compared with the original Rust entry on
both pinned native backends. This is not a raw bundle/context JSON parser,
an authority owner, or a release activation path.
