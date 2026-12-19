# Complete append with same-read diagnostic ownership

This additive version preserves the complete frozen append transaction and the
unchanged genuine HIA append policy. It selects the already-qualified v3 raw
reader image, using `read_locked` on the File that append already owns. It never
reopens the failed pathname and never parses the current journal as an Ack type.

The new sixth output parameter transfers an exclusive diagnostic owner only on
UTF-8 failure or a history JSON failure. The UTF-8 view covers the exact raw
read. The JSON view covers the exact failing `str::lines()` span: a CR directly
before LF is removed, and other leading/trailing whitespace is preserved.
Input-line JSON failures do not transfer a history owner.

The original File, lock and parent allocation finish their unchanged cleanup
before transfer. The token owns the original v3 mmap. A context is initialized
in its unused first-page header space while the token is still unpublished;
the header is then restored to read-only. All raw bytes and the original v3
header stay unchanged. An initialization/protection failure remains an explicit
native failure. No synthetic witness, second read or normalization substitutes
for the failed data.

The three diagnostic accessors borrow a live token. Context is 16 little-endian
u64 words, documented by the public header. Release performs the unchanged one
mapping release; a failed checked release retains the live token for retry.
Calling with copied, expired, arbitrary or aliased token pointers is outside
this trusted in-process ABI. The safe Rust boundary must enforce lifetimes and
exclusive ownership.

The new `.wja2_read_rx` and `.wja2_read_rw` sections contain the entire unchanged
49,152-byte reader/File RX image and its one 4,096-byte File cache. The policy
entry is renamed to `wja2_policy_hia`; its instructions and relocations remain
identical. The old component's files, objects and manifests are never updated.
The constructor is an explicit platform ISA boundary. Emitted object literals
are not represented as newly rewritten business HIA.

Qualification compares every retained ordinary append filesystem case with
the complete original Rust append body. New ordinary C11/C++17 consumers check
real UTF-8/JSON loans after the failed path has been replaced or unlinked,
independent concurrent loan lifetimes, explicit release, and subsequent calls.
There is no clock interception, process memory alteration or exploit test.

This component alone does not claim ordinary Worker selection, production
activation, full node migration, allocation/unwind equivalence or retirement.
