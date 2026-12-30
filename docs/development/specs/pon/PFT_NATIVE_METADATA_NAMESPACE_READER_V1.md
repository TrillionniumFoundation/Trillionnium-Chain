# PFT native metadata namespace reader V1

This is an isolated defensive implementation candidate based on frozen C25 commit `b2c9d0204d3f5cfd1f2a9e9d5d4f27adaba01180`. It changes ordinary SQLite reads only. Final validation results and exact file identities are reported separately; this document does not assert a production or complete state-growth qualification.

The V1 label identifies this read strategy only. It does not version or migrate stored metadata, signed domains or authorization rules.

## Contract and inputs

The accepted contract preserves every legal historical record, its exact bytes, original BINARY key ordering and existing capacity boundary. Invalid matching key types, encoding, NULs and excessive lengths must still cause rejection. Error precedence and the projected bytes of invalid records may change. Existing head, witness, claim, canonical JSON and cross-owner checks remain in their existing callers.

The original Node schema is `CREATE TABLE metadata(key TEXT PRIMARY KEY,value BLOB NOT NULL)`. Its ordinary rowid-table primary-key index is `sqlite_autoindex_metadata_1`, with BINARY collation and TEXT affinity. The Node open path validates the stored schema against its expected schema. `INDEXED BY` additionally makes the UTF-8 candidate fail if its required index is absent; it is not itself a proof of every possible query planner's range behavior. Native EXPLAIN is therefore included in validation.

| Namespace | Key byte cap K | Value byte cap V | Maximum selected valid rows C | SQL overflow sentinel |
| --- | ---: | ---: | ---: | ---: |
| result-history-v1 | 108 | 98,304 | 129 | 130 |
| result-history-v2 | 108 | 98,304 | 130 | 131 |
| target-intent-v1 | 107 | 4,096 | 129 | 130 |

The capacities include existing head/witness rows. The original domain limits, including the shared 128-claim roster, remain in their existing readers. These are typed-row limits, not a change to valid history or storage schema.

## UTF-8 selector correctness

Let P be one fixed namespace, ending in ASCII `:`; let Q be the same bytes with its final `:` replaced by `;`. These literals contain no NUL, wildcard or non-ASCII byte. Under the original UTF-8/BINARY conditions, a TEXT or BLOB key has byte prefix P exactly when it is in the same-storage-class interval `[P,Q)`. SQLite's original type ordering keeps the TEXT and BLOB intervals separate. TEXT affinity does not turn a bound BLOB into TEXT merely because the comparison column has TEXT affinity.

The candidate first probes the BLOB interval using scalar EXISTS. Any matching BLOB key is invalid under the original readers' explicit TEXT requirement. Rejection is therefore compatible, including when the original reader would have rejected by capacity before reaching that key. Invalid BLOB suffix encoding, NUL and excess length cannot hide the fixed byte prefix. Unrelated BLOBs remain outside the interval.

Malformed encodings in the prefix require a stronger check than ordinary valid-UTF-8 reasoning. The actual bundled SQLite is 3.54.1, source ID `2026-10-16 14:45:20 555e07ef33f69a0957d24d8e555b702464a131d6f1607f4c3c1e4551e8e6ca76`. Its `sqlite3Utf8Read` returns a one-byte ASCII character only from that exact ASCII byte: multibyte decoding that would yield a value below 128 is replaced with U+FFFD, while an isolated continuation byte remains non-ASCII. `patternCompare` uses case-sensitive `globInfo`; before reaching the final `*`, every namespace literal must therefore match its exact byte. At the terminal `*` it succeeds without interpreting the suffix. This rules out a malformed non-prefix byte sequence aliasing the literal ASCII namespace in this pinned implementation, including arithmetic wraparound that would otherwise yield ASCII. The reviewed amalgamation SHA-256 is `0c657666d819f261cc4007526ad57e1669de9949df7a8ea847aa284a2bf0ee52`; source excerpts and identity are in `sqlite-prefix-source-review.json`. These are implementation-specific facts, not an assumption that arbitrary invalid Unicode behaves identically in every future SQLite build.

