# Original sealed multi-block native digest substitution

The unchanged frozen verifier reads one generated, actually sealed
Linux NOEXEC 131,073-byte descriptor. The fixture writes the file in
separate ≤64 KiB blocks and never stores the whole input in a memory
buffer. Both the unchanged Rust verifier and the native-delegating
sibling receive the same held object. Physical EOF, file identity,
extent, mode, seals and the original shared offset are checked.

The reusable native SHA256 keeps its existing admitted 1224-byte state.
The bounded native SHA512 adds a 24-byte position record beyond its
existing 131232-byte arena and feeds the exact payload content domain
and big-endian extent once. Init has tag 0 and u64le total (1–196608).
Updates have tag 1, u64le exact position and a positive block of at
most 64 KiB. Tag 2 may finalize only at the total, and then closes
that context. A wrong update order, premature or repeated finalize
returns no digest. The fixture checks actual stock state progression as
well as both whole original algorithm results.

Only the existing private digest delegate rotates those native states
between the verifier's original positional reads. It does not reread,
retain or materialize the full original bytes. Each backend observes
65536, 65536, 1 and unchanged original acceptance; a second run cancels
after the first stock update through the original post-read checkpoint,
which reaps the child without a final digest. The original Rust verifier
body and production routes are unchanged. One locked original build
continues to cover every existing mandatory seal case.
