# Bounded BEP52 block windows on the 16 MiB split fixture

This local experiment asks whether one verified Cell transfer can overlap outstanding 16 KiB requests **inside the current storage piece**, under the same budget, with an in-order seed. It uses the exact `cell_piece_scale/scale.rs` program and the same 1 MiB split fixture. The comparison includes the original library and an isolated experimental client. The checkout, server behavior, storage hashes, publication boundary and authorization checks remain unchanged.

**With a 1 ms client acceptance floor, increasing the window from one to four reduced mean cold receiver time from 1,385.14 to 544.26 ms.** That is a 2.55× improvement in logical throughput. The corresponding Base update improved by 2.45×. Both changes finished faster in all 21 matched rounds. The tiny Adapter update has just one block. It showed no comparable benefit. With no added delay, the data do not establish a consistent advantage over the original library.

All 441 releases completed. Each closure had the same received bytes, sent bytes, cache accounting and verified weights across all seven configurations at the corresponding point in the history. Totals were 882 connections, 301,791 requested blocks, 4,932,553,836 new payload bytes, 4,942,022,988 application bytes in both directions and 1,849,688,064 F32 comparisons. The complete-readback allowance accounted for 7,398,852,804 bytes. The separate CPV4 verification charged the same amount. The 5,308,905 bytes of local owner objects are tallied separately. The totals combine many small transfers. No individual release exceeded 16,777,444 bytes.

## Measured times through the final typed read

| Depth | Minimum μs | Initial mean / p95 ms | Adapter mean / p95 ms | Base mean / p95 ms | Initial logical MiB/s |
| --- | ---: | ---: | ---: | ---: | ---: |
| Original | 0 | 292.39 / 309.44 | 206.01 / 215.27 | 286.72 / 301.32 | 54.72 |
| 1 | 0 | 299.64 / 319.88 | 206.92 / 217.72 | 290.38 / 313.23 | 53.40 |
| 2 | 0 | 298.82 / 332.45 | 209.34 / 219.60 | 289.26 / 312.92 | 53.54 |
| 4 | 0 | 292.02 / 312.13 | 206.89 / 220.97 | 300.90 / 323.55 | 54.79 |
| 1 | 1000 | 1385.14 / 1392.35 | 209.51 / 222.28 | 1350.45 / 1374.78 | 11.55 |
| 2 | 1000 | 816.57 / 834.24 | 207.37 / 212.47 | 808.13 / 826.72 | 19.59 |
| 4 | 1000 | 544.26 / 557.23 | 209.18 / 222.16 | 551.12 / 563.00 | 29.40 |

Logical throughput divides 21 × 16 MiB of read and checked tensor data by the sum of the corresponding receiver durations. The cold fetch interval alone averaged 1,240.67, 673.95 and 402.02 ms at the 1 ms floor with depths one, two and four. Client time spent waiting specifically for that floor averaged 1,045.58, 517.00 and 250.29 ms. The smaller improvement in complete receiver time reflects substantial remaining local work.

All slow observations are included. For the Base update with no added delay the four-request window had a median of 284.55 ms, a p95 of 323.55 ms and a maximum of 587.35 ms in round 16. At the 1 ms floor its maximum Base update was 831.08 ms in round 13. The largest single cold receiver time was 1,839.42 ms at depth one with the floor in round 14. The logs do not identify the external cause of these variations. Maximum native process RSS reported by wait4 was 51,796 KiB, excluding other processes and tmpfs storage.

## Workload and time accounting

The parent has 4,194,304 logical F32 values. The Base file is 16 MiB plus 16 bytes. The Adapter contains 16 regularly spaced values in a 128-byte file. Each release also needs 63 bytes of pinned rules and 21 bytes of runtime marker. These public test bytes have no model quality or production authority.

| Change | CAS before the release | New payload B | TCP | Requests | Peer bytes RX + TX | Local owner objects B |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 0 | Empty | 16,777,444 | 4 | 1,028 | 16,810,165 | 11,565 |
| 1 | Parent retained, 16 sign edits in Adapter | 128 | 1 | 1 | 627 | 12,275 |
| 2 | Parent retained, edits shifted into Base | 16,777,216 | 1 | 1,024 | 16,808,412 | 12,275 |

