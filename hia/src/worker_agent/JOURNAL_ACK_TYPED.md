# Bounded Worker acknowledgement row

`journal_ack_typed.hepta` accepts one existing Worker ACK journal line of at
most 2,048 bytes. The entire valid UTF-8 JSON object must use the seven
literal original serializer keys in declaration order. The timestamp and
task ID are exact unsigned 64-bit decimal integers; the old Rust timestamp
type remains u128, so wider values stay with the original decoder. Status is
an opaque String. Commit, reveal, reason, and run are each explicitly null or
a decoded JSON string. Empty strings and null are distinct. No new schema
admission is inferred from a status or a receipt string.

The private result starts with ACK1 and two little-endian u64 integers.
Each of the five String/Option values is a 0/1 presence byte, a little-endian
u16 length and that many unchanged decoded UTF-8 bytes. Null has length zero.
Validation stages output in 2,200 bytes of private scratch. Invalid or
outside-profile values return 0xffffffff; input/scratch/output extent
refusals return 0xfffffffe. Input and public output stay unchanged on
refusal; scratch may have staged partial private work. The successful
public result preserves the unused tail.

The disposable original test owner takes the actual ordered WJF1 ranges,
constructs the same owned AckRecord from each admitted native result, and
collects the whole journal before any task matching or slot selection.
Anything outside this profile uses the original Serde decoder on the
complete raw line, including recognized duplicates, missing or reordered
fields, unknown fields, wide timestamps and original malformed JSON.
The six real fixed old journals, ordinary valid/invalid field profiles,
unchanged nonregular error, and atomic output controls run in the existing
Worker qualification. The independent Rust original decoder and all prior
framing/span/latch proofs remain active. This is not a production reader,
file-authority change, accepted status change or dispatch rule.
