# Original Cell release BEP52 window geometry

This is an exact geometry replay, not a network benchmark or an importer
change. It reuses the [original #879 native receipt][result] for 30
members, 95 chunks and 280,269,602 bytes. All members were cold, and the
original [capture routine][capture] splits them into [4 MiB chunks][size]
plus one possible tail per member. The [#949 peer][peer] requests 16 KiB
leaves and stages exactly one chunk before full verification and publication.
The reconstructed 17,124 leaf requests plus 120 protocol messages match the
original observed 17,244 messages per direction. Of the original chunks,
65 are full 4 MiB chunks (256 leaves).

For an illustrative 100 Mb/s, 80 ms path, the bandwidth-delay product is 62
full leaves. With one-chunk staging, 67 of 95 chunks, covering 99.29% of the
payload, can fill a 64-leaf window. The long pole is not the short tails.
Window 8 is bandwidth-delay limited even on full chunks.

| In-flight leaves | Ideal window ceiling | Sum of per-chunk time floors |
| ---: | ---: | ---: |
| 1 | 1.64 Mb/s | 1,369.92 s |
| 8 | 13.11 Mb/s | 173.12 s |
| 32 | 52.43 Mb/s | 44.96 s |
| 64 | 104.86 Mb/s | 24.61 s |

For each chunk the floor is the larger of transfer serialization at the
specified link and RTT multiplied by the minimum number of request waves.
Handshake, metadata, TCP dynamics, CPU, validation, churn, retries, and
model forward are outside these floors. These are not production or WAN
measurements and must not be compared directly to #879's elapsed time.

Reproduce after downloading the four pinned files:

```sh
python -I -B replay.py --native native-result.json --capture mod.rs \
    --manifest manifest.rs --peer peer.rs > recovered.json
cmp result.json recovered.json
```

The next implementation experiment should use the actual importer and
windows 1, 8, 32, and 64 with one staging chunk, measuring useful verified
bytes and retaining full-chunk SHA-256 before publication. Under loss or
reject, it must preserve exact request correlation and never publish partial
content. There is no need to expand to multi-chunk staging just to fill the
proposed 64-leaf window on this workload.

[result]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/30ce6e99c5d0d86e6563a49786e8b1e41b44c6c6/evidence/cell-paged-model-release-34e09-20261110/real-model/native-result.json
[capture]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/8dee97636e2b6932fb7a22b1b54f2cab09ae8406/trillionnium/crates/trnm-data-availability/examples/cell_sealed_research_v2/mod.rs
[size]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/8dee97636e2b6932fb7a22b1b54f2cab09ae8406/trillionnium/crates/trnm-data-availability/src/cell/manifest.rs
[peer]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/9453d0fdf468c2b2948de599b8c48b3991555145/trillionnium/crates/trnm-data-availability/src/cell/bep52_storage/peer.rs
