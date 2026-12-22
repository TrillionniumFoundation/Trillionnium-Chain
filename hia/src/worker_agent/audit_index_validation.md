# Complete ordinary audit-index validation

## Ownership and original behavior

The native entry in `audit_index_validation.hepta` owns the semantic decision
made by the ordinary Worker's `validate_audit_export_index` function. The
consumer remains the existing `handle_query_audit` call. Parsing, artifact
limits, filter normalization, lookup, construction of query records and the
final printing operation keep their existing order and owners.

The original function is preserved under its explicit original name for the
default configuration and paired tests. Its complete body, after restoring the
original declaration, is 1442 bytes with SHA256
`87f4c67ba745d9a13509ecd42982da1a43aaf05c65a07af878f5e6aefb54a8c3`.
The original `AuditExportIndex` declaration is 659 bytes with SHA256
`63e1b95c5dc3d6dfcb51541f214616c4388da954a9c21d114eef018769e4c954`.

The original type has a `u8` version, `usize` total and eight
`BTreeMap<String, Vec<usize>>` values. The pinned x86-64 target gives every
total, vector element and physical extent the complete unsigned 64-bit domain.
A map key may be empty or contain arbitrary valid UTF-8, NUL, LF, punctuation
and other controls. Empty vectors, repeated offsets, decreasing offsets and
incomplete coverage are allowed. Validation does not compare key contents to
exported records, recognize selected statuses, parse task IDs, trim text or
interpret opaque provenance labels.

No fingerprint construction or cryptographic library is changed.

## Native entry and WIV1 transport

The public native symbol is
`trnm_worker_audit_index_validate_hia_v1`. Its private Core entry is

```text
f0(input: readbuf, output: mutbuf, scratch: mutbuf) -> u32
```

The native C ABI has the usual six arguments: a pointer and physical length
for each of three disjoint borrowed spans. The return is a status; it never
packs or truncates an output length.

| Offset | Encoding | Value |
| --- | --- | --- |
| 0 | Four bytes | ASCII WIV1 |
| 4 | u8 | Original version |
| 5 | Three bytes | Reserved, all zero |
| 8 | LE u64 | Original total_records |
| 16 | LE u64 | Original exports_len |

Exactly eight maps follow the 24-byte header, in this order:

1. `by_task_id`
2. `by_status`
3. `by_status_phase`
4. `by_provider`
5. `by_model`
6. `by_agent_protocol`
7. `by_compliance_profile`
8. `by_provenance_fingerprint`

Each map is `entry_count:LEu64` followed by that many entries. An entry is
`key_len:LEu64`, `offset_count:LEu64`, exactly `key_len` raw UTF-8 bytes,
then exactly `offset_count` LE-u64 values. There is no alignment padding or
trailing data. The empty frame is 88 bytes.

Map keys must be strictly increasing in raw UTF-8 byte order and unique.
This describes the shape of the already constructed original BTreeMap.
It is not an additional key-content policy. Offset vectors retain their
original order without a sorting, uniqueness or coverage condition.

The input has no native 64-row, 100000-row, 1 MiB, 64 MiB or u32-length cap.
All counts remain u64 until physical extent checks establish what the supplied
span can represent. A count too large for its actual frame is malformed;
it is not silently truncated or partially processed.

## Complete validation before semantic decisions

The implementation uses two passes and no scratch memory.

The first pass checks the minimum header, magic, reserved bytes, all eight
map extents, every key's complete UTF-8 and strict key order, and exact end
of input. Extent checks compare remaining lengths before additions and
multiplications. In particular, an offset count must be no greater than
`remaining / 8` before multiplication by eight. Key bytes and entry cursors
remain full u64 values. Empty keys are handled before any byte access.

Each helper returns a full input cursor or the zero sentinel. Valid map and
entry cursors are beyond the fixed header, so this sentinel is unambiguous.
There are no packed 32-bit positions, application-domain shortcuts or host
policy fallbacks.

Only after the complete frame passes does the second pass apply the original
semantic order:

1. Reject a version other than 1.
2. Reject `total_records != exports_len`.
3. Scan maps in the fixed order above, keys in original String order and each
   Vec in its original order. Report the first offset greater than or equal
   to `total_records`.

Consequently a late malformed key takes precedence over an earlier semantic
version, total or offset error, including when output capacity is zero.
Every bit pattern of a framed u64 offset is structurally valid; its numeric
range is checked only in the semantic pass.

The loops use constant auxiliary space. UTF-8 validation and adjacent-key
comparison take time proportional to total key bytes: any key participates
in at most the adjacent comparisons on its two sides. Offset validation is
linear in the number of vector elements actually examined by the original
semantic decision.

## Status, exact diagnostic bytes and atomicity

| Return | Meaning | Output |
| --- | --- | --- |
| 0 | Valid index | Entire output remains unchanged |
| 1 | Original semantic error | LE-u64 text length, then the exact error bytes |
| 0xffffffff | Malformed physical frame | Entire output remains unchanged |
| 0xfffffffe | Complete semantic diagnostic cannot fit | Entire output remains unchanged |

The length in a successful semantic-error output excludes its eight-byte
prefix. It is a full u64. There is no NUL terminator or added newline.
A valid input accepts an output span of length zero and performs no store.

The three original diagnostic forms are:

