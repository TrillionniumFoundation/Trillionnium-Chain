# Release Finality V2 raw context and statement leaves

[release_finality_subject_json.hepta](release_finality_subject_json.hepta)
projects the exact supported canonical context and statement objects of the
[original finality reader](../../../trillionnium/crates/trnm-pon-node/src/release_finality.rs).
It consumes field names in canonical sorted order, canonical unsigned decimal,
lowercase 32-byte digest encodings, and the exact profile or null option. It
does not normalize, accept arbitrary JSON, or produce an outside authority
claim. Original generic JSON error categories are deliberately collapsed into
a private syntax refusal. Context pins, the relation between retention and
context height, signatures and complete outer certificate intake remain
independent gates.

The input is a private one-byte mode (0 context / 1 statement) followed by the
unmodified raw object bytes (maximum 768). Each output starts with a single
profile or optional-committee flag, followed by the exact context/statement
region of the [typed binding ABI](RELEASE_FINALITY_BINDINGS.md), 145 or 201
bytes total. Both output and scratch need that mode's size. Successful output
is independent of scratch's initial contents. Unused output is preserved.
Malformed input (101) and short capacity (102) preserve all output; syntax
checking may have written some private scratch bytes.

The [locked differential](../../tests/test_release_finality_subject_json.py)
uses the unchanged retained canonical load, shape, hash and integer readers;
it verifies accept/refuse and exact native field output on both pinned HIA
backends. The genuine retained context and statement are piped into the
native binding kernel to produce the real context ID, without host preaccept.
An initial duplicate SSA label was caught and corrected before qualification.