The two children are alternatives with the same direct parent. Within each process the previously read sibling is also retained. The order of the two changes alternates by round. The local owner knows which files require sources. Wholly cached members still use the native member fetch and validation API. There is one origin, one receiving CAS and sequential member handling. No second TCP connection is needed to overlap block requests.

For each release the caller opens the receiver, checks the exact locally provisioned TCV2 and peer mappings and reconstructs the original CTS1. One native BEP52 V2 reservation covers all files and the final complete readback. The receiver then closes and reopens its store read-only, validates a fresh development CPV4 with local CPK2 pins at fixture time 120, admits the full snapshot through the typed residency API, recomposes logical order and compares every F32 bit pattern. All signing keys are transient and local. The original scale study documents the local declaration accounting. Transport bytes include the bitfield and metadata exchange. TCP/IP overhead, files, keys, local records, clocks and memory are separate costs.

* The fetch timer surrounds member calls, server setup, verified CAS writes, cached member verification and server joins.
* The receiver timer starts before opening its store and importing metadata. It includes fetch, full readback, read-only reopen, CPV4, typed admission and comparison, and ends before reporting cache usage. Publishing has its own clock. Process elapsed and CPU cover all three releases including publishing.
* The app-level clock is Rust `Instant` on the client. Each request gets the original absolute deadline before sending. Immediately after `send_frame` returns the local clock starts the minimum interval. The client reads and checks the response, then waits only for any **remaining** interval before accepting it. Other outstanding requests age during this wait. It checks the original deadline again. No sleep is added to the server. The interval applies only to payload blocks. System clocks and network settings never change.
* Real response time and client processing can absorb the minimum interval. The measured interval can exceed the floor owing to ordering or scheduling. This setup does not impose a physical RTT or model packet loss, bandwidth limits, independent machines or delayed handshakes.

## What changed in the isolated client

`run_window.py` first hashes the pinned original sources. The control uses the original Cargo-built M09 library. For the candidate it copies M09 to a fresh work tree and recompiles the copy against the same locked libraries. `candidate()` changes only `src/cell/bep52_storage/peer.rs` in that copy. It includes `window.rs`, instruments each connection and substitutes the block-request loop inside `fetch_peer`. The server path and the original scale application are untouched. The instrumented depth-one case is the comparison for depth two and four because they share the same binary and timing code. The control isolates the total difference from the original uninstrumented build at zero floor. Compiler settings for the two library builds need not be identical.

Each queue holds at most four outstanding requests, all for one original storage piece on one socket. The client retires responses in request order. It checks index, byte offset and exact length. No additional request is sent while the peer is known choked. Normal delivery still requires the original subtree and TCM1 checks before any chunk enters the CAS. The existing transfer owner retains deadline, message and byte accounting. No partial piece is published by the experiment.

This candidate assumes the in-order behavior observed with the repository seed. Reordering, peer churn, rejection handling, cancellation under load, slower storage and public interoperability remain unvalidated. Broader client adoption requires separate engineering for these conditions. No changes are proposed here to the shipping protocol or its budgets.

## Limits and sample design

There are 21 rounds. Each contains one untouched control and all six combinations of depths 1, 2, 4 and floors 0 or 1,000 microseconds. Seven cyclic orders cover every position. The middle group of seven starts from the reversed list. Every arm occupies every position three times. One fresh process per arm runs all three transfers on tmpfs. This yields 147 processes and 441 releases. Sample statistics use all 21 release times for the indicated arm and change. The empirical p95 is the 20th ordered sample. The small number of upper-tail observations limits interpretation.

The receiver allows four TCP connections, 18 MiB in each direction, 2,200 messages and a five-second request timeout under a 30-second absolute deadline. Each member's one-connection server uses the same ceilings. The release owner admits one complete readback. CPV4 admits one additional complete scan. Each destination database is bounded to 96 MiB main file, 64 MiB logical payload and metadata, 4,096 chunks and 32 manifests. The single-host capture used a 150% job CPU limit, 2 GiB job memory limit, niceness ten, one build job and private tmpfs directories.

