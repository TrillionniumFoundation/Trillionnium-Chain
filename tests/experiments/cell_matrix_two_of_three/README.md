# Any two of three sites can supply a matrix update

**The receiving pair can change between versions.** In two four-device
runs the V10b reader loaded the parent P, accepted only the 33 new
pieces of C into its warm store, then reopened P and C with no new pieces.
One run requested P from sites 0 and 2 and C from 1 and 2. The other
requested P from 0 and 1 and C from 0 and 2. Both produced exactly the
earlier complete snapshots, all three tensor digests, the same cache
accounting and eight successful native reads in total.

A separate local test ran every one of the nine ordered site-pair
transitions per layout. All 18 cases started in fresh receiver stores.
The 72 Python reads matched the frozen outputs for all 393,216 F32
values and the row projections. This exhaustive local comparison used
no new Rust build. Only two of those 18 transitions have additional
four-device native evidence.

## What is stored

The [original phased receiver](../cell_matrix_phased/README.md) required
all three sites for each version. Here a separate file adapter rearranges
those exact public inputs before invoking the original phase worker.
P contains 101 pieces. C contains only the 33 replacements. The receiver
needs the 68 unchanged P pieces to load C. Each request remains separate
and the first C request follows the completed P load. The existing
ROOT_ID and CID are unchanged. The extra metadata accompanying each
version is already included in the measured lines.

The source representation is a four-byte length, the original compressed
declaration, then ascending file and piece coordinates, each with a
two-byte length and the raw piece. P occupies 1,587,244 bytes and C
540,064. In both layouts the declaration retains the original zlib
encoding. The outer compressor is XZ through Python lzma at preset 1.

- **pack** compresses one whole version stream, takes alternate bytes
  into equal lanes A and B, then computes a third lane A XOR B.
- **split** separates and codes the original version stream the same
  way, then compresses each resulting lane independently.

Each site keeps its P and C lines plus a local inventory. A line is
canonical JSON with site, phase, layout, the even extent at the time of
coding and a base64 lane. Every line including its newline is smaller
than 14,000 bytes. The largest is 13,947. All stored sizes below are
logical file bytes. They exclude filesystem allocation and scripts.

| Layout | Site | P line B | C line B | Inventory B | Total B |
|---|---:|---:|---:|---:|---:|
| pack | 0 | 11,060 | 11,260 | 284 | 22,604 |
| pack | 1 | 11,060 | 11,260 | 284 | 22,604 |
| pack | 2 | 11,060 | 11,260 | 284 | 22,604 |
| split | 0 | 10,223 | 10,846 | 289 | 21,358 |
| split | 1 | 10,383 | 11,038 | 289 | 21,710 |
| split | 2 | 13,947 | 12,134 | 290 | 26,371 |

### Transfer working set and exact limit

Either two original lanes interleave directly, or the parity lane XOR
the available original recovers the other. This works independently for
P and C. For a general L-byte object with no other information and fixed
lane lengths, each pair able to identify every object must carry at least
L bytes by counting possibilities. Adding the three inequalities gives
a lower bound of 3L/2 stored bytes and a largest lane of at least L/2.
Both layouts attain this at their own coding stage. For pack, two
binary lanes contain exactly 16,524 bytes for P and 16,824 for C, and
total binary placement is 50,022 bytes. For split, the equal-length
claim applies before the final compression. This argument does not
establish a universal minimum for a compressible public fixture.

| Layout | Pair 01 B | Pair 02 B | Pair 12 B |
|---|---:|---:|---:|
| pack P | 22,120 | 22,120 | 22,120 |
| pack C | 22,520 | 22,520 | 22,520 |
| split P | 20,606 | 24,170 | 24,330 |
| split C | 21,884 | 22,980 | 23,172 |

Over all nine transitions the one-leg line totals are always 44,640 B
for pack. The split minimum, uniform mean and maximum are 42,490,
45,714 and 47,502 B. With known availability of sites 0 and 1 at both
steps, split saves 2,150 B. Pack reduces the largest site's storage
by 3,767 B and the worst two-step transfer by 2,862 B. A uniform average
is an arithmetic comparison. No site probabilities were fitted.

The previous three-source transfer used 56,140 B per leg. This
experiment changes both placement and compression. The unusually
repetitive synthetic matrices make C slightly larger than P in pack
despite having far fewer raw pieces. No compression or bandwidth
forecast for trained weights follows.

## Remote and local costs

The operator selected three source devices and another Linux receiver
through existing file jobs. Each site installed only its two assigned
lines for that layout. The controller requested two P lines, waited
for P completion, requested two C lines and dispatched two isolated
reopens. The unrequested site's availability was unnecessary for the
selected phase. No device was disabled. The public operator supplies
the role mapping. These records do not certify independent operators.

