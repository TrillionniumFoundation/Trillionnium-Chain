# Private weighted cutover signer fold

The HIA leaf reproduces the weighted signer-set commitment in the original
verify_cutover_agreement_v0. It receives supplied signer IDs and weights,
not authenticated attestations. It cannot verify a signature, issue an
agreement, decide quorum, install state, or activate a node.

The private input is NCFS0001, a little-endian u64 count, and exactly that
many 40-byte records (32-byte signer ID and big-endian u64 weight). IDs
must be nonzero and strictly byte-ordered, weights nonzero, and count
1–1024. The original public verifier sorts before computing the same fold.
Success writes the little-endian u64 total and the 32-byte SHA-256 of the
raw original domain trnm.migration.cutover-signers.v0 followed by those
record bytes. Accumulation overflow (108), malformed/noncanonical input
(100), insufficient loans (102), or hash fault (103) publishes no bytes.

The differential compares real Direct and Selfhost output to the actual
locked Rust verifier with a disposable callback supplying test weights
only. It covers the 1024/1025 boundary, strict order and duplicate
controls, unsigned extrema, unambiguous byte order, and output canaries.
