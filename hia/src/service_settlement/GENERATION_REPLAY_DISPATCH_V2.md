# Native generation event dispatch

[`generation_replay_dispatch_v2.hepta`](generation_replay_dispatch_v2.hepta)
combines the original eight-variant Borsh Event decoder with the six existing
generation replay reducers in one HIA invocation. It derives the selected
transition and every payload range from the same immutable event. The caller
supplies neither a dispatch selector nor a decoded event or acceptance result.

The complete Event is copied into a private owned buffer and admitted by
`gev2_validate`. HIA then constructs the exact reducer input, calls the named
original implementation, translates any retained payload range into the original
input coordinates and publishes a candidate only after success. The original
six `f0` interfaces remain available as wrappers around their unchanged reducer
bodies. SHA, UTF-8, Borsh span and replay rules retain one canonical definition.

This is an in-memory, bounded **state-projection** interface. Configuration,
record state, prior anchor and complete census still come from the caller. Its
result does not establish that those inputs are the current private journal
state. It performs no SQLite write, fsync, external witness check, signing,
provider dispatch or payment. Private state ownership, complete durable replay,
transactional publication and live Node use remain separate open obligations.

## Input

The local test/build wire uses the new `GRD2` namespace. It is not an on-disk
journal schema and does not change any original signed domain or Event bytes.
All integers below use little-endian encoding. The three-buffer ABI is
`f0(readbuf, mutbuf, mutbuf) -> u32`.

| Offset | Bytes | Field |
| --- | ---: | --- |
| 0 | 4 | `GRD2` |
| 4 | 4 | Original Event length, 1–16,384 |
| 8 | 4 | Complete Prepare roster count, at most 4,096 |
| 12 | 4 | Complete operation census count, at most 4,096 |
| 16 | 4 | Original configuration `max_records` |
| 20 | 96 | Network, parameter and genesis hashes |
| 116 | 1 | Prior anchor presence, 0 or 1 |
| 117 | 176 | Original prior anchor bytes; ignored when absent |
| 293 | 1 | Selected record presence/state bits |
| 294 | 32 | Selected record key |
| 326 | 569 | Complete original `GenerationStatementV2` bytes |
| 895 | 32 | Previously retained settlement operation |
| 927 | 8 | Original funding `whole_obligation` |
| 935 | Event length | Exact original Borsh Event |
| Following Event | 64 × roster count | Complete `(record ID, task)` rows |
| Following roster | 32 × operation count | Complete previously used operation keys |

The selected statement's lane must be the original admitted discriminant zero.
The state bits are presence=1, intent=2, job=4, verified=8, failure=16,
cancellation=32, settlement=64 and historical payment=128. Non-Payment rules
do not inspect the payment bit; dispatch passes the seven relevant bits into
their retained reducers and preserves the eighth bit in successful results.
Payment receives all eight bits. No bit is interpreted as external authority.

As with the existing reducer contracts, the roster represents one row per
record and distinct task, and the operation census represents distinct keys
from the original maps. Authenticity and completeness of these projections
are an owner obligation; this adapter is not a substitute for constructing
those maps from the accepted journal. The original differential adapter asserts
their uniqueness rather than silently collapsing duplicate projections.

The original Payment rule hashes the selected statement when checking its
subject. Before using the retained Payment reducer, the dispatcher recomputes
that hash with the canonical native statement-ID implementation and requires
it to match the supplied selected key when a record is present. A caller cannot
replace the selected statement and retain an unrelated subject/key pair.

## Output and refusals

Successful output is `GRC2`, the original tag byte, three zero bytes, a u32
candidate byte count, the 32-byte record ID, then the selected candidate. Output
bytes after that exact extent remain unchanged. Prepare's record ID is derived
by native SHA-256; other variants retain the exact decoded Event ID.

| Event tag | Original variant | Candidate bytes | Native reducer |
| ---: | --- | ---: | --- |
| 0 | Prepare | 240 | `grp_prepare` |
| 1 | Intent | 241 | `gri_intent` |
| 2 | BindJob | 9 | `grl_apply` |
| 3 | Verified | 217 | `grv_verified` |
| 4 | Failure | 9 | `grl_apply` |
| 5 | Cancel | 9 | `grl_apply` |
| 6 | Settlement | 249 | `grs_settlement` |
| 7 | Payment | 217 | `grpay_payment` |

Candidate layouts retain their existing reducer definitions. Their u32
`(offset, length)` spans now refer to the **original GRD2 input**, never the
temporary private projection. BindJob/Failure/Cancel and Payment begin at 968,
Verified's retained verdict begins at 1,184, and Settlement's exact wire begins
at 1,220. The native decoder and reducer derive their lengths and refuse invalid
UTF-8, enum tags, framing and trailing bytes before publishing those spans.

Return zero means a candidate was produced. Original business-error numbers
remain variant-specific exactly as documented in the six reducer contracts.
Local failures are 101 for framing or Event decoding, 102 for output/workspace
capacity, 103 for a failed native hash contract, 104 for private allocation
failure and 105 for a Payment selected-key/statement mismatch. The caller must
provide 1,264 workspace bytes. Work bytes beyond that extent stay unchanged;
the hash prefix may change even if a later semantic check refuses the input.
Every nonzero return preserves the entire external output.

There are three private allocations on ordinary accepted paths and four for a
present-record Payment. Allocation failure is explicit, and every owned buffer
is released on every return path. The largest projected input is 263,291 bytes
at the original 4,096-row Prepare bound. No compiler or runtime limit is raised.

## Verification

[`test_settlement_generation_replay_dispatch_v2.py`](../../tests/test_settlement_generation_replay_dispatch_v2.py)
builds the exact pinned original Rust crate and appends its observation adapter
to the SHA-bound, verbatim `State::apply` and original value definitions. It
compares both native backends with actual original execution. The adapter
constructs original typed state and calls `State::apply`; it does not implement
the transitions being tested.

Coverage includes all eight tags, all 256 state-bit combinations for each of
the seven existing-record events, original validation precedence, Unicode and
payload boundaries, 4,096-row/census bounds, full u64 funding quantities,
statement/key substitution and short-capacity refusal. Native results feed
the next native call in three ordered histories from each of two real original
SQLite journals. Their Prepare/Intent/BindJob bytes are the original committed,
cold-reopened rows; the later branch extensions are explicit in-memory test
events. The same histories execute against a single original Rust State.

A real allocator interposer fails each of the three or four native allocation
sites. It checks exact refusal, unchanged output and zero remaining live owners.
These are component observations, not persistent-owner or production readiness
claims.

```bash
python3 -B -m unittest hia.tests.test_settlement_generation_replay_dispatch_v2 -v
```
