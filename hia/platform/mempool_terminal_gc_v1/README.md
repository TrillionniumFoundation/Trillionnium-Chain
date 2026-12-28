# Terminal cache GC decision in native HIA

`decision.hepta` executes the ordered terminal cache eviction decision from
`trnm-pon-node/src/store/mempool.rs`. It chooses complete groups, returns their
ordered zero-based indices, and returns retained record and byte totals. The
component is a callable native archive with typed C and Rust adapters. The
[ordinary Node integration](../mempool_durable_node_v1/README.md) selects this
decision through the safe M05 interface. The existing Node owns SQLite writes
and its transaction; this component has no database access.

## Immutable observation frame

The public borrowed entry is `f0(readbuf, mutbuf, mutbuf) -> u32`. Static archives
export only `trnm_mempool_terminal_gc_hia_v1`, using the existing six-argument
borrowed byte ABI. Input, output and scratch are disjoint valid caller-owned
spans. Input remains immutable for the entire call. Scratch is never changed.

The production Selfhost C/Rust signature returns `uint32_t`/`u32`. The separate
Direct test wrapper has a packed `u64` result; only its consumer tests enable
`TRNM_TGC_DIRECT_TEST_ABI` or `trnm_tgc_direct_test_abi` to use that signature.
The production archive has no undefined symbols or relocations. The Direct
comparison archive retains the pinned emitter's `abort` trap import and its
internal call relocations; the build checks those separate inventories.

All integers are little-endian `u64`. The first nine words are:

| Offset | Field |
| --- | --- |
| 0 | Eight bytes `TGC1\0\0\0\0` |
| 8 | Candidate height |
| 16 | Incoming record count |
| 24 | Incoming raw bytes |
| 32 | Maximum retained records |
| 40 | Maximum retained raw bytes |
| 48 | Group count in original ordinal order |
| 56 | Current retained record count |
| 64 | Current retained raw bytes |

Each group consists of its status and member count, followed by five words per
member: raw byte length, expiry, transaction nonce, observed state nonce, and
state nonce error flag (0 or 1). Status codes retain `Queued=0`,
`SequenceConsumed=1`, `Expired=2`, `Blocked=3`. Error flag 1 represents the
original `STATE_NONCE` read failure. A missing account observes nonce zero with
error flag zero. It is not an error. Nonce, expiry and height keep all 64 bits.

The frame is exactly consumed. Limits are 1–256 records, 1–524288 bytes,
0–256 groups, 1–16 members per group, and 1–2048 raw bytes per member. Current
totals must match the complete member roster and fit the declared limits.
Incoming count is 1–16 and fits the record limit; incoming bytes are between
the incoming count and 2048 times that count, and fit the byte limit. These
checks bound the standalone frame; they do not claim to decode or authenticate
raw transaction bodies. The largest frame is 14408 bytes.

The caller must capture the nonce observations from the same parent snapshot
that owns this admission. The ordinary Node adapter preserves the existing
parent/generation checks, validation before persistence, and SQLite transaction.
The decision does not certify freshness or authorization of caller observations.

## Decision and refusals

The first pass validates framing and computes the complete decision without
writing output. On success the second pass emits indices, followed by the
three-word header: eviction count, kept records, kept bytes. Output needs exactly
`24 + 8 * eviction_count` bytes; a larger suffix remains unchanged. The largest
output is 2072 bytes. Every refusal preserves all output and scratch bytes.

| Return code | Meaning |
| --- | --- |
| 0 | Complete decision written |
| 2 | Original `STATE_NONCE` |
| 3 | Original `POOL_RECORD_LIMIT` |
| 4 | Original `POOL_BYTE_LIMIT` |
| 4294967295 | Invalid frame or out-of-domain framing |
| 4294967294 | Insufficient output capacity |

Frame validation precedes semantic decisions, which precede output capacity.
For valid frames, both capacities are checked before each next group. Only
consumed/expired group statuses are considered. Every original member must be
expired (`height > expiry`) or consumed (`nonce <= state_nonce`). Expired
members skip their nonce error. A false member does not skip later member
errors: the original Rust collects all member results before applying `all`.
Once capacity is available, later groups' semantic errors are not consulted.
After exhaustion, record shortage precedes byte shortage.

The C header and Rust module own serialization and response decoding. They do
not contain an alternative eviction implementation. `decide_into` and the C
adapter publish their typed result only after full successful decoding.
Each call checks the complete serialized input and scratch before interpreting
the status. Every refusal must retain the complete output canary; success must
retain every byte after its declared result. Unknown native statuses and span
mutations become `NativeProtocol` in both adapters. The test-only foreign
provider verifies these checks for semantic refusals, malformed statuses,
success suffix corruption, and the separate Direct wrapper ABI status.

## Reproduction

Set `HIA_TOOLCHAIN_ROOT` to the clean revision in `hia/toolchain.lock.json`,
and set `HIA_NATIVE_COMPILER` and `HIA_NATIVE_COMPILER_SHA256` to the sealed
673903-byte compiler with SHA-256
`87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54`.
Use a Linux x86-64 environment with Python, Rust 1.95.0, C, binutils, and the repository
preflight dependencies available.

```bash
python3 -B -m hia.platform.mempool_terminal_gc_v1.static_build --output /tmp/tgc-build
python3 -B -m unittest hia.tests.test_mempool_terminal_gc -v
```

The differential harness verifies the complete current Rust owner against
`original_oracle.SOURCE_SHA256`, then extracts the uniquely delimited GC block
byte for byte. Its original owner at commit
`d2fdf1054ac7ad6682b5bdc7c538be4971284d7a` has SHA-256
`9fa3e45e78b637d75d0e1f21b3a93f2b0bf01d17eadde725274dfffd461ab62c`.
The retained decision block remains exactly 1237 bytes with SHA-256
`abd3efb08520a790f7db8201266c6af482a057e185a2048d91488bcb9ad7370a`.
The harness compiles that unchanged block with small immutable observation
adapters. Direct and selfhost native HIA are
compared to its actual outputs. Native C and Rust consumers link each produced
archive. The tests retain full-width comparisons, exhaustive bounded boundary
combinations, randomized ordered groups, error precedence, all truncations,
full output, and refusal atomicity.
Before compilation the original oracle requires Rust release 1.95.0 and host
`x86_64-unknown-linux-gnu`, resolves the actual compiler beneath its reported
sysroot, and checks its verbose version against the selected driver. Its receipt
records the compiler and driver paths, byte sizes, SHA-256 values, and verbose
version; their identities must remain unchanged through compilation. Negative
tests reject an incorrect release or host before starting compilation.