| Observation | pack, t1 | split, t2 |
|---|---:|---:|
| All three site installations, line B | 66,960 | 68,571 |
| P sites | 02 | 01 |
| C sites | 12 | 02 |
| P and C lines returned B | 44,640 | 43,586 |
| Both relay legs after installation B | 89,280 | 87,172 |
| Installation plus both relay legs B | 156,240 | 155,743 |
| Full controller window ms | 188,262 | 170,992 |
| P decode in wrapper ms | 1.812 | 2.434 |
| C decode in wrapper ms | 0.992 | 5.865 |
| P wrapper peak RSS B | 26,378,240 | 27,021,312 |
| C wrapper peak RSS B | 23,789,568 | 23,887,872 |

The external job clock uses controller `Date.now()` milliseconds
including scheduling, queues, RPC, installs, read jobs, receiver calls
and gaps. Different runs selected different site pairs. Neither run
isolates link performance. The `sent` and `output` fields include
orchestration data and are excluded from these body counts. The root
and sibling digest add 128 ASCII characters to the P command. Job
envelopes, scripts and diagnostics are separate.

The receiver wrapper measures input reading, reconstruction, local
conversion and the original phase invocation with its own monotonic
clock. The wrapper reconstructs the original three-line input locally
and sends it over a pipe to the unchanged worker. These internal P and C
bodies are 30,836 and 25,304 B respectively. No third-site read occurs.
The child wrapper additionally reads 64 saved pin bytes before calling
the phase worker. The nested receipt accounts separately for the
worker's own reads and writes. The native worker still processes
1,573,202 bytes and 101 pieces per complete selection. Its logical
cache holds 1,581,395 bytes after P and 2,111,730 after C.

### Independent bounded-output check

`stream.py` compares the full reconstruction to incremental digest
calculation for all 12 combinations of layout, phase and pair.
Each stream emitted at most 8,192 bytes per digest update, using
194 updates for P and 66 for C. The concatenated output matched
every corresponding full digest.

| Layout | Phase | Highest traced full B | Highest traced streamed B |
|---|---|---:|---:|
| pack | P | 8,300,422 | 1,132,637 |
| pack | C | 3,059,355 | 1,134,624 |
| split | P | 5,555,807 | 2,213,103 |
| split | C | 1,985,525 | 2,212,227 |

Split C used more traced memory in the streaming version, which kept
two active decompressors. These are local tracemalloc measurements
after input lanes were decoded from base64. They exclude interpreter
startup, untracked allocations, conversion and the actual loader.
The eight native reads used the full wrapper. The wrapper RSS table
includes the interpreter and its own prior high-water mark. Separate
processes, traces and allocation metrics should not be added.

## Reproduction

Keep the sibling `cell_matrix_relay` and `cell_matrix_phased`
directories. The retained checker needs only these three directories
and Python 3.10 or newer with lzma on Linux. From this directory run

```sh
python3 -B check.py
work=$(mktemp -d /dev/shm/two-of-three.XXXXXXXX)
python3 -B export.py "$work/offers"
python3 -B replay.py "$work/run" --offers "$work/offers"
python3 -B stream.py "$work/stream.json"
python3 -B check.py --replay "$work/run" --offers "$work/offers" --stream "$work/stream.json"
```

A new export may vary with liblzma. The retained line hashes pin this
run. The checker independently reconstructs every raw stream from the
original public declarations and payloads, verifies every pair, replays
the inventories and both clock orders and compares native outcomes with
the prior public V10b binary and archived results. The two actual job
datasets are under `records/matrix-two-t1` and `records/matrix-two-t2`.
A local JSONL case begins with the coordinator steps, then two P source
receipts, P load, two C source receipts, C load and two reads.

For a new separate-device check, give site I just `source23.py` and
its own two lines for one layout. The install consumes exactly those
lines and returns a receipt. Read output consists of the original
packet line and a second receipt line.

```sh
cat "${I}P.json" "${I}C.json" | python3 -I -B source23.py install store "$I"
python3 -I -B source23.py read store "$I" P
python3 -I -B source23.py read store "$I" C
```

Request C only after the receiver's P call has finished. Give the
receiver `phase23.py`, the frozen `phase.py` and `restore.py` together,
and the same public V10b reader. For t1, collect P from sites 0 and 2
and then C from 1 and 2. For t2, use 0 and 1 then 0 and 2. Supply
only the returned packet lines to the corresponding input command.

```sh
ROOT_ID=fb9f4db8d6422e6c720dfe8bf2dd8eb2dd23bcf204f3327067a73b4e9dab6b46
CID=620265514963d4bf92b30611301b5ca28ec75b8454343b0c45c29e1d77197280
cat 0P.json 2P.json | python3 -I -B phase23.py parent "$STATE" "$ROOT_ID" "$CID" --reader "$READER" > parent.json
cat 1C.json 2C.json | python3 -I -B phase23.py child "$STATE" --reader "$READER" > child.json
python3 -I -B phase.py read-p "$STATE" --reader "$READER" > read-p.json
python3 -I -B phase.py read-c "$STATE" --reader "$READER" > read-c.json
```

Preserve the four receiver records, seven source receipts as sites.jsonl,
and the coordinator's clock.json in the retained format for
`python3 -B check.py --native DIR`. This adapter has no public
listener, active discovery, signing step, new authorization, production
protocol change or claim of continuous retention.
