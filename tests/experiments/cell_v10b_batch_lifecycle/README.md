# V3 cancellation, partial pieces and process reopen

This tests the [experimental owner patch](../cell_v10b_owner_batch/entry.patch) on **7f00287d4b0a1a6af9bc55d33b002afc1de5556c**. The batch method exists only in that isolated copy. This follow-up makes no further library change. A local harness uses five disjoint synthetic SQLite source stores on one Linux machine and ephemeral IPv4 loopback sockets.

**Every one of 16 cancelled batches refused use.** All 16 fresh operations recovered exactly the missing payload. All 16 later read-only processes verified and evaluated the same snapshot after deleting the source stores. The receiver retained verified pieces even when no complete member had finished. A cancelled owner's V3 completed-member counter stayed at zero even when the underlying transport had verified one or two complete members. A cache or transport completion count cannot establish release acceptance.

## Controlled stops

Four rotations each exercised four stops in a fresh temporary directory. The initial producer created a 16 MiB F32 SafeTensors Base and three small files. Peers 0 and 1 each held two disjoint 4 MiB Base pieces, even and odd respectively. Peers 2, 3 and 4 held the runtime, tokenizer and rules. A client submitted all members in canonical order under one experimental V3 owner with two concurrent member slots. The only stop signal was the public cancellation handle.

The harness paused selected listeners before handing them to a source session. Each waited for a complete incoming 68-byte BEP52 handshake and sent nothing. The final arrival signalled cancellation after all listed handshakes were present. In the partial case that arrival also waited for a second, read-only receiver handle to observe and verify pieces 0 and 2 before signalling. Its poll interval was 1 ms with a 3 s bound. No stop depends on a predicted transfer duration.

| Stop | Normal providers | Paused listeners | Verified progress before cancellation | Missing files on reopen |
|---|---|---|---|---:|
| runtime | 2 | 0, 1, 3 | Runtime | 3 |
| base | 0, 1 | 2, 3 | Base | 3 |
| both | 0, 1, 2 | 3, 4 | Base and runtime | 2 |
| partial | 0 | 1, 2 | Base pieces 0 and 2 only | 4 |

