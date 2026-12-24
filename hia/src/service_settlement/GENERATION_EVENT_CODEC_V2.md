# M12 generation journal event decoder

[`generation_event_codec_v2.hepta`](generation_event_codec_v2.hepta)
checks the exact Borsh layouts of all eight private `Event` variants in
[the retained generation store](../../../trillionnium/crates/trnm-service-settlement/src/native_generation_budget_v2.rs).
It checks enum discriminants and option tags, exact byte extents, and
strict UTF-8 for Borsh strings. It does not mistake opaque settlement
wire bytes for UTF-8. The original 16,384-byte journal payload cap bounds
the private immutable input.

The call accepts at least 1,264 bytes of disjoint scratch and 49 bytes of
disjoint output. On success the result contains:

| Bytes | Meaning |
| --- | --- |
| 0 | Original event tag: Prepare, Intent, BindJob, Verified, Failure, Cancel, Settlement, Payment (0–7). |
| 1–32 | Record ID. Prepare computes the original SHA-256 `GenerationStatementV2::id` from exact Borsh statement bytes; all other arms copy the event's explicit ID. |
| 33–40 | First variable field's offset and length, as two little-endian u32 integers. BindJob: job ID; Verified: profile ID; Settlement: exact wire. |
| 41–48 | Second variable field's offset and length as above (Verified SDK string only). |

An absent span is (0, 0), distinct from a present empty field. An offset
always refers to the same input loan and excludes the four-byte length
prefix. Status 101 rejects malformed framing or Borsh data; 102 means
insufficient private output or scratch; 103 is internal hash refusal.
Failure does not publish output. Success preserves the input, output tail
and scratch beyond the stated extent. Only Prepare uses scratch.

The locked Rust witness instantiates the original private `Event` and
`NativeTaskPinV2` source declarations verbatim and uses the retained
crate's linked public field types, Borsh implementation and statement ID
method. It decodes and re-encodes fixtures for every Borsh arm, including
exact Prepare, Intent and BindJob payloads recovered from two committed,
cold-reopened disposable original SQLite journals. Synthetic fixtures
qualify syntax, not business validity. The decoder does not advance a
replay state, establish funding, trust owners, verify proof or payment,
check journal freshness, or grant live processing authority.

The first local qualification attempt stopped before native comparison:
standalone Rust lacked `CARGO_MANIFEST_DIR` for Borsh's derive resolver.
The adapter now binds it to the locked original Settlement manifest; the
failed harness attempt is not an execution observation.