The TEXT interval is read in the original primary-key order. For keys within the byte cap, the original `CAST(key AS TEXT) GLOB pattern` is retained. Keys above the cap bypass GLOB, expose only their length and an empty key field, and are rejected. This change cannot admit an invalid record because the byte cap is checked before bytes are retained. Every legal key remains in the same range, has the same ordering and passes the unchanged selector. Numeric and NULL keys cannot match these fixed colon-containing namespaces; unrelated metadata is not converted into a new global type audit.

There is no UNION, window function or auxiliary raw-key ordering phase. The scalar BLOB probe does not project a key or value. The TEXT result includes only checked field projections, with SQL LIMIT C+1 and Rust rejection before retaining row C+1.

## Byte projection and malformed data

SQL uses nested CASE branches so a non-BLOB value never reaches `length(value)` or a value-byte projection. This avoids the original TEXT/`substr` character-versus-byte mismatch, including malformed UTF-8 whose apparent character count is small while its returned bytes are large. A BLOB's length is checked before its complete value is projected; a value over V produces an empty BLOB placeholder and is rejected. Legal BLOB bytes are returned whole, without truncation.

The key projection uses `octet_length(key)` and returns bytes only for a TEXT key at most K bytes long. Rust then checks exact byte count, ASCII and absence of NUL. Existing domain validation still rejects unknown canonical key names. The foreign-encoding branch below does not use this projection.

SQLite documents lazy CASE evaluation and the distinction between byte and character lengths. Its `octet_length(column)` optimization can obtain column byte length from record metadata without reading the full text/blob. Native plans and guarded projection tests verify the selected build's behavior. These facts do not prove that SQLite never loads an oversized key internally for another operation.

## Non-UTF-8 compatibility

For a UTF-16 database, a TEXT key matching P necessarily has zero bytes in the ASCII namespace when cast to BLOB. It cannot equal the original canonical ASCII head or claim key. A matching BLOB key already violates the explicit TEXT requirement. Numeric/NULL keys cannot match P. Consequently a nonempty match set could not be accepted as a legal history by the original domain readers.

The candidate uses the exact original CAST/GLOB predicate in a scalar EXISTS for this case. An empty namespace is preserved; any match is rejected. It neither projects values nor orders full keys merely to report an error. This path intentionally retains an unrelated-state scan and possible whole-key conversion. UTF-16 is therefore excluded from the UTF-8 logical-row cost improvement. No database encoding is rewritten and no migration occurs.

A focused C probe linked against the same Cargo-built SQLite static library exercised the original six-column projection for the three namespaces under UTF-16le and UTF-16be. All six cases produced TEXT keys with 41 or 42 NUL bytes and raw byte lengths 82 or 84; none equalled the canonical ASCII key. The exact queries, raw hexadecimal values, compiler command, static-library identity and output log are preserved. This is byte/encoding correctness evidence, not a production cost measurement.

## SQL parameters and byte ordering

Let P be a fixed ASCII namespace ending in `:`. Q changes only that final byte to `;`. The caller's original byte cap K, BLOB value cap V and row cap C are preserved.

| Statement | Parameter | Rust binding / SQLite type | Purpose |
| --- | --- | --- | --- |
| BLOB probe | `?1` | namespace `&str` / TEXT, explicitly CAST to BLOB in SQL | Lower inclusive byte-prefix bound P |
| BLOB probe | `?2` | successor `String` / TEXT, explicitly CAST to BLOB in SQL | Upper exclusive byte-prefix bound Q |
| TEXT range | `?1` | `usize` / INTEGER through the existing fallible unsigned binding | K |
| TEXT range | `?2` | `usize` / INTEGER | V |
| TEXT range | `?3` | namespace `&str` / TEXT | P under explicit BINARY comparison |
| TEXT range | `?4` | successor `String` / TEXT | Q under explicit BINARY comparison |
| TEXT range | `?5` | `String` / TEXT | Original literal namespace followed by `*` |
| TEXT range | `?6` | checked `C + 1` / INTEGER | Overflow sentinel |
| Foreign-encoding probe | `?1` | `String` / TEXT | Exact original CAST/GLOB namespace predicate |

