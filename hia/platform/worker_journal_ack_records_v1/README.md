# Complete Ack record caller for the existing native typed owner

This caller consumes the complete `WJTRD01` vector already produced by the
Ack lookup v2 capsule's `wjlk2_typed_read_ack_v2` entry. The unchanged genuine
HIA planner and Ack decoder own every successful JSON field. No new native
object, copied reader, parser, host JSON callback or native-image gate is added.

The safe boundary is a `records` child of the frozen lookup boundary. Its
factory acquires the existing `LOOKUP_GATE` and adopts successful and failed
owners before any fallible response validation. `RecordsView` and `RecordView`
borrow immutable storage. Checked release clears a token only after success;
a release refusal retains the original token. Drop makes one release attempt.

All seven original AckRecord fields are returned in the original record order.
Full u128 timestamps, unsigned task IDs, status spelling, four optional fields,
present empty strings and Unicode strings remain distinct. The 64 MiB limit
applies to the raw journal. The decoded vector can be larger. The caller checks
the exact original allocation, index alignment, packet header, presence mask
and complete string arena before constructing borrowed field views.

The ordinary Worker adapter copies those field values into its retained Rust
AckRecord interface. It does not sort, filter by task or status, deduplicate,
normalize hashes, stop after finding a usable pair, or parse successful JSON
again. Actual same-read failure owners use the exact parent adapter's concrete
error conversion; the failed file is never reopened.

The [v8 ordinary Worker composition](../worker_ingress_consumer_v8/README.md)
selects this caller for `load_ack_records`. Both existing flush paths therefore
use native file ownership and HIA decoding before the unchanged persisted-hash
reverse resolver runs. The reverse resolver and hash normalizer remain Rust in
this increment. Historical bounded span/slot fixtures are not selected and do
not impose their smaller caps on the original input domain.

Eight actual Rust/native regressions cover complete field/option equality,
original sequence and ignored-field grammar, full byte/record limits, a decoded
view larger than 64 MiB, late errors, same-read concrete failures after path
changes, independent live owners, original persisted resolution and concurrent
records/set/membership calls through the same image gate. They must execute in
the complete current source-pair qualification; their source presence is not a
PASS. Original execution deadlines are unchanged.

Allocation/panic/unwind/backtrace equivalence, arbitrary OS cleanup or protection
failure, cross-target support, whole-Worker retirement and production activation
remain outside this caller's accepted scope. This work does not execute any
historically paused loader or dynamic-object mutation experiment.