```text
unsupported audit index version={} (expected=1)
audit index total_records mismatch: index={} exports={}
audit index offset out of bounds: map={} key={} idx={} total_records={}
```

Unsigned numbers use the original decimal spelling. A key is copied as its
original String Display bytes, without JSON escaping, trimming or quoting.
A NUL or newline inside a key remains that actual byte in the diagnostic.

Every capacity check precedes every output store. Capacity is checked only
after the entire physical frame and the semantic decision are known. It is
also the status for an otherwise valid semantic-error output extent that
cannot be represented physically. Count-times-eight or key-extent failures
remain malformed-frame errors.

Input and the complete scratch span are unchanged on every return.
Scratch has no minimum size and is never read or written. A successful
diagnostic preserves all unused output suffix bytes. Malformed and capacity
returns preserve the complete output.

The largest semantic diagnostic has `key_bytes + 128` bytes: fixed text 63,
the longest map label 25, and two unsigned-64 decimal values 40. Adding the
eight-byte prefix gives the exact safe reserve `max_key_bytes + 136`.
Version errors need at most 48 text bytes; total mismatch at most 91. The
boundary uses checked physical arithmetic. These equations are reserve
bounds, not limits on keys.

The native formatter checks the exact required extent before adding a key
length to its fixed overhead. Empty-key copying has its own zero-byte exit.
The reused `wa_word` helper is called only with positive literal widths of
one through eight, or the fixed eight-byte length prefix.


## Reused helpers and source ownership

The component include mapping imports unchanged helpers:

- `src/codec/json_primitives.hepta`: `value_utf8`,
  `value_integer_size` and `value_integer_write`.
- `src/worker_agent/audit_report.hepta`: `wa_read` and `wa_word`.

No old HIA entry or test is rewritten. The new module owns the complete
generic validation decision and error formatting. The Rust boundary only
frames existing values, checks geometry, transports the native result and
verifies input, scratch, output suffix and error encoding contracts.

The new native entry is independent of the earlier WIX1/WIG index builders
and their narrower canonical-export field domains. The generic validator
continues accepting the broader original String/Vec domain.

## Actual original oracle and paired native tests

Run the new portable test module through the repository's pinned HIA setup:

```sh
python3 -m unittest hia.tests.test_worker_audit_index_validation
```

The oracle extracts the complete original declaration and validator from
the actual audit source. It accepts either the original public declaration
or the retained original alias with its exact cfg, restores only that
declaration, and requires the two complete identities recorded above before
invoking a compiler. It uses the actual `anyhow::bail!` implementation and
original formatter, not a replacement macro or a Python error formatter.

The standalone oracle's ordinary dependencies are an isolated, offline,
locked projection of the existing Cargo.lock: exact anyhow, Serde, serde_json
and their closure. It does not build the Worker workspace or modify its
targets. The external reference execution can reuse independently captured,
identity-checked ordinary libraries; the portable fresh-dependency path is
separately exercised. Source, dependency, compiler, executable, request and
raw stdout/stderr identities are retained.

Four tests exercise both real Selfhost and Direct machine code:

- All 256 versions, full-u64 totals and offsets, original error precedence,
  arbitrary String keys and original map/Vec order against the byte-exact
  Rust oracle.
- Complete malformed frames, including 307 distinct mutations, late invalid
  UTF-8, duplicate or descending keys, truncated headers/entries, extra data,
  and count geometry overflow. Each is tested at three output capacities
  and two scratch extents.
- Exact Display bytes for empty, Unicode, NUL, newline and over 65 KiB keys,
  capacities from zero through exact-fit and excess capacity, and complete
  input/output/scratch preservation.
- Empty arrays across more keys than records, repeated and unordered offsets,
  100001 offsets with an error at the last position, no coverage requirement,
  unchanged helper identities, and refusal of changed original source before
  any compiler invocation.

The first completed dual-backend execution returned all 5474 calls correctly:
2737 Selfhost and 2737 Direct. All four tests passed without skips. The
executed complete shared objects matched the independently emitted artifacts.
Every actual native child request, stdout, stderr and return code is retained
in the external evidence directory. The original Rust semantic batch has 803
typed cases.

The Python fixture's existing one-MiB Direct/mutable-span limits remain
unchanged. Tests within that fixture are not a native domain limit. Wider
typed spans, borrowed guards, actual object linking and executable-load text
identity are verified by the separate Rust boundary ABI harness. Arithmetic
reasoning about extents above u32 does not claim an executed allocation above
four GiB.

## Evidence boundaries

The external native evidence root is
`/home/qq/chain-hia-913b-audit-index-validation-native-r1`.
The failed `core-r1` attempt is retained: Core rejected two newly generated
processing blocks that duplicated the initial `entry` label. The subsequent
candidate changed those processing labels to `item`; no existing source was
changed. `core-r2`, `native-r2`, `tests-r2` and
`portable-oracle-r1` separate validation, emission, native execution and the
fresh original dependency build. An emission-only result is not an executed
test result.

The Rust boundary/consumer and its independent ABI evidence are maintained
separately. Ordinary Worker compilation, the complete original test roster,
real CLI behavior, source recovery, linked archive roles and executable text
qualification must also pass before the integrated consumer is reported as
qualified. This document does not replace those records.