TEXT and BLOB intervals use the original validated primary-key index and remain separate SQLite storage classes. TEXT results use the original BINARY key order. There is no merge, window or additional full-key sorter.

Every in-range UTF-8 TEXT key produces a row or an error: a key above K takes the explicit rejection branch; a shorter key has the literal namespace bytes and the built-in terminal `*` matches its suffix without decoding it. It cannot be silently discarded by a post-filter that then scans unlimited namespace junk. The pinned SQLite UTF-8/GLOB implementation, native plans and malformed-suffix tests support this statement; see the source review and correctness report. Native statement counters cover the actual range SQL at fixed rows and growing unrelated state.

## Refusal semantics

| Situation | Result |
| --- | --- |
| Matching BLOB key | Immediate namespace key error from the scalar probe |
| Matching TEXT key over K | Key error; no raw oversized key is projected |
| Matching TEXT key with non-ASCII, malformed UTF-8 or NUL | Key error before retaining the row |
| Non-BLOB value | Existing value/bytes error; SQL does not project that value |
| BLOB value over V | Existing value/bytes error; SQL projects an empty placeholder and length metadata |
| More than C typed rows | Existing capacity error at the overflow sentinel |
| Non-UTF-8 encoding with no matching rows | Preserve empty history |
| Non-UTF-8 encoding with any matching row | Key error, using an exact-original-predicate scalar probe |
| Invalid internal namespace literal or `C + 1` overflow | `PFT_METADATA_NAMESPACE_CONFIG` |
| Missing required index / SQLite failure | Propagate failure; no scan fallback in the UTF-8 branch |

The existing per-namespace error families are retained: `PFT_RESULT_KEY/BYTES/RECORD_LIMIT`, `PFT_RESULT_V2_KEY/BYTES/RECORD_LIMIT`, and `PFT_TARGET_INTENT_KEY/BYTES/CAPACITY`. Invalid-record error precedence can change, as permitted by the agreed defensive contract. Unrelated metadata is not turned into a new global type audit.

## Snapshot and transaction ownership

The public historical-result query already owns a Deferred Node transaction. Atomic writers/readbacks own an Immediate transaction. Pre-write and cold-open audit paths may call low-level readers in autocommit mode. The helper checks `is_autocommit()` and creates a Deferred transaction only in that last case. It never creates a nested transaction or commits a transaction owned by its caller.

The BLOB probe establishes a read snapshot; the TEXT scan uses that same snapshot. A WAL writer committing an UPDATE between the two statements must not change the reader's observed value. Native tests cover both helper-owned and caller-owned Deferred snapshots, an existing Immediate write transaction, and error-path rollback ownership. The helper-owned transaction commits only after its statements are closed. Every early error rolls back only the helper-owned transaction.

This is a per-reader snapshot guarantee. It does not create cross-namespace atomicity for an autocommit caller performing several separate reader invocations, nor atomicity between Node and its external journal owner. Existing public/writer transaction boundaries retain their stronger composition where already present.

## Cost statement and its strict limits

Let U be unrelated metadata rows and C the namespace capacity above. For the verified UTF-8 primary-key-range plans, the BLOB probe consumes at most the first in-range BLOB entry; the TEXT scan consumes at most C+1 in-range rows and normally stops earlier on invalid data. Logical row enumeration therefore does not include a term proportional to U. Two B-tree searches, page access and key comparisons still depend on the global index and physical key layout. A useful comparison model is `O(log(U+M) + C)` logical index operations, where M is namespace rows, conditional on the verified range plans and standard built-in SQLite behavior. This is not a wall-time, I/O or constant-byte bound.

