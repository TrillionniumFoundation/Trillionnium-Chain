# Multi-source Cell delivery with previous-version reuse

Every serving process had one complete file and a separate SQLite CAS.
A cold consumer obtained a full 1,573,202-byte release from five loopback
TCP providers. A consumer carrying the previous version obtained the same
target from three providers after the original providers had shut down.
The peers supplied 524,318 new bytes. Both paths checked the full CPV4
content, selected the original CTS1 and read all three tensors.

This standalone experiment uses public M09 APIs at
`660e56ddb933c9a30740599d86ea932d07dc6f5e`. All payloads are synthetic.
The measurement concerns whole-file placement and cross-member scheduling
on one host. The controller constructs all files, and the receiver ends
with the complete release. Only the **serving processes** start and end
with a single-file inventory. Process separation here provides no claim
about independent administrators, host isolation, public-network
throughput, durable retention, execution authority or model quality.

## Check and replay

Keep the sibling `../cell_dht_pinned_retrieval/` directory. With Python
3.10 or newer the standard-library check of both schedules is read-only.

```sh
python3 -B combined.py
```

For a native replay, use Linux, Rust 1.95.0, loopback IPv4 sockets and the
locked Cargo dependency cache. Run `bash scripts/project-preflight.sh` from
the project root first, then return here. Use two new output directories.

```sh
python3 -B run.py --out first
python3 -B mirror.py --out second
python3 -B combined.py first second
```

The default uses temporary Cargo examples with single-job locked offline
builds. It was not exercised in these retained measurements. They used
the lower-disk commands below with the matching unchanged M09 baseline
from `cell_contention_profiles`, its `tmp/libm09_0.rlib` and corresponding
`release/deps` files. Both scripts link the probes sequentially with rustc
at optimization level 1. Initial resource checks found more than 2 GiB
free in the temporary filesystem. Live temporary-tree samples reached
about 22 MiB. These samples do not measure peak RSS.

```sh
python3 -B run.py --cached-target "$CARGO_TARGET_DIR" --out first
python3 -B mirror.py --cached-target "$CARGO_TARGET_DIR" --out second
python3 -B combined.py first second
```

A preliminary compile stopped before any trial because the binding
constructor needs the underlying Cell context. Passing the corresponding
loader's context field resolved the type error. The first six cycles
covered every order of the three methods. Checking the resulting order
showed that direct started cold once while parallel started cold five
times. The mirror schedule retains the original results and runs each
candidate sequence in reverse. The combined checker requires six
cold-first and six warm-first pairs per method. `python3 -B verify.py`
checks the original six cycles alone.

## Placement and identity

- `materials.py` constructs two direct parent/child releases using the
  canonical synthetic vector helpers. Each has three [128,1024] F32
  Safetensors objects of 524,376 bytes each, a 44-byte composition file
  and a 30-byte generation-specific runtime. The three weight files each
  occupy 33 pieces using the original 16 KiB profile. The final piece
  contains 88 bytes. There are 101 distinct pieces per release.
- In generation 3 only pieces 8 through 23 of the second and third
  matrices change, plus the runtime. The first matrix and composition
  are unchanged. The updated runtime changes the model's bound context.
  The candidate receives the independently pinned parent TCV1 and checks
  the native model root link. All five new manifests are processed, even
  for members whose chunks are entirely cached.
- Each source is a separate invocation of the unchanged Rust
  `retrieve.rs` service supplied only its own manifest and bytes. The
  service checks its complete object, prepares `CellBep52SeedV1`, reports
  a one-file CAS and serves one connection. It receives no other files.
  The consumer checks the full magnet, pinned TCV2 membership, per-piece
  and complete-file bytes via `fetch_cell_bep52_with_content`. The caller
  supplies explicit member-to-port assignments. No DHT time or traffic is
  hidden in the peer totals.
- A cycle starts with a verified generation 2 download and a second
  complete read after the original services exit. A normal native cache
  open checkpoints this quiescent image. The runner checks for an empty
  or absent WAL and copies the main database into each warm case. The
  initial receiver's credentials are deleted. Each copy is checked
  against the original file digest. No origin servers remain online and
  the two unchanged files have no replacement endpoints on the warm path.
- Every delivery gets an independently issued development CPV4 and full
  local CPK2. The native recheck uses a one-scan, 101-piece, 1,573,202-byte
  budget at time 120. A typed selection checks model, composition and
  runtime together. The consumer reads all 393,216 F32 elements through
  the public typed interface and hashes their exact little-endian bytes.
  After the sources and intermediate stores are removed, another process
  reopens the receiver alone, checks CPV4 again at 121 and repeats the
  typed selection. This uses the same in-scope current grant. The check
  does not exercise future withdrawal propagation or offline rights.

## Matched costs

All modes use five independently allocated one-connection sessions under
one 20-second deadline. Each has a three-second request timeout, 1 MiB
per socket direction and 256 combined frames. A completely cached member
uses zero connections. Failed work receives no fresh allowance.

| Mode | Placement and receiver work |
|---|---|
| Direct | Sequential member fetches write to the final CAS |
| Serial | Five per-member stores are prefilled from the initial CAS, fetched in sequence and merged into the final CAS |
| Parallel | The same staging, five workers released together, then the same serial merge |

