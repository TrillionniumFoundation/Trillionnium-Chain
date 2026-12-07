# M12 native journal-row admission

The native kernel admits a row from a caller-held replay view. It verifies
the next contiguous sequence at or below the declared journal count and
recomputes the original event root over the same immutable loan before
checking the stored root. This precedes Borsh decoding and state application.

The private frame is journal identity (32), previous root (32), stored row
sequence (LE u64), previous replay sequence (LE u64), declared count
(LE u64), stored row root (32), then payload (0–16,384 bytes). The bounded
empty payload reproduces the pre-decoder hash step; it is not an admitted
Borsh event. Scratch requires 1,328 disjoint bytes. A successful 40-byte
output is the sequence and recomputed root. Refusals do not alter output:
1 means sequence, 2 stored root, 101 framing, 102 capacity and 103 internal.

The test checks real original SQLite rows after the locked original writer
cold-reopens two disposable journals, and then composes the accepted payload
with the native Borsh decoder. Altered fixture projections test refusal; they
are not original transaction outcomes. The kernel owns neither SQLite nor
the snapshot. It does not verify SQLite column types, the durable metadata
head after all rows, schema, completeness or independent checkpoint trust.
