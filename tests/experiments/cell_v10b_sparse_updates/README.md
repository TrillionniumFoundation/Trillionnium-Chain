# Sparse updates with an ordinary native BEP52 file

**In eight matched sparse updates, a 168-byte application file replaced either 4 MiB or 16 MiB of peer payload. It lost all eight local wall-time comparisons.** Creating and applying the file still reads, verifies and republishes original 4 MiB pieces. Checking for the parent before producing a file reduced the observed extra cost for an empty receiver.

The driver links the unmodified M09 library of V10b candidate **7f00287d4b0a1a6af9bc55d33b002afc1de5556c**. It adds only a development application. The standalone sparse file uses the ordinary pinned storage transport. The final release uses the original V3 owner, full readback and local typed snapshot path from the [migration control](../cell_v10b_version_migration/README.md). This study changes no protocol, library, signed domain, stored schema or cryptographic primitive.

## Matched results

Each of four rounds tested both paths in five cases, giving 40 fresh receivers. The case order rotates and the two paths alternate within the round. Each pair has its own two independently generated publisher sets, identical public parent and target pins and the same starting content. The parent was actually delivered by five source processes before each warm update. Cold cases omitted that request entirely. The two cold cases use the same spread child. All transfers used ephemeral IPv4 loopback addresses on one Linux host.

| Case | Original peer payload B | Application path peer payload B | Original update ms | Application update ms | Paired extra ms | Application wins |
|---|---:|---:|---:|---:|---:|---:|
| Packed, warm | 4,194,304 | 168 | 523.270 | 627.399 | 107.109 | 0/4 |
| Spread, warm | 16,777,216 | 168 | 559.959 | 840.074 | 277.538 | 0/4 |
| Dense, warm | 16,777,216 | 16,777,216 | 552.725 | 592.870 | 39.919 | 0/4 |
| Empty, build first | 16,777,336 | 16,777,336 | 559.105 | 707.197 | 154.009 | 0/4 |
| Empty, check first | 16,777,336 | 16,777,336 | 559.048 | 561.564 | 9.879 | 1/4 |

Times are medians. Paired extra is the median of application minus original elapsed time in the same round and case. The two cold rows have separate matched controls. Update time begins before the optional actual file creation or readiness check. It includes process starts, listener setup, source work, the file transfer, reconstruction where selected, all original member calls, close and read-only reopen, complete verification, typed computation, inventory and worker exits. It excludes prior generation of the two public releases, independent oracle and owner pins for both arms, acquisition of the starting parent and the subsequent offline repeat. Cycle measurements include publisher and parent setup through the offline repeat. Independent Python case generation and compilation occur outside the cycles. No bandwidth limiter or artificial latency was applied.

| Case | Original / application child CPU ms | Application file build ms | Reconstruction ms | Original / application full cycle ms |
|---|---:|---:|---:|---:|
| Packed | 521.614 / 621.634 | 46.868 | 31.737 | 2,297.098 / 2,393.251 |
| Spread | 582.078 / 832.381 | 156.417 | 125.567 | 2,307.121 / 2,611.725 |
| Dense | 570.963 / 610.586 | 41.804 | 0 | 2,146.782 / 2,200.301 |
| Empty, build first | 580.463 / 732.688 | 159.147 | 0 | 1,694.733 / 1,834.332 |
| Empty, check first | 582.455 / 586.081 | 0 | 0 | 1,696.328 / 1,704.796 |

CPU is the sum of user and system time of child processes during the update, from Linux RUSAGE_CHILDREN. The build interval includes worker startup and exit. Reconstruction is an inner monotonic interval from the verified auxiliary body through original-piece publication. Timings are descriptive for these small cohorts, machine load and build settings.

## Exact application path

Every release contains a 16 MiB SafeTensors Base, 4,104 bytes of header and 4,193,278 F32 values, plus 120 bytes for runtime, tokenizer and rules. The 4 MiB original piece containing weight index i is floor((4104 + 4i) / 4194304). Packed increments indices 100 through 103 by one. Spread increments indices 200 + 1048576k for k from zero through three. Dense increments every value by 512. Each child has its own model root, explicit generation-2 parent, version, content and mapping pins. The parent did not supply the child's authority.