The staged modes spend one extra release's worth of logical chunk writes
on each candidate. Cold staging adds 1,573,202 bytes of final merge
writes. Warm staging copies 1,048,884 cached bytes into the private stores
and writes 524,318 new bytes into the final store. This calculation
excludes manifest bytes, reads and SQLite page overhead. Final logical
cache states are 1,581,395 bytes / 101 chunks / five manifests cold and
2,111,730 bytes / 134 chunks / ten manifests warm.

| Serving process | Cold payload B | Warm payload B | Cold seed TX B | Warm seed TX B |
|---|---:|---:|---:|---:|
| Matrix 0 | 524,376 | 0 | 525,140 | 0 |
| Matrix 1 | 524,376 | 262,144 | 525,140 | 262,687 |
| Matrix 2 | 524,376 | 262,144 | 525,140 | 262,687 |
| Composition | 44 | 0 | 384 | 0 |
| Environment | 30 | 30 | 370 | 370 |
| **Client totals** | **1,573,202** | **524,318** | **1,576,174** | **525,744** |

The client additionally sends 2,412 bytes cold or 978 warm. Total peer
application bytes fall from 1,578,586 to 526,722, a 66.63% reduction.
The receiver used the same wire counts in all three modes. Counters
include handshakes, extension metadata, bitfield, requests, piece frames
and interest state. The independent checker reconstructs each framing
length and compares counters at both ends, including the extra seed EOF
read attempt. Transport headers, fixture seed provisioning and local
adapter copies are outside the peer figures. The logs separately record
the exact local receiver input including the owner JSON, parent metadata
and explicit loopback port list for that trial, as well as the 2,047-byte
CPK2 and 3,573-byte CPV4 files. No secret material is retained.

## Timing and CPU

The combined sample contains 12 cycles, each with one parental primer
and six candidates. The following medians use only the **12 candidates
per method and cache state**. Every timed candidate starts after the
seeds are ready and local JSON is parsed. Timing includes release and
parent checking, opening the receiver, any staged setup, member fetches,
merge, complete CPV4 verification and the final cache inventory. Typed
time extends that interval through local selection and all F32 reads.
It excludes the separate reopen. Preparation, fetch and merge phase
medians are computed individually. They do not sum to the median total.

| Cache | Method | Fetch ms | Through CPV4 ms | Receiver CPU through CPV4 ms | Through typed reads ms | New MiB/s |
|---|---|---:|---:|---:|---:|---:|
| Cold | Direct | 321.108 | 387.048 | 119.480 | 459.245 | 3.877 |
| Cold | Serial | 313.627 | 520.473 | 161.631 | 556.838 | 2.886 |
| Cold | Parallel | 169.510 | 293.470 | 165.543 | 356.972 | 5.118 |
| Warm | Direct | 181.215 | 260.610 | 87.067 | 296.563 | 1.922 |
| Warm | Serial | 179.287 | 495.094 | 202.970 | 540.611 | 1.013 |
| Warm | Parallel | 126.330 | 370.387 | 165.141 | 447.427 | 1.350 |

New MiB/s is the median of each run's newly received payload divided
by its own through-CPV4 time. Warm cases deliver a complete release while
fetching fewer new bytes. Their new-byte rate should be interpreted
alongside total completion time. The CPU clock is Linux process CPU
summed across threads. Separate server CPU covers each seed child's
entire lifetime including initial CAS population, measured via the
change in child CPU when reaping the servers after the consumer. Its
medians for direct, serial and parallel were 177.326, 245.385 and
182.221 ms cold, then 101.076, 121.089 and 117.039 ms warm.

In every parallel case the active weight-file fetch API intervals
overlapped. The median common interval was 67.101 ms cold and 47.641 ms
warm. This measures concurrent calls, including local checks and cache
writes. No packet-level simultaneity is inferred.

- Cold parallel completed CPV4 faster in 9/12 matched comparisons with
  serial staging and 7/12 with direct writes. Direct times spanned
  87.517–692.402 ms and parallel times 204.462–768.927 ms.
- Warm parallel completed CPV4 faster in 6/12 comparisons with serial
  staging and 4/12 with direct writes. Warm parallel setup took a median
  67.791 ms and merge 58.989 ms. The direct setup median was 14.173 ms
  and no bulk merge was needed.

**Interpretation.** This case supports multi-provider assembly and
reuse after the original peers leave. The extra staging writes make
parallelism an uncertain optimization, especially on a warm receiver.
The ranges and paired counts do not support a general speedup claim.
A next comparison could measure a receiver that limits temporary storage
to genuinely missing pieces while preserving the original readback
and deadline requirements.

Across both schedules the probes and dependency fingerprints matched.
All 84 releases, including the 12 primers, used 348 TCP connections,
94,389,144 payload bytes, 94,583,136 received and 150,984 sent application
bytes. There were 168 full CPV4 checks reserving 264,297,936 logical
bytes, and 66,060,288 typed values read across the initial and reopened
views. The checker reconstructs every expected scalar, exact tensor byte
digest, manifest, piece split, cache state, transfer and balanced order.
A log check verifies internal agreement. Fresh execution is required
to verify the native operations themselves.
