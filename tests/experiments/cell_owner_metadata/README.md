# Measuring public metadata reuse in a local three-Cell update

**Result.** Prior public metadata saved 943 application bytes on the normal
update and 938 on the small update, after paying for the dictionary ID.
These savings are relative to compressing each release independently.
If the publisher evicted the object, the same request cost an extra 64
bytes. The bulk of the control savings came from compact serialization
and independent compression. The paired runs do not establish a latency
improvement.

This is an external, synthetic interoperability experiment at Trillionnium-Chain
`660e56ddb933c9a30740599d86ea932d07dc6f5e`. It exercises public M09
interfaces through the unmodified sibling probes in
`../cell_typed_inference/` and `../cell_dht_pinned_retrieval/`. The local host
policy message, public object envelope and dictionary negotiation live only
in this experiment. No production service, public DHT, Hepta model, FinalUse,
consensus decision or chain activation was involved.

## Reproduce

Keep both sibling directories. From this directory, Python 3.10 or newer
with the standard library can check the retained records without sockets,
Rust or keys. The first command recompresses every stream with the recorded
zlib version (1.4). The second decodes five digest-matched public streams
and works independently of the encoder version.

```sh
python3 -B verify.py
python3 -B verify.py --vectors
```

The public streams were regenerated after the trial and matched to every
recorded compressed-body digest. They contain synthetic TCV2, CTS1 and
magnet bindings only. No credentials or payload tensors are in these
vectors. The offline checker reconstructs owner bytes, protocol sizes,
socket directions, CAS states, training and all typed outputs. It checks
the two probes, helper code and log digests, and compares 15 native sources
and the lockfile if the project tree is present. Offline consistency checks
cannot independently verify discarded CPV4 signatures. Rerun the native
experiment to exercise signing and signature verification.

For a fresh run use Linux, Rust 1.95.0, a locked Cargo dependency cache
and loopback IPv4 sockets. Run `bash scripts/project-preflight.sh` at the
repository root first, then return here. Choose a new output directory.

```sh
python3 -B run.py --out replay
python3 -B verify.py replay
```

The default build creates an isolated temporary Cargo tree and uses
`--locked --offline` with one job. The recorded run used the following
lower-disk alternative with the exact retained baseline from
`cell_contention_profiles`. This requires `tmp/libm09_0.rlib` and matching
`release/deps` under the supplied target. The runner records the actual
library and binary digests.

```sh
python3 -B run.py --cached-target "$CARGO_TARGET_DIR" --out repeat
python3 -B verify.py repeat
```

The fresh Cargo build path was not measured here. A preliminary attempt
to invoke an absent external timing utility stopped before launch. The
shell timing built-in was used for the completed cached run. Ten trials
and all 30 native transfers completed. No transfer was discarded.

## Fixed model, five deliveries

Each method uses the same generation 2 shared [4,1024] encoder and two
[1,4] F32 heads. A complete release also includes its composition and
matching runtime. Rust loads the origin through the selected typed
snapshot and performs the original one-step gradient update. The publisher
uses those emitted parameters. The normal step produces generation 3 and
the small step produces generation 4 in separate trials. Both are direct
children of the same generation 2 content. Only the second head and runtime
change. Three BEP52 topics remain stable. All five manifest IDs change
because the model context includes the runtime closure.

Each trial gets one initial download, one cold child and one child with
the origin CAS. The child order alternates between the two tasks. Both
child paths use separate sessions with the same target bytes. The
previous probe's `cold` action evaluates the target in a new resident pool
for each child, including the populated CAS. This test measures delivery
and computation. It does not change a durable selection. All original
task scores agree, and independent Python arithmetic reproduced every
one of 1,920 hidden values and 960 output scores. The old task stayed at
16/16. The normal update raised the new task from 8/16 to 16/16 and the
small update kept it at 8/16 on the fixed synthetic grid.

| Method | Public response body | Earlier public bytes |
|---|---|---|
| JSON | Exact compact owner JSON from the first probe | None |
| Binary | Original length-framed TCV2 and CTS1, then five manifest and magnet bindings | None |
| zlib | Binary body with independent level-6 DEFLATE | None |
| Cache | Same DEFLATE with prior binary object as a preset dictionary when present | Two independent files |
| Miss | Same request after the publisher evicts its dictionary | Receiver still offers the prior ID |

The binary envelope uses two u32 big-endian length prefixes, a u16 count
and five sorted pairs of full 32-byte manifest ID and 32-byte BEP52 topic.
The decoder reconstructs each canonical magnet string. The original model,
environment, version, content, snapshot and root pins arrive from local
policy. They are also charged in the JSON arm despite its redundant
representation. The receiver validates the reconstructed JSON against
a fresh host digest, and the harness checks byte-for-byte equality against
the original publisher JSON and both native wire objects.

No TCM1, TCV1, TCV2, CTS1, CPK2 or CPV4 object changes its format or
identity. DEFLATE can exploit repeated ranges inside the earlier public
object even though the new manifests have different IDs. A whole-manifest
cache keyed only by the current manifest IDs would have zero matches here.

## Fresh authority and measured channels

1. Each transfer starts with a new transient development issuer, including
   both downloads of the same candidate. The synthetic owner chooses the
   current release independently of the remote provider. An actual local
   socket pair carries the owner request and policy. The policy includes
   the full current CPK2 roster, six independent pins, generation, expected
   network and parameters, sequence, test clock, canonical owner digest,
   endpoint set, UDP bootstrap and metadata server address. This respects
   the local roster boundary in `src/cell/pq.rs` of
   `trillionnium/crates/trnm-data-availability/`. The local policy fixture
   is trusted. The experiment does not establish remote owner identity.