At most C rows are retained in the Rust result. Retained payload bytes are at most C(K+V), plus bounded tuple/type-string/allocator overhead; SQL may hold one additional bounded row while the overflow sentinel is rejected. The final domain maps can add their existing copy/decode costs. No new claim is made about those unchanged costs.

Important remaining costs are explicit:

- B-tree height and cache misses change with total metadata size.
- SQLite may read overflow pages or materialize long index keys during comparison, even though they are never returned as SQL fields.
- Page caches, record decoding, allocations and statement compilation are not covered by the retained-row byte cap.
- The non-UTF-8 scalar probe still scans unrelated keys and can convert a whole corrupt key.
- PRAGMA, BLOB probe and a helper-owned transaction add fixed work relative to the original single SELECT. Small or dense histories may be slower; no universal speedup is claimed.

The implementation specifically removes full unrelated-row enumeration from the verified UTF-8 read plans and prevents unsafe value-byte projection before type/length rejection. Complete state-growth qualification remains open until its remaining physical byte/I/O limits and deployment workloads are addressed.

## Validation scope

The candidate validates all three typed-row shapes against the original SQL for legal rows; exact 129/130/129 capacities; matching BLOBs; NUL, malformed UTF-8 and long TEXT keys; wrong/long/malformed value types; guarded byte projections; ownership of Deferred/Immediate transactions; interleaved WAL commits; empty foreign-encoding compatibility and rejection of matched encoded keys; and actual SQLite query plans/opcodes. Tests use only temporary synthetic metadata databases.

The original C25 source is read-only. Builds use a separate home checkout, target and TMPDIR. No deployed Node, target, keys, weights or running service is accessed. No crypto/PoN experiment, old large performance matrix, or previously rejected whole target-namespace-loss/second-target experiment is executed.

## Recorded native statement work (final 06)

All three namespaces produced the same counters for fixed three rows; all nine observations are retained in the JSON, CSV and original stdout. SQLite 3.54.1 and its exact source ID are pinned in the native receipt.

| Unrelated rows | Original VM | Original fullscan | Original sort | Candidate probe + TEXT VM | Candidate fullscan / sort | Invalid-BLOB probe VM |
| ---: | ---: | ---: | ---: | ---: | --- | ---: |
| 0 | 110 | 2 | 1 | 174 | 0 / 0 | 25 |
| 4,096 | 20,590 | 4,098 | 1 | 175 | 0 / 0 | 25 |
| 65,536 | 327,790 | 65,538 | 1 | 175 | 0 / 0 | 25 |

The empty BLOB probe uses 16 VM steps. TEXT uses 158 at end-of-index and 159 when one final upper-bound check is needed. The failed exact-equality assertion from attempt 05 is preserved; final checks allow only that documented one-step endpoint difference and retain zero fullscan/sort plus exact rows. Production SQL was not changed.

At U=0, 174 versus 110 SQL VM instructions means 58.2% more work in this small shape, before helper transaction/PRAGMA overhead. These counters are not wall time, physical I/O, cache cost or all SQLite bytes. UTF-16 still scans globally. Final validation passed 13 new tests, one selected existing cold-history test, strict Clippy, rustfmt, locked Cargo metadata, inventory and exact before/after source identity.

## Primary references

- SQLite built-in functions: https://www.sqlite.org/lang_corefunc.html
- SQLite expression evaluation and CAST: https://www.sqlite.org/lang_expr.html
- SQLite affinity, storage classes and collation: https://www.sqlite.org/datatype3.html
- SQLite transaction isolation: https://www.sqlite.org/isolation.html
- SQLite query planner and EXPLAIN guidance: https://www.sqlite.org/eqp.html
- Exact native source paths/hashes, actual queries, source IDs and test logs are included in this candidate's evidence manifest.
