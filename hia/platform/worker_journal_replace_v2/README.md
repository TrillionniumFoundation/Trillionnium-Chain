# Whole journal replacement with an owned UTF-8 failure

This additive version retains the complete [v1 replacement](../worker_journal_replace/README.md)
sequence: validate and encode `MessageIngressRecord`, acquire the snapshot
sidecar lock, read the current raw bytes, compute and compare SHA-256, perform
the original atomic writer, and clean up. Encoding capacity failures precede
filesystem effects. A valid UTF-8 current file need not contain valid JSON.
Whitespace and CRLF remain part of the compared raw digest. A write error after
rename retains the replacement and never rolls it back.

The only current-reader substitution is the exact raw-reader image from
[ingress snapshot v3](../worker_journal_ingress_snapshot_v3/README.md). The typed
snapshot entry is never called. The raw reader closes its actual File and keeps
its genuine failed UTF-8 mmap immutable. After lock and encoding cleanup, exact
status `6 << 32` transfers that allocation through the seventh output argument.
All other valid calls leave that output null.

`worker_journal_replace_v2.h` declares the new ABI. The diagnostic remains 80
bytes with magic `0x00324c50524a5754`; its existing stage and UTF-8 scalar offsets
are retained. On UTF-8 failure, `current_raw_bytes` also records the authentic
failed allocation length. The view and 48-byte context accessors borrow the
live token. Release uses the unchanged raw-reader release implementation; a
failed release preserves the token for retry. No failure path reopens the name,
decodes current JSON, fabricates a UTF-8 error, or substitutes a copied byte loan.

`compose_adapter.py` checks the exact frozen v1 assembly before applying the
reviewed ownership splice. `frozen_v1.json` admits all predecessor module files
and its unchanged test wrapper. The build freshly executes the old components,
the existing v3 raw constructor, and the new HIA owner constructor with exact
output and refusal checks. Assembled references are comparators; the consumed
owner bytes are recovered from the actual HIA execution. Encoder, digest and
writer objects are copied from fresh v1 construction and verified unchanged.

Run the retained functional, capacity, framing and side-effect comparisons with:

```sh
python3 -B -m hia.platform.worker_journal_replace_v2.qualify --output /tmp/replace-v2-evidence
```

The fresh locked Rust comparator uses unchanged original declarations. Only the
two version fields in the ordinary 96-byte response are normalized for the old
assertions; all raw output and that explicit normalization remain retained.
Four ordinary C11/C++17 consumers also exercise two independent live UTF-8
failure tokens, lock release, preserved input bytes, path replacement after
return, immutable same-read views, and release in reverse order.

The selected compiler, its SHA-256, the pinned toolchain and C locale are required.
Whole-Worker selection and its concrete Rust error behavior require the separate
consumer gate. This component does not activate production, retire Rust, establish
allocator/unwind equivalence, or close historical mutation/injection gates.