The [candidate scheduler](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-data-availability/src/cell/bep52_storage/peer/parallel/members.rs#L313-L366) retires an active member through its full pinned check before admitting the next. With the first two slots occupied, a tokenizer handshake proves that one earlier member finished. A rules handshake with tokenizer paused requires both earlier completions. Peers absent from both columns were bound but never accepted a connection. All paused handlers counted the same complete handshake through EOF, including a digest checked against the known infohash and local peer ID. Native sources only served ordinary BEP52 requests.

## Receiver lifecycle

Each cycle launched six distinct child processes in this order. No child after initialization regenerated the producer. Pins were supplied by an independent Python reconstruction of the fixed public fixture. The launcher used a private directory on /dev/shm and retained the receiver database between clean exits. Each reopen revalidated the pinned snapshot, version, mappings and V3 plan and independently inventoried every stored original piece through the library. These inspections and the optional second handle are local test work outside the owner's counters.

1. **init** created five partial sources, an empty receiver, a 3,126-byte TCV2, a 3,049-byte CTS1 and four mappings of 180, 84, 84 and 84 bytes. The full producer and raw files left scope. Local metadata totals 6,607 bytes, reread in each of five subsequent processes. These inputs and command-line pins were provisioned separately from TCP.
2. **cancel** exercised the selected barrier. The batch, another acquisition, a complete read and a repeat read all returned cancellation. All four member reservations remained spent. Neither read consumed a readback allowance.
3. **missing** moved the source directory out of the working directory and supplied empty endpoint lists for all members. Four slots allowed concurrent admission of the incomplete members. The batch returned the pinned-chunks unavailable error. Its manifest inventory became complete, its piece inventory stayed unchanged, and the whole-version scan reserved its full allowance and failed.
4. **itemized** retained that same cache and no endpoints. A separate owner invoked the existing one-member method once per member. Across 64 calls, 16 fully cached members passed and 48 incomplete members failed. The final member, network and readback ledgers matched the preceding batch in every cycle. The manifests were already present going into this control. The check compares accounting and content, with no timing comparison.
5. **resume** restored the original partial sources and gave a new operation only the endpoints for missing pieces. It used four active member slots. All four member checks, one V3 complete readback and a separate local CTS1 admission and typed evaluation succeeded.
6. **offline** deleted the five temporary source stores and reopened the receiver read-only. A fresh V3 owner used only the terminal read allowance. The typed path checked the same 4,193,278 F32 inputs and outputs of y = 2x + 1. Python independently checked the full input, environment, rules and output digests, version identities and committed snapshot. The two successful phases checked 134,184,896 output elements over the 16 cycles, with the same fixture repeated.

## Byte and allowance accounting

All four repetitions in each row gave the same values. RX and TX are client application bytes. TCP/IP overhead, local database access, out-of-band fixture inputs and operator actions are excluded.

| Stop | Cached payload B | Cancel connections | Cancel RX / TX B | Resume payload B | Resume connections | Resume RX / TX B |
|---|---:|---:|---:|---:|---:|---:|
| runtime | 34 | 4 | 376 / 355 | 16,777,302 | 4 | 16,791,968 / 17,978 |
| base | 16,777,216 | 4 | 16,791,198 / 17,812 | 120 | 3 | 1,146 / 453 |
| both | 16,777,250 | 5 | 16,791,574 / 17,963 | 86 | 2 | 770 / 302 |
| partial | 8,388,608 | 3 | 8,395,599 / 8,974 | 8,388,728 | 4 | 8,396,745 / 9,291 |

The 16 cycles used 116 connections with 268,677,504 RX and 292,512 TX bytes, delivering 268,437,376 payload bytes. Each cycle used five ordinary source calls plus two or three paused handshakes. Against the [previous uninterrupted run](../cell_v10b_owner_batch/README.md) the per-cycle increments were 136 or 204 TX bytes, zero RX bytes and zero repeated payload bytes. This result depends on the deliberately complementary endpoints and completed piece boundaries. No in-flight partial piece was resumed. The probe did not repeat the prior throughput benchmark.

Per operation, the receiver had a six-connection ceiling, 64 MiB per direction, 10,000 messages, a 64-request window, a 5 s request timeout, an absolute 60 s deadline, at most five reserved peers and at most 8 MiB of staged payload. Each process opened an explicitly new owner. The budgets do not span operations. Source shares followed the [five-worker allocation](../cell_v10b_dependency_delivery/README.md) with no reassignment. Per cycle, actual native source ledgers sum to 14 loads, 117,440,512 reserved read bytes and 184,680,416 reserved hash bytes. Paused listeners consumed client handshake credits and never entered source work. The figures describe logical reservations. Physical I/O was outside this study.

| Member | Payload B | Member scan reservation B | Piece references charged |
|---|---:|---:|---:|
| Base | 16,777,216 | 33,554,432 | 8 |
| Runtime | 34 | 68 | 2 |
| Tokenizer | 27 | 54 | 2 |
| Rules | 59 | 118 | 2 |
| Total | 16,777,336 | 33,554,672 | 14 |

Each admitted four-member request, including the cancelled batch, consumed the full four attempts and two-pass reservation. The serial control reached that same total in four measured increments. After cancellation, the transport counted 1, 1, 2 or 0 verified files in table order. The patch rechecks the current owner after transport returns and before crediting V3 member completions. A cancellation at that point leaves the accepted V3 count at zero. When the owner stayed current in the missing phase, both counters credited only the already complete members despite the batch error. A retry after admission failed without changing usage.

Both unavailable phases spent one 16,777,336-byte, seven-reference readback and completed zero. Each successful phase spent the same allowance and completed once. Repeated reads were denied without further debit. Including the itemized control, each cycle reserved 134,218,688 member-scan bytes and 67,109,344 terminal-read bytes across its five client processes. Zero duplicate network payload can coexist with substantial local reverification.

## Replay

Run from this directory with Python 3.11 or newer. Keep the adjacent owner, dependency and three-mode experiments unchanged. The first command verifies all retained observations offline. An optional local candidate path checks 322 tracked files and regenerates the support fragments.

```sh
python3 -B verify.py
python3 -B verify.py --candidate "$V"
```

For a fresh Linux run, follow the [owner build procedure](../cell_v10b_owner_batch/README.md#reproducibility) through the build.py step using a disposable target, Rust 1.95.0 and cached locked dependencies. Keep its V, W and deps variables. The following uses new work and output directories, reads the experimental library and writes no candidate or target files. When reusing the recorded dependency selection without Cargo JSON, omit the --cargo option from both builds.

```sh
set -eu
nice -n 10 python3 -B exercise.py --candidate "$V" --deps "$deps" --build "$W/build" \
  --cargo "$W/libs.jsonl" --work "$W/lifecycle" --out "$W/observed"
python3 -B verify.py --candidate "$V" --deps "$deps" --build "$W/build" \
  --records "$W/observed" --binary "$W/lifecycle/lifecycle"
```

The observed run used the exact experimental library retained by the prior study, compiler opt-level 0 for the library and 2 for the driver, a requested 110% CPU quota, nice 10 and 2 GiB memory limit. The runner requires at least 256 MiB free temporary space. Some copied standalone fixture helpers are unused and emit dead-code warnings. Three preliminary smoke runs checked progressively larger designs. The formal run kept all 96 child results. Each records/cycles-*.txt is one base64-encoded zlib-compressed JSON array. The metadata file binds the formal script, build and observation hashes. Times are diagnostic only.

The wire vector records connection attempts, received and sent bytes, received and sent message reservations, refusals and transport completions. Member and readback vectors record attempts, completions, reserved bytes and piece references. The verifier checks those vectors independently against the known payloads, framed requests, source shares, handshake digests, file inventories, per-item receipts and complete output.

These are controlled application cancellations and clean process exits on volatile local storage. The no-source comparison declares empty endpoint lists. Outcomes during simultaneous live failures, cancellation during a blocking read, machine loss, crash durability, disk behavior, WAN costs and arbitrary scheduling remain open. A new operation still needs trusted pins and metadata. This test issues no CPV4 grant and establishes no production authorization, activation, consensus, Hepta FinalUse or model quality.