The [producer](delta.rs) opens the two versions' split synthetic stores locally. It selects differing original pieces by their declared chunk identities, reads each corresponding pair and checks both through their BEP52 binding and original pinned TCV2 view. It compares four-byte words and emits only changed F32 values in strictly increasing index order. The harness requires the same shape and an unchanged header. The producer has local access to both versions. Procuring these inputs from independent publishers would add cost outside this experiment.

The unsigned file body consists of the four bytes SRU1, two original 64-byte V3 plan pins in parent then target order, a big-endian 32-bit record count, and records of a big-endian 32-bit tensor index plus the exact four target bytes. These are ordinary application bytes in one standalone synthetic file. The fixed 136-byte prefix and 8-byte records permit 2,031 edits under the local 16 KiB bound. The producer stops before the 2,032nd addition. It uses the existing native file packer, TCM1 manifest and CBM2 mapping. A [separate Python fixture](basis.py) derives the expected four 32-byte identifiers for manifest, mapping, info and payload, using the existing public release primitives.

The sparse provider calls the original `CellBep52StorageSourceSessionV1::serve_connection`. A fresh receiver process calls `fetch_cell_bep52_storage_parallel_v1` into a disposable side store and checks the pinned file, parent and target plan identifiers, count, geometry and index order. For each touched piece it obtains and verifies the exact parent piece, applies the target words and passes the resulting complete bytes through both `verify_storage_chunk` and `PinnedCellVersionContentV2::verify_chunk` before the ordinary `put_chunk`. The original target receipt is still outstanding at this point. The temporary file store leaves scope.

A new consumer process uses the exact unaltered migration-study consumer. It calls the original `fetch_member_parallel` for all four members, including manifests absent in the receiver, with no peer endpoints when the sparse transfer succeeded. It then calls `verify_complete` on a freshly reopened read-only handle. The local CTS1 comparison checks every F32 input and output of y = 2x + 1, plus the environment, rules, shape and identities. The ordinary and sparse paths finish with identical original bytes, complete CAS inventories and typed output digests. The auxiliary file is absent from the release. After both producer sets and any auxiliary metadata were removed, all **40/40** fresh consumers repeated the full check using only the retained original declarations, pins and receiver database.

## Fallbacks and reservations

- Dense changed the first 2,032 values before the bounded attempt stopped. One original parent/child piece pair had already been read and checked. No dense carrier was published or transferred. Two original Base suppliers completed the standard target release.
- Empty with build first produced and packed the valid 168-byte spread file before checking for a retained parent manifest. Empty with check first ran that local check first and avoided the build. Neither downloaded the auxiliary file. The unmodified cold path obtained the entire release from five providers in every case.
- A manifest is a scheduling hint. The data used for reconstruction must pass the original checks. Complete warm and empty receivers are covered. A retained manifest with some absent original chunks, changes during local reconstruction, an unavailable auxiliary provider and a mixed retry after partial publication remain untested. Unexpected errors abort this driver without a hidden retry.

The sparse file uses a separate, explicit peer operation capped at one connection, 65,536 bytes per direction, 32 messages and 5 s request timeout. Its source has two loads, 16 MiB reserved reads, 32 MiB hash credits and 1 s CPU. Each successful carrier consumed two loads, 16,777,216 reserved read bytes and 16,778,056 reserved hash bytes. The initial parent deliveries and original target operations keep the migration study's original limits. Each target still reserves 33,554,672 member-scan bytes over fourteen references and 16,777,336 terminal bytes over seven references. Individual native owners each keep a 60 s absolute deadline. The controller checks that the whole update took under 60 s after completion. This is an elapsed-time assertion across separate operations. No shared cross-process admission or hard deadline was implemented.

## Accounting and interpretation

All figures below are per target request. The last column gives the measured compact JSON argument bytes passed to local update workers. It includes repeated public pins and endpoint arguments. Those are local harness controls, outside TCP.

