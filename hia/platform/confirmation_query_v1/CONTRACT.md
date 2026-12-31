# M14 confirmation query admission, v1

This primitive replaces only the initial batch-count and exact-pair uniqueness
decision in the existing legacy and permanent-account-growth Node confirmation
methods. It does not compute hashes, ancestry, timestamps, depth, work, state,
generation, finality or execution authority. Both existing owners and their
callbacks remain in Rust.

The input is a synchronous borrowed byte frame. Its first four bytes are CQB1;
the next four are zero; bytes 8 through 15 contain the query count as little-endian
u64. For counts 1 through 256, exactly count * 64 bytes follow: the 32 transaction
bytes and then the 32 included-block bytes per query. Outside that count domain
the canonical frame has exactly the 16-byte header. This lets HIA retain the
original count-before-duplicate decision without allocating an unbounded frame.

Output is one little-endian u64: 0 admits, 1 maps to CONFIRMATION_LIMIT, and 2
maps to DUPLICATE_QUERY. The native ABI returns zero after publishing this word;
0xffffffff rejects a malformed frame and 0xfffffffe rejects a short output
extent. Rejection writes nothing. Every input byte, every scratch byte and all
bytes outside the eight-byte output remain unchanged. No allocation, import,
syscall, callback, owner pointer or retained span is permitted.

A batch compares at most 32,640 pairs of 64 bytes, bounded by 2,088,960 byte-pair
comparisons. All offsets follow the verified count and exact input extent. Equal
transaction IDs in different blocks, and different transactions in one block,
remain distinct queries.

With neither native feature nor profile selected, Rust preserves the original
BTreeSet algorithm. The hia-confirmation-query-native feature and
TRNM_CONFIRMATION_QUERY_PROFILE=selfhost must be selected together; either one
alone is a build error. The source-bound archive supports only
x86_64-unknown-linux-gnu. An unknown profile, changed input, mismatched archive or
unsupported target is a build error. Native cfg and feature are mutually required
at Rust compilation. A selected ABI or result violation never falls back to Rust.

Qualification must exercise both real Node confirmation entries, retain the
original M14 batch/history/growth tests, compare the default and selected modes,
retain the actual Cargo ELF files before any later action, and verify the complete
linked native text and original source interval. Neither emission nor this local
development profile declares full-chain HIA completion or production activation.
