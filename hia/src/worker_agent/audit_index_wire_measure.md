# Native WIX1 measurement without writes

The audit_index_wire_measure.hepta component exposes the existing WIX1
serializer's complete validation/measurement pass. It adds no formatting
rules: original wx_index, map, key, UTF-8, quoting and decimal helpers
are explicitly imported from unchanged sources.

    f0(input: readbuf, output: mutbuf, scratch: mutbuf) -> u32
    trnm_worker_audit_index_wire_measure_hia_v1

## Contract

Input is the complete existing WIX1 frame, including the header, count,
all eight maps and exact end. Complete original validation precedes a
successful return. Output and scratch are unused and remain unchanged
in their entirety on success or refusal. Both may have zero length.

| Return | Meaning |
|---|---|
| Positive, at most 0xfffffffd | Exact original pretty-JSON byte length |
| 0xffffffff | Invalid WIX1 |
| 0xfffffffe | Input or measured output cannot fit the ABI range |

Empty WIX1 is 40 bytes and measures to 236 JSON bytes. Zero is never a
successful measurement.

Original validation requires nonempty UTF-8 keys in strict byte order,
nonempty strictly increasing hit lists with every ordinal below total
records, and each map's total hit count no greater than records. The
record count is at most 100,000 and trailing bytes are invalid. This does
not introduce global cross-key coverage checks into the original wire
serializer. WIG2 construction and the consumer's independent decoder
establish stronger complete-index coverage.

All original UTF-8 and JSON escaping behavior remains, including Unicode,
quotes, backslashes, short controls and NUL. The canonical WIG2 producer's
narrower printable-ASCII keys do not narrow the WIX1 measurement domain.

## Ordering and atomicity

The exporter retains grouped wire through its existing first-task query.
Only afterward does it measure, allocate exact JSON capacity, and call:

    trnm_worker_audit_index_wire_hia_v1

The unchanged emitter validates and measures again before writing. Its
return must equal the independent measure. Field order, indentation,
escaping and final brace without trailing LF match original pretty JSON.
There is no Rust serializer fallback.

## Verification

The test_worker_audit_index_wire_measure.py suite executes both native
backends. It checks empty output, Unicode/control escaping, exact original
emission, complete output/scratch preservation and all original late-map
malformation cases. WIG2 paired tests cover complete wire/JSON equality
across leaf and merge boundaries.

The separate worker_audit_index_wig2_large.py utility executes the actual
Selfhost ABI for all 100,000 maximum-width rows, including late-invalid
measurement and emission. It binds input, artifact, source and complete
loaded code identity, preserving all existing standard runner caps.