| Case | Original RX / TX B | Application RX / TX B | Original / application reserved source reads B | Original / application argument B |
|---|---:|---:|---:|---:|
| Packed | 4,197,967 / 4,486 | 511 / 151 | 25,165,824 / 16,777,216 | 3,882 / 14,563 |
| Spread | 16,791,198 / 17,676 | 511 / 151 | 67,108,864 / 16,777,216 | 5,806 / 14,563 |
| Dense | 16,791,198 / 17,676 | 16,791,198 / 17,676 | 67,108,864 / 67,108,864 | 5,806 / 9,644 |
| Empty, build first | 16,792,344 / 18,129 | 16,792,344 / 18,129 | 117,440,512 / 117,440,512 | 11,578 / 19,788 |
| Empty, check first | 16,792,344 / 18,129 | 16,792,344 / 18,129 | 117,440,512 / 117,440,512 | 11,578 / 15,407 |

The sparse path has 662 application bytes on one real connection. Local auxiliary metadata occupies 272 manifest bytes and 84 mapping bytes. The provider and temporary receiving stores each account for 504 logical bytes for the carrier. A hypothetical single delivery of this metadata and four binary pins would add 484 bytes, for 1,146 bytes including both peer directions. The measurements exclude external authority provisioning, TCP/IP, local command names, worker stdout, filesystem overhead and any transport for the separately retained release metadata. For packed and spread, building reads at least 8 MiB and 32 MiB of original payload respectively. Reconstruction reads and republishes another 4 MiB and 16 MiB respectively per direction. These operations lie outside the native source work ledger.

The paired median penalties were 107.109 and 277.538 ms despite savings of 4,201,791 and 16,808,212 application bytes. Subtracting the measured producer interval in each pair leaves median differences of 60.467 and 120.331 ms. This subtraction illustrates precomputation and supplies no measured shared-publisher amortization. In a simple additional serial transfer model, the sparse path would offset the measured penalty when the added throughput bottleneck in MiB/s falls below (saved bytes − 484) / (1048576 × penalty seconds). This gives 37.408 for packed and 57.755 for spread. These are sensitivity estimates. They assume one shared serial bottleneck, the same local costs, no overlap and identical extra latency. They cannot predict an actual WAN crossover.

Across all 40 trials including parent setup and offline repeats, 460 worker processes used 236 TCP connections, 889,984,092 client RX and 956,424 client TX bytes. They delivered 889,198,592 payload bytes including the eight application files. The 104 complete release reads checked 436,100,912 output elements. Native sources charged 684 loads, 5,737,807,872 reserved read bytes and 9,335,142,976 reserved hash bytes. Logical metadata imports totalled 2,749,668 bytes. This counts the original 6,607-byte parent and 6,703-byte child declarations at each restore, plus the two auxiliary metadata imports when transferred. The largest observed trial file total at delivery boundaries was 68,197,122 bytes. It excludes transient preparation and the disposed receiving side store. All trial directories used volatile /dev/shm storage.

## Verification and replay

Keep the [migration study](../cell_v10b_version_migration/README.md) and its public dependencies available. From this directory with Python 3.11 or later, use the first command to check the supplied receipts offline. The second command adds verification of the 322 tracked candidate inputs and helper fragments against a local V10b checkout.

```sh
python3 -B verify.py
python3 -B verify.py --candidate "$V"
```

For fresh observations, follow the migration study's instructions through its offline Cargo test build and assignment of deps. Keep its V, W and deps variables. Use fresh output paths outside the checkout on Linux with Rust 1.95.0 and at least 384 MiB of temporary space.

```sh
set -eu
nice -n 10 python3 -B run.py --candidate "$V" --deps "$deps" \
  --cargo "$W/libs.jsonl" --work "$W/sparse" --out "$W/updates"
python3 -B verify.py --candidate "$V" --deps "$deps" --work "$W/sparse" \
  --records "$W/updates"
```

The recorded run used the pinned prebuilt Cargo libraries and omitted --cargo. The standalone driver used opt-level 2, nice 10 and a requested 110% CPU quota and 2 GiB memory ceiling. Unused example helpers emit dead-code warnings. A four-case rehearsal preceded the formal five-case design. A missing constant import in the first offline verifier was corrected before both final checks. All 40 formal observations are preserved. The four records/round-*.txt files are base64-encoded zlib-compressed JSON arrays of ten observations. The checker reconstructs canonical identities, actual changed piece positions, framed traffic, work charges, cache transitions and output digests. It reproduces the per-arm medians and paired differences.

This local experiment supplies neither publisher authentication nor a grant of execution. It establishes no CPV4 authorization, activation, public distribution, durability, production quality or Hepta FinalUse.
