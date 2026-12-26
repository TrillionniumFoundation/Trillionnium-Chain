# Local synthetic inference from three pinned Cells

The public M09 typed tensor interface at
`660e56ddb933c9a30740599d86ea932d07dc6f5e` supplied every weight of a
two-layer, two-output CPU model in this external experiment. Four updates
improved a fixed decision metric and were selected locally. Four genuine
parameter changes left that metric flat and the baseline stayed selected.
The decisions and all recorded outputs agreed after clean process restarts.

**Scope.** The probe supplies the task, synthetic publisher, one training
step, routing policy, forward computation and decision rule. It uses native
Cell protocols and storage. No deployed authority, Hepta weights, Hepta
FinalUse, consensus activation, public peers or general quality claim are
involved. The three tensors occupy separate Base files. A small composition
file maps their indices to this experiment's roles. The native router
roster is empty. Both heads are always evaluated.

## Replay

From this directory, use Python 3.10 or newer with the standard library.
Keep the sibling `../cell_dht_pinned_retrieval/` directory in place for
`fixture.py`, `run.py` and `retrieve.rs`. To check the retained evidence offline:

```sh
python3 -B verify.py
```

For a fresh run, use a checkout with the pinned native sources, Rust 1.95.0,
the locked Cargo dependencies already cached and loopback sockets available.
From the project root run `bash scripts/project-preflight.sh` first. Then
return to this directory. Use a new output directory each time.

```sh
python3 -B run.py --out replay
python3 -B verify.py replay
```

The default build copies the crates and required configuration to a temporary
tree and builds two isolated release examples with Cargo offline, locked and
single-job. Allocate space for that build. The retained trials used the
lower-disk command below instead. It requires the exact unmodified M09
baseline library from `cell_contention_profiles`, matching release
dependencies and their dep-info files. The runner checks the baseline
fingerprint and links the probes with rustc at optimization level 1.

```sh
python3 -B run.py --cached-target "$CARGO_TARGET_DIR" --out repeat
python3 -B verify.py repeat
```

The recorded run used the cached mode. A preliminary metadata collection
attempt named a nonexistent `release_inference.rs` and stopped with
`FileNotFoundError` before any trials. The corrected source entry is
`release_snapshot.rs`. A clean output directory contains all eight trials
and their digests. No trial was discarded. A fresh Cargo build was not
measured in this run.

## What ran

1. `model.py` constructs a generation 2 release, five manifest records,
   TCV1/TCV2, TMA1 and CTS1, plus independent loader expectations and
   magnets. Each candidate names generation 2 as its direct parent.
   Generation 3 and generation 4 are separate experiments. The native
   `verify_parent_roots` checks those links. Each version gets a transient
   development signer and a CPV4 statement. Only the public roster and
   statement are used by later processes. The test clock stays within
   the statement window from 110 inclusive to 180 exclusive. Key generation
   and model generation are distinct.
2. `run.py` provisions two BEP5 UDP fixtures and one Rust TCP seed process
   per missing member, each with a separate CAS. Endpoints are explicitly
   restricted to assigned IPv4 loopback ports. The first UDP node identifies
   the second, which returns a single peer for each queried topic.
   `inference.rs` uses the upstream bounded lookup, magnet binding and
   content-pinned BEP52 fetch. The five cold members require 15 combined
   attempts, beyond one V1 session's limit of eight. The caller allocates
   three independent work orders before I/O under one 20-second deadline.
   The encoder and rules share six attempts, both heads share six and the
   environment gets three. No retries renew these limits.
3. The receiver runs a complete CPV4 cached-content verification and reads
   back the authorized content. The training process opens this receiver
   read-only. `forward.rs` uses `CellResidencyV1`, immutable snapshot views
   and `CellResidentTensorV1::read_f32`. The caller checks model and
   environment closure IDs, commitment, runtime generation, dtype, shape,
   composition and divisor before computation. Read the native methods in
   `trillionnium/crates/trnm-data-availability/src/cell/residency/tensor.rs`
   and `residency/release_selection.rs` under the same Cell directory.
4. The actual four weights returned by Rust become the candidate's new
   head in the Python publisher. Each candidate is downloaded twice, to
   an empty CAS and to the origin CAS. Their order and the order of the two
   training arms are balanced across four pairs. Only the changed head and
   runtime are served for reuse. The cold control independently reads and
   computes the candidate in an isolated pool.
5. The comparison holds the selected baseline handle while a second
   admitted snapshot computes the candidate. It rereads the baseline
   unchanged, drops both borrows, then changes the local selection only if
   every old score is identical and the new correct count increases. It
   checks the selected snapshot, revision and full outputs, then evicts
   the other two closures. This is a sequential decision with co-resident
   releases. Readers are released before mutation.
6. The owner reserves and acknowledges both versions through TCA3 with the
   tensor model and one local replica per release. A separate CVA3 floor,
   development statements and owner metadata remain available. Both CAS
   directories are deleted after the local checks. In a new process
   `populate_cache` fills an empty CAS from retained objects with no peers.
   The caller reauthorizes both releases and recomputes selection and
   inference from scratch. Selection tickets are process-local. The run
   exercises clean restart with an external floor and CTS1, and says
   nothing about crash recovery, funded retention or persistent activation.

## Numerical oracle

For column j from 0 through 1023 define p(k,j) = (−1)^floor(j / 2^k).
Inputs are a·p(0,j) + b·p(1,j) + p(2,j) + 2·p(3,j). An F32 encoder of
shape [4,1024] projects onto p(0), −p(0), p(1), −p(1). Dividing by 1024
from the pinned runtime and applying ReLU gives the positive parts of
[a, −a, b, −b]. The original two [1,4] heads score a and 0.5a. A positive
score predicts a positive label for a and b respectively.

