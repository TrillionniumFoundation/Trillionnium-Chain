# Cell-manifest publication, recovery and independent signature replay

**Two native test lifecycles completed.** The current publisher and activation
roles both passed after their separate renewals. The previous root's permission
did not carry to the next root. No installation, training acceptance, consensus
activation, production root or end-user authorization was exercised.

The content field in this experiment is the pinned 32-byte identifier from
[split metadata](../cell_v10b_split_metadata/README.md). This application
mapping is an experimental choice. All controls, key fixtures, rosters and
payloads are public development data. Never use these fixtures on a live system.

## Execution

The issuer is built with the two original deterministic fixture sets taken
from [V10b](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-release-bundle/src/pq_release/tests.rs).
It can only emit the fixed public sequence. The reader is built separately,
without the fixture constructor. Each test root has ten distinct public keys
in five pairs. Thresholds are two of two. Offline rotation requires both root
pairs on the same incoming roster. In the two runs each of six writes went to
a fresh file synchronized with its containing directory in temporary memory.
The parent harness keeps the initial digest and latest frontier outside those
files. It is the same administrative and failure domain. No independent clock,
rollback witness or resilient checkpoint store is present.

Each fresh verification process reconstructs typed events, checks incremental
acceptance, replays the full prefix with recover_pinned, compares every role
and calls check_current. Times are supplied by the development fixture.

| Time | Change | Manifest | Activation | Role versions |
|---:|---|---|---|---|
| 10 | Initial pin | absent | absent | 0, 0 |
| 20 | Publish control ID | current | absent | 1, 0 |
| 21 | Activation metadata | current | current | 1, 1 |
| 30 | Root rotation | prior root | prior root | 1, 1 |
| 31 | Publish same ID again | current | prior root | 2, 1 |
| 32 and 799 | Separate renewal | current | current | 2, 2 |
| 800 | Publisher expiry | expired | manifest unavailable | 2, 2 |
| 900 | Activation expiry | expired | expired | 2, 2 |

At both publication events, before issuing the next fixture event, the harness
recovers the public control bytes and model from every ordered two-site pair.
It normalizes only elapsed times and compares the entire native result against
the earlier receipt, including build, metadata and lineage. Then it repeats
the current check. Four such batches produced 24 completed ordered-pair loads
and 96 ingest/restore child invocations. Each batch took 647–751 ms, median
665 ms including Python startup, local reads and native processes. No additional
network transfer took place. The six persisted records occupied 160,718 JSON
bytes per run excluding filesystem overhead. This hex encoding is a lab format.

## Public conformance check

The public vector file was regenerated once more and compared to both runs
before export. That generation is excluded from all timing and run counts.
It contains public keys and signatures only. Python independently rebuilds
the project-specific binary root and release messages, recomputes both root
digests and every checkpoint, and checks all 12 ML-DSA-65 signatures with
empty context using cryptography 50.0.2 (OpenSSL 4.0.3). The records cover
six checkpoints, four content events, one rotation and twelve distinct
signing public keys. Node software and protocol configuration remain at
version zero. This covers the test release kernel and a positive interop
vector, not a complete updater or any entire qualification category.
The real consumer must separately authorize use, bind the latest checkpoint
and retained bytes, and guard against changes between verification and use.

## Reproduction

From this directory the first command checks the archived states, wire bytes,
fixture identifier and observations without requiring a signing environment.
The second and third add the original source and independent signature library.

    python3 -B test_lifecycle.py
    python3 -B test_lifecycle.py --source "$V" --verify
    python3 -B verify_public.py | cmp - independent.json

For a fresh local experiment, build the existing replica consumer from
[striped copy](../cell_v10b_striped_copy/README.md). Supply the three
captured responses as in split metadata. Use the same V10b Cargo library
stream, dependency directory and Rust 1.95.0 as parent replay.

    python3 -B build.py "$V" "$STREAM" "$DEPS" "$BUILD"
    python3 -B exercise.py "$BUILD" "$REPLICA" "$INBOX" "$TEMP" "$OUTPUT"

The verification environment here used the pinned wheel from
[SDK exchange](../v10b_tap21_sdk/README.md). The optional verification checks
its exact version. The harness and journal format are confined to tests.