## Why the rate cannot be extrapolated directly

With interval R and at most w requests outstanding, a piece with n blocks needs at least ceil(n/w) intervals. The first group can issue together and the next issue for each slot must wait at least one interval. Ordered retirement cannot improve that bound. Since windows never cross storage pieces, sum the ceilings separately. For the cold fixture the bound is 16 × ceil(64/w) + 4 intervals. With a 1 ms floor this gives 1,028, 516 and 260 ms. For change 2 the bounds are 1,024, 512 and 256 ms. Change 1 always needs one interval. Actual clocks include transfer, CPU and cache work. The checker compares recorded queue occupancy to the exact piece schedule and checks the clock lower bounds.

As a conditional model, a 1 GiB version of the same split layout has 1,024 full 1 MiB pieces plus four short requests. At a hypothetical 10 ms minimum per request the corresponding time bounds are 655.40, 327.72 and 163.88 seconds. Even ignoring all overhead, finishing strictly under 30 seconds requires at least 32 outstanding requests in that model. This is a necessary condition only. The actual 18 MiB and 2,200-message allowances exclude that workload and no such depth or GiB transfer was run.

## Verification and replay

Keep the sibling `cell_piece_scale` and its public dependencies. From the repository root with Python 3.11 or newer and the Git object `984ab6ad177ad2cdf275f7890b427a0ae957b1a1` available locally, run

```sh
bash scripts/project-preflight.sh
d=tests/experiments/cell_bep52_window
python3 -B "$d/verify.py"
```

The checker validates all 1,781 pinned inputs used by the earlier scale launcher. It reconstructs the client loop and hashes, independently recomputes weights and cache inventories, reconciles both peer counters and verifies matching per-release costs across configurations. With a build directory it also verifies the entire isolated source tree, both binaries and linked libraries. A fresh run is necessary to repeat the signatures, reads and clock observations.

Each `records/round-NN.txt` is compact JSON compressed with zlib and base64 encoded. For instance, inspect one original round with

```sh
python3 -B - "$d/records/round-00.txt" <<'PY'
import base64, json, pathlib, sys, zlib
data = pathlib.Path(sys.argv[1]).read_bytes().strip()
print(json.dumps(json.loads(zlib.decompress(base64.b64decode(data, validate=True))), indent=2))
PY
```

Each record extends the earlier scale receipt with depth, minimum interval in microseconds and a list in connection order. Depth zero identifies the uninstrumented control only. Each connection lists depth, minimum interval, queue occupancy counts just before retiring a request for depths one through four, request count, sum, minimum, median, p95 and maximum of send-completion to acceptance intervals, time spent inside the local gate and total member connection duration. Times are nanoseconds. The per-block summaries are instrumentation outputs. The checker validates their bounds without inferring individual timestamps. Release statistics use the full recorded release times. In verifier output every timing vector is mean, median, p95, maximum in milliseconds. Process rows are depth, floor in microseconds, elapsed vector, CPU vector. `faster` counts strictly quicker receiver completions than the same-floor depth-one case in the same rounds.

To replay on Linux with initial niceness zero, Rust 1.95.0 and locked dependencies already available offline, use a fresh work directory

```sh
bash scripts/project-preflight.sh
d=tests/experiments/cell_bep52_window
w=$(mktemp -d)
export RUSTUP_TOOLCHAIN=1.95.0 CARGO_BUILD_JOBS=1 CARGO_NET_OFFLINE=true
nice -n 10 python3 -B "$d/run_window.py" --work "$w/build" --out "$w/records"
python3 -B "$d/verify.py" --records "$w/records" --work "$w/build"
```

The captured run used `--cached PATH` on both commands for a completed local Cargo build. A fresh replay needs at least 1 GiB free on the temporary filesystem and 2 GiB of available host memory. The original compilation attempt stopped before trials because a dependency's derive macro needed the package manifest directory. The launcher now supplies that original package context.