The new head takes one full-batch gradient step on the four pairs in
{−1,1} squared with loss sum((score − b)^2)/(2N). The gradient is
[0.25, −0.25, −0.5, 0.5]. Decisions use the same 16 pairs in
{−4,−3,3,4} squared throughout. The control changes the logits and may
change loss. Its classification gain is zero.

| Release | Step | New-head coefficients | Old correct | New correct | Local decision |
|---|---:|---|---:|---:|---|
| 2 | — | [0.5, −0.5, 0, 0] | 16/16 | 8/16 | Initial revision 1 |
| 3 | 2 | [0, 0, 1, −1] | 16/16 | 16/16 | Select revision 2 in 4/4 |
| 4 | 1/8 | [0.46875, −0.46875, 0.0625, −0.0625] | 16/16 | 8/16 | Keep generation 2 in 4/4 |

The Python checker decodes the F32 files, reconstructs inputs via a
16-column period, independently computes the gradient and all scores,
and checks the closed-form hidden vector. The publisher's wire builders
are shared with the checker. Ten evaluation reports per trial cover the
origin, independent cold candidate, and four views each before and after
restart. This gives 5,120 checked hidden values and 2,560 checked scores
across eight trials, in addition to the training rows. The decision grid
is fixed and reused. These repeated trials measure functional agreement.

## Transfer, verification and inference costs

Each release holds a 16,460-byte encoder, two 86-byte heads, 55-byte
composition and 45-byte runtime. The candidate changes just the second
head and runtime. Savings come from chunk reuse. The caller already
possesses a full release description and the new pins.

| Per candidate | Payload B | UDP queries | TCP fetches | Client RX B | Client TX B | RX + TX B | Median ms |
|---|---:|---:|---:|---:|---:|---:|---:|
| Cold | 16,732 | 10 | 5 | 19,443 | 1,877 | 21,320 | 393.273 |
| Reuse | 131 | 4 | 2 | 1,209 | 744 | 1,953 | 109.120 |

The origin costs one additional cold transfer per trial. Totals for 24
transfers were 268,760 payload bytes, 192 UDP queries, 96 TCP fetches,
320,760 received bytes and 35,984 sent bytes. Counters include application
framing and DHT traffic. The verifier compares both socket directions
against the independent UDP event lists and TCP seed counters. Transport
and IP overhead, seed setup, owner distribution and process launch are
outside those counters.

**Control cost matters.** The 99.22% payload reduction becomes 90.84% at
the application sockets. The out-of-band candidate JSON occupies 15,685
bytes including the hex representation of 3,492 raw TCV2 bytes and 3,606
raw CTS1 bytes, plus pins and magnets. Charging one hypothetical full JSON
copy to each transfer would give 37,005 versus 17,638 bytes, a 52.34%
reduction. That illustration omits the roster, signed grant and other
control traffic. The JSON was supplied locally. This is no measurement
of an end-to-end deployment protocol.

The Rust transfer clock includes opening the receiver CAS, owner pinning,
discovery, BEP52 and the complete CPV4 scan. It starts after initial
release decoding and excludes publisher work and forward computation.
Reuse was faster in all eight matched trials. Cold times ranged from
116.565 to 1,074.654 ms and reuse from 44.611 to 213.099 ms. A successful
CPV4 scan still reserves 16,732 payload bytes and six chunks. Eleven
checks per trial across receipt, training, comparison, retention and
reopen total 88 scans and 1,472,416 reserved bytes. Reserved scan bytes
are separate from both network traffic and physical disk reads.

Sixteen warmed, selected-handle windows processed 2,048 synthetic inputs,
two scores per input. Each timed window includes eight repeats of the
16-input grid, input generation, typed reads, math and result equality
checks. The median of the 16 input rates was **16,745.8 inputs/s** with
a range of 5,728.7 to 22,708.1. The clock excludes selection, model
loading and authorization. These short CPU windows measure this specific
small loop. They cannot be extrapolated to a production model or WAN.

## Capacity and interpretation

| Scope | One release | Both releases |
|---|---:|---:|
| Native resident unique payload B | 16,732 | 16,863 |
| Unique chunks / references / closures | 6 / 6 / 2 | 8 / 12 / 4 |
| SQLite CAS logical B | 18,465 | 20,201 |
| Chunk rows / manifest rows | 6 / 5 | 8 / 10 |
| Retention initial copy B | 16,732 | 33,464 |
| TCA3 aligned object space B | 36,864 | 73,728 |

The resident pool hits all three configured union limits and returns to
one release after eviction. CAS reuse saves chunks even though all ten
version-specific manifest rows are stored. The two retention contracts
each occupy nine 4 KiB pages across five slots. These are native accounting
values. They exclude process RSS, SQLite file overhead and owner metadata.

`records/metadata.json` lists source fingerprints, the toolchain, libraries,
binaries and four record files. The verifier checks the probe, peer,
lock and records, compares the 14 listed native files and lock against a
local project when present, then verifies each trial's numerical and
accounting invariants. Offline checks establish internal consistency.
Fresh execution exercises the actual upstream API calls.

## Second series

A separate eight-trial run used the same cached baseline libraries.
The independent scorer again matched all 5,120 activation values and
2,560 scores. There were four switched selections and four retained ones.
Payload and application byte totals agreed with the first series. Reuse
finished sooner in seven of eight paired trials. The cold and reused
median times were 77.420 and 17.614 ms, respectively. The median over
16 warm windows was 6,659.9 synthetic inputs per second. The difference
between series on this shared machine limits performance conclusions.
Neither series measures production model quality or chain throughput.

```sh
python3 -B verify.py series2
```
