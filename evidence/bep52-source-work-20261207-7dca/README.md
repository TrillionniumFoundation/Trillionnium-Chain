# Native BEP52 source work budget: scoped implementation observation

Base: 56c873a4725846ffe743cdda9ba12e90f4013d4d, the bounded-window candidate.
The [implementation map](implementation-source-budget-v1.json) binds the exact
12 Rust paths and the 51,243-byte patch (SHA-256
a746721912a4604cacc94d8ec96184d424d0cc0c43eeb4485b996f856e0edb7f).

## Implemented boundary

CellBep52ReleaseSourceSessionV1 consumes the existing complete-release transport
owner and retains one non-cloneable source-work reservation across members,
failed sockets and retries. It keeps the original independent plan/context
checks, connection reservation before preparation, fixed operation deadline,
latched cancellation, full ordered payload digest, original TCM1 SHA-256,
BEP52 subtree roots and actual CAS readback. Legacy serving APIs are unchanged;
this is an explicit source profile, not a default product-service migration.

Before a source cache miss, the owner atomically admits a chunk-load credit,
logical blob-read credits and chunk-hash-input credits. Accepted work is never
refunded after a missing/corrupt blob or a later refusal. Reusing the same loaded
chunk incurs no additional CAS load. Alternating one-byte piece requests and
cross-piece hash requests cannot obtain another full chunk read/hash without
paying another credit. Exhausting any work limit latches refusal for this owner.

The explicit CPU profile uses the actual Linux thread CPU clock, checks thread
identity within a scope and refuses unsupported, failed or regressing clocks.
It records CPU across preparation, wire handling and error cleanup, retaining
that cost across calls. It excludes caller accept/wait and work between calls.
CPU checks are cooperative: a SQLite/hash/metadata operation can overshoot the
CPU threshold. This is not OS preemption, a consensus work proof or an attestation.

## Reservation model and limits

Let C = 4,194,304 bytes, s be a declared original chunk size, and w its power-of-two
BEP52 leaf width. Each CAS cache miss reserves R = 2C logical blob bytes, including
a one-byte declared tail. The existing writable CAS can read/hash a corrupt row
again inside its repair transaction, so reserving only the declared tail size
would be unsound for hostile disposable database contents.

Preparation reserves chunk-hash input H = 2C + 3s + 64(w - 1); serving reserves
H = 2C + 2s + 64(w - 1). Upper piece-tree and zero-padding hash inputs are charged
separately. Metadata hashing is covered by CPU observation, not this chunk-byte
counter. These conservative credits do not measure physical disk traffic,
SQLite pages, filesystem metadata, journaling or cache behavior. Source policy
remains a trusted local admission choice; it is not a payment or reward schedule.

The public owner is not a global service quota. Product admission still must
retain it for the complete authorized operation and bound simultaneous owners;
creating a new owner for every external small request would allocate fresh
budgets. Persistent admission, process-restart accounting, global concurrency,
hard CPU limits, fair bandwidth allocation and production wiring remain open.

## Actual native evidence

All observations below use Rust 1.95.0, locked/offline dependencies, the isolated
AI395 checkout and a 4 CPU / 16 GiB process limit. They do not claim physical host
isolation or a complete repository/production qualification.

| Observation | Result and denominator |
|---|---|
| Complete DA all-targets/all-features | 1,032 passed, 0 failed, 0 ignored: 963 library + 69 other tests |
| DA doc tests | 17 passed, 0 failed, 0 ignored |
| Focused BEP52 group | 105 passed, a subset of the 1,032 total |
| Strict DA all-targets/all-features Clippy | Passed with -D warnings on identical Rust bytes |
| Cargo metadata and formatting | 26 workspace packages; graph manifests/lock unchanged; formatting passed |

The 12 new methods comprise five work/CPU accounting controls, six real storage
or TCP controls and one complete-release owner control. They include actual
one-byte chunk thrashing, cross-piece hash amplification, full-payload corruption,
failed-read retention, CPU exhaustion, out-of-scope CPU exclusion and cross-thread
scope refusal. A one-byte manifest tail backed by a corrupt 4 MiB SQLite blob
exercises actual writable CAS repair: the row is removed and the full 8 MiB read
reservation remains charged. A normal windowed transfer retains all original
content checks; the complete-release control retains work across member changes
and refuses a third call without recreating an exhausted owner.

The earlier 104-test observation predates the extra corrupt-CAS control and keeps
its original source identity. It is not added to the final 105/1,032 denominators.
The [focused observation](attempt02-observation.json) and
[full DA observation](full2-da-observation.json) retain commands, timings,
source checks and exact stdout/stderr digests. The [raw log index](raw-logs.json)
binds original bytes and their lossless gzip files; no log whitespace is cleaned.

## Preserved refusal and source correspondence

The first full-regression process launch had an unknown transport outcome. Its
original job directory was not observed by status/read; the formal runtime
retirement tool fenced future replay under the original digest. Historical
execution remains unknown and is not labelled zero execution or success.
The [retained launch record](retained-launch-unknown.json) identifies that fence.
The completed regression uses a distinct full2 log namespace.

The [source guard observations](review-gates.json) retain the expected stale-map
and missing-inventory refusals, the subsequent reviewed correspondence and the
negative source-integrity controls. Only the current correspondence and five new
native module inventory entries change. The frozen PQ V1 corpus/guards and every
HOLD/qualification field are preserved. No prior campaign is relabelled as this
source, and no native PQ, model-efficacy, PoN reward or deployment gate is granted.
