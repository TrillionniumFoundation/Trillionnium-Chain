# Thin static Log-v2 extension

`build(output)` returns `owner.a` and the complete `static-owner.json`. The
archive contains the two actual new Log objects, with all member bytes read
back and repeated deterministic archive construction. It owns three public
entries and the private HIA encoder. Its one unresolved native reference is
`trnm_worker_journal_append_v2`; the complete Ack-v2 capsule must supply it.

The build also retains the independently constructed shared Ack capsule under
`native/shared-ack`, with its exact manifest, archive, six member objects and
source capture. No Ack object is copied into the thin Log archive. The empty
augmenting linker fragment gives this extension no additional native storage.
`file_caches` and `mutable_native_storage_bytes` count only this extension and
are zero. The one shared Ack cache remains 4,096 bytes.

The inherited borrowed-frame alias checks protect the original 96-byte result.
The additional owner-output slot follows the explicit separate-allocation
requirement in the new header and is initialized to null before frame admission.
No dynamic alias admission for that extra slot is claimed.

`inspect_consumer(binary, directory, expected_needed=..., expected_runpaths=...)`
checks both complete Log instruction streams, recomputes every actual native
relocation, requires a direct reference to the source-bound append-v2 symbol,
and runs the complete shared Ack inspector on the same final ELF. Full
file-backed PT_LOAD bounds, RX/RW separation, native ownership non-overlap,
exact imported libraries, eager binding and non-executable stack are checked.

Qualification compares the actual fresh two-object package with the complete
original Rust Log transaction evidence. Four ordinary C/C++ consumers link the
one shared Ack archive and the five retained Worker peers. Every peer inspector
checks each same final executable; mixed Ack/Event/Progress operations retain
independent authentic failure owners after pathname replacement and unlinking.
The complete seven-owner and preserved frozen old Ack partial links are also
checked from actual object/global/import rosters. Whole Worker selection and
production activation remain false until their separate acceptance.
