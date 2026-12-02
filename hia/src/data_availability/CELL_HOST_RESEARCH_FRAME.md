# Private CHB1 outgoing research frame

This pure native fixture assembles the old big-endian u32 extent and the
complete compact outgoing JSON from immutable typed observations of the
same original authenticated held bundle. It does not compute a deadline,
authenticate the descriptor, open or choose files, transmit records or
run the receiver. AF_UNIX and SCM_RIGHTS are untouched. The descriptor
and digest are retained original CHB1 inputs, not a new verifier.

The HOF1 private frame has u8 row count, u8 worker index, u16 LE descriptor
extent, u32 LE execution extent, u64 LE deadline, 64-byte descriptor digest,
and exact descriptor and execution spans. Rows then carry u8 scope (model 0,
environment 1), u8 original role, u8 ASCII name extent, u64 LE byte count,
32-byte SHA-256, 64-byte SHA-512, and the name bytes. The unchanged original
typed serde conversion owns the execution subobject. Native code checks
it is one compact canonical lexical JSON object of at most 65,536 bytes.
This is no semantic validation of the old execution profile. The admitted
row subset has 2–64 entries and both scopes in original model-before-
environment order; the worker is a declared environment Configuration.
Names are already admitted by the original typed roster; the native
ASCII guard only protects exact literal encoding and is not a substitute
for original path, ordering, authority or seal policy.

Rust freezes the exact original pre-I/O calculation through
`frame.extend(header)`, capturing typed fields at the same original
verified loop iteration while the real four sealed files remain held.
The original implementation is unchanged. Local qualification compares
each byte on both stocks with real original source-derived output. No
claim of native output going over a socket follows from the pure test.

The private scratch holds the candidate complete frame. Hard framing caps,
integer widths and exact row literals give a 104,681-byte upper bound
including the four-byte length; the old 131,072-byte JSON cap is still
checked before publishing. Output is untouched on refusal and after the
successful extent; scratch can change. 0xfffffffe is unsupported private
framing or canonical form, 0xfffffffd is insufficient output or cap. A
capped private fixture is not an alternate production serializer.