2. A separate loopback TCP connection requests the current TCV2 commitment.
   Its reply carries one complete fresh CPV4 grant and the encoded public
   body. The subscriber advertises a 64-byte dictionary digest only when
   a prior public file is present. The server reads and checks its own
   file or explicitly returns a miss with a complete independent stream.
   No retry or hidden second response occurs. All messages are framed and
   accounted at both endpoints.
3. The original caller performs two-hop BEP5 lookups against two UDP
   fixtures and uses the native BEP52 TCP peers. The origin and cold child
   need 10 queries and five fetches. The warm child needs four queries and
   two fetches. The original separate session limits of six, six and three
   attempts under one deadline apply. The metadata channel is accounted
   separately from those native peer budgets.
4. The native `verify_cached_at_with_pins` and `content_at` paths check the
   signature, current expectation, full content and actual cache. Each
   transfer uses a complete scan on receipt and a second scan in a new
   typed-load process with that session's delivered credentials. The
   development clock is 120 then 121 at origin and 122 then 123 for either
   child, inside the statement interval [110,180). Credentials are removed
   before the next transfer. All 30 roster digests and 30 grant digests are
   distinct. Across 60 scans, the original budgets reserved 1,003,920 bytes.
   These reservations are independent of wire traffic and physical disk I/O.
5. Only after the first scan and typed computation succeed does the cache
   arm store the previous public object. The consumer writes its decoded
   bytes. The publisher independently serializes its copy and stores it
   under the full digest. The two files each contain 7,332 bytes. The index
   uses a 128-character hexadecimal name locally and 64 bytes on the wire.
   Four trials install both copies, writing 58,656 bytes in total. The two
   miss trials unlink the publisher copy before lookup. The hit reads
   7,332 bytes at each end, while a miss reads only the consumer file.
   Local filesystem metadata and page-cache behavior are unmeasured.
   No historical signature, roster, authorization result or private key is
   in the dictionary.

## Byte ledger

All figures below count both application directions once, including local
policy IPC, public metadata TCP and all peer UDP/TCP. Parentheses in the
two child columns give the small step where its size differs.

| Method | First generation 2 | Child from empty CAS | Child reusing generation 2 |
|---|---:|---:|---:|
| JSON | 43,032 | 43,224 | 23,839 |
| Binary | 34,871 | 34,967 | 15,582 |
| zlib | 29,406 | 29,440 (29,436) | 10,055 (10,051) |
| Cache | 29,406 | 29,440 (29,436) | 9,112 (9,113) |
| Miss | 29,406 | 29,440 (29,436) | 10,119 (10,115) |

The normal warm hit costs 2,538 bytes for local host policy, 4,621 for
metadata TCP and 1,953 for data sockets. Only 131 bytes are changed file
payload. The exact message ledger follows.

| Application item | Origin or cold | Reuse |
|---|---:|---:|
| Local policy request | 9 | 9 |
| Local response including 2,047-byte CPK2 | 2,547 | 2,529 |
| Metadata GET including full TCV2 commitment | 73 | 73, or 137 with dictionary ID |
| Response framing and complete 3,573-byte CPV4 | 3,590 | 3,590 |
| Public body, normal child, independent zlib | 1,901 | 1,901 |
| Public body, normal child, dictionary method | 1,901 | 894 hit or 1,901 miss |
| Native DHT and BEP52 client RX / TX | 19,443 / 1,877 | 1,209 / 744 |

The compressed origin body is 1,867 bytes. The small child costs 1,897
independently and 895 on a hit. The 30 deliveries total **802,659 bytes**.
Local host policy contributes 76,500, metadata TCP 280,229, and peer
sockets 400,950 received plus 44,980 sent. These include 335,950 payload
bytes, 240 UDP queries and 120 peer TCP connections. There are 30 additional
metadata TCP connections. IP and transport headers, retransmission,
handshake packets and link framing are outside these application counts.

The test harness also passes JSON over local process pipes for issuing,
preparing seed CASes, transferring reconstructed metadata to the native
probe, computing and collecting results. The verifier separately rebuilds
those complete stdin/stdout lengths, including 2,248,275 bytes across all
30 deliveries. Adding those fixture and adapter copies gives 3,050,934
application and harness bytes. This latter total repeats model and control
material between local processes. Neither number is a count of physical
disk I/O or traffic on an external network.

## What the comparison establishes

Holding the normal child and warm data path fixed, dictionary reuse cuts
10,055 bytes to 9,112, or 9.38%. Charging the initial 29,406-byte release
as well gives 39,461 versus 38,518, or 2.39%. An advertised miss adds 64
bytes. In this exact one-request protocol the normal child breaks even
in expected bytes when the hit probability exceeds 64 / (1,901 − 894),
about 6.36%. For the small child it is 64 / (1,897 − 895), about 6.39%.
Those thresholds price neither local writes nor reconstruction CPU.

The retained medians were 319.938 µs to install both cache files over
four installations, and 250.845 µs to reconstruct and check an owner over
30 deliveries. The receiver's reconstruction timer includes decoding,
native-wire reconstruction, JSON serialization and digest comparison.
Dictionary file reads and hashing are in the separate query and encode
timers. The complete control exchange median was 5.202 ms. The interval
from control setup through receipt and the first native CPV4 readback
had a median of 50.975 ms. It includes launching the receiver adapter and
excludes issuer and seed preparation and the second typed evaluation.
The two warm cache hits had a median of 60.755 ms versus 28.337 ms for
the two independent compressed warm controls. These tiny samples and host
scheduling variance preclude a speed claim. Only the application-byte
differences are deterministic for the recorded codec and inputs.
