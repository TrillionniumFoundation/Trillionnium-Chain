# One or two changed Cell files in a complete selected release

With the parent cached, a one-matrix edit required 262,174 new payload
bytes and a two-matrix edit required 524,318. Taking the two changed
members in either order across process exits produced the same child.
The two-step transfer repeated 53,681 bytes of local control traffic.
Both orders allowed a full parent read between steps and another after
the complete child was read. Each complete selection still scanned a
1,573,202-byte release and read all 393,216 F32 values.

## What ran

The public `../cell_multisource_delivery` fixture at
`660e56ddb933c9a30740599d86ea932d07dc6f5e` supplies the original
generation 2 parent P and generation 3 child D. Its archived
`records/cycle-1.json` supplies the independent original cold and warm
direct receipts. The checker compares their TCV1, TCV2, cache states,
per-member piece counts, CTS1 and tensor digests including reopened reads.

The new tests use five files per release. Three Safetensors files each
contain an 88-byte header and a 128 by 1,024 F32 tensor. A 44-byte rules
file and a 30-byte runtime complete the selection. All five manifest
identities change with the new context. The layout has 101 distinct
pieces, including an 88-byte tail per tensor. Matrix zero and rules
remain byte-identical. In the other matrices the edits add 500 to all
values in file pieces 8 through 23 inclusive. Each edit changes 65,536
F32 values occupying 262,144 bytes, with 195,644 individual byte positions
different. The runtime changes even when no weights change.

I, L and R are **local alternatives** to D under the same parent. Each
uses existing public payloads, the generation 3 runtime, and newly
constructed public version and typed snapshot declarations. I changes
only the runtime. L and R replace one matrix each. The builder must
reproduce the original D declaration exactly. None of these siblings
is a successor to another. The staged runs select D from the outset.
A stage stores members 4, 3, 0 and one edited matrix. It issues no child
read. A fresh process reads P before the remaining matrix completes D.
All runs finish with separate child and parent reopens.

Two independent executions used the same synthetic declarations.

- `trial.py` starts 28 fresh Python workers on local pipes. Providers are
  separate files under one controller. A worker checks stored pieces,
  requests missing indices, verifies TCM1 and TCV2 data, then reads the
  selected model, rules and environment. For a complete task it projects
  every row by summing `int(32 * weight) * (1 + matrix) * (1 + column % 7)`
  over all matrices and columns, indexed from zero. The checker derives
  expected values from file coordinates and compares every output digest.
  I and P agree numerically and select different runtime generations.
- `run-v10b.json` records 28 native processes using the public V10b
  candidate at `7f00287d` on Linux with Rust 1.95.0. The Rust observer
  reads missing pieces from content-indexed local files into the M09
  SQLite store. It checks parent roots, manifests, magnet bindings,
  cached and supplied pieces, complete cached TCV2, matching CTS1,
  typed admission, rules, runtime and every value via `read_f32`. Both
  executions agree on all 28 cache transitions, member costs and content
  pins, including 26 full selections and two partial states. The Python
  projector runs separately. Native processes used no pipe provider, no
  issuing service and no public endpoint.

The observer uses the original cache limits of 4 MiB logical data, 16 MiB
database, 134 chunks and 10 manifests. Complete verification has one scan
of 101 pieces and 1,573,202 bytes. Residency allows two closures and 101
references. Each new process has a fresh 20-second deadline for the store
operations after opening. Revision 1 is local to each fresh pool. The
experiment does not test a continuous reader across a live selection change.

## Measured local bytes

Delivery counts the worker command, all requests and all piece responses.
The final diagnostic receipt is separate. Changed weight bytes divided
by delivery give the last column. Cold P counts all initial weights.
The staged rows combine only the two calls that fetch D.

| Selection | New payload B | Command B | Requests and response framing B | Delivery B | With receipts B | Weight share |
|---|---:|---:|---:|---:|---:|---:|
| P cold | 1,573,202 | 41,376 | 417 | 1,614,995 | 1,615,994 | 97.39% |
| I | 30 | 53,690 | 45 | 53,765 | 54,757 | 0% |
| L or R | 262,174 | 53,690 | 120 | 315,984 | 316,982 | 82.96% |
| D together | 524,318 | 53,690 | 195 | 578,203 | 579,207 | 90.68% |
| D left first | 524,318 | 107,371 | 195 | 631,884 | 633,151 | 82.97% |
| D right first | 524,318 | 107,371 | 195 | 631,884 | 633,150 | 82.97% |

Each changed member requests 16 indices. A request has 39 bytes plus
two per index, and a response adds four framing bytes. For k changed
matrices the one-step child delivery is exactly
`53,765 + 262,219 * k` bytes here. The 53,681 extra bytes in the staged
case come from this experiment's full JSON command format. The embedded
hex objects include the parent metadata, TCV2 and CTS1. This is specific
to that encoding. A complete cached child reread costs another 53,681
command bytes, and P costs 41,367. Neither requires any new pieces.
Charging the intermediate P read to a staged D raises its delivery to
673,251 bytes and reduces the weight share to 77.87%.

The 28 Python processes used 1,330,780 command bytes, 3,196 request bytes,
176 response framing bytes, 11,536,544 payload bytes and 25,675 receipt
bytes. Receipts include decimal CPU times and can vary in length.
The total is 12,896,371 pipe bytes. The logical cache after P uses
1,581,395 bytes. Final occupancies for I, one edit and two edits are
1,586,418, 1,849,074 and 2,111,730 bytes respectively. A partial D uses
1,847,621. Occupancy charges distinct raw pieces and manifest encodings
plus 32 bytes per row. Physical allocation, in-memory copies, fixture
preparation, transport headers and discovery are outside this accounting.

## Offline verification and replay

Keep the sibling `cell_multisource_delivery` and
`cell_dht_pinned_retrieval` directories. The checker needs their
`materials.py`, `probe.rs`, `records/cycle-1.json` and `fixture.py`.
Run from this directory with Python 3.10 or newer on Linux.

```sh
python3 -B verify.py --native run-v10b.json
work=$(mktemp -d /dev/shm/cell-switch.XXXXXXXX)
python3 -B trial.py --out "$work/records"
python3 -B verify.py --records "$work/records" --native run-v10b.json
```

The six retained records contain rows of label, command length, requests,
receipt length, elapsed ns and report. Each request gives member, indices,
request and response lengths. Each member result gives index, hits, new
pieces and new bytes. Elapsed time includes process startup and exit.
Python CPU time starts inside the receiver. Native rows give label, stdin
length, stdout length, elapsed ns and report. The records measure a small
functional replay. They do not establish a throughput distribution.

### Optional native replay

The retained Rust run linked the four direct inputs in `libs-v10b.json`
from the public `node-comparestage-a/V10b` build record with SHA-256
`c1433fe11c7ae3ea5f9d9e94e0223995e845f4f63ecded6fbe045548cbbe92b2`.
A fresh offline main build stopped because libc 0.2.184 was absent from
the local cache. Only the V10b candidate supplied new native results.

Run `bash scripts/project-preflight.sh` at the pinned project root
first. Return here and set DEPS to the matching dependency directory
and RLIB, SERDE, HEX and SHA2_010 to the four matching library files
listed in `libs-v10b.json`. Use a temporary directory that permits local
execution. The generated 9,322-byte reader has SHA-256
`b432fe0ec7df9db4bf6626a339a3d4364d264ca88f200fac45f103486108de06`.
It reuses the pinned public read-only portions of the older probe.

```sh
build=$(mktemp -d)
python3 -B native.py emit "$build/reader.rs"
rustc --edition=2021 -Copt-level=1 -Ccodegen-units=1 -L dependency="$DEPS" \
  --extern trnm_data_availability="$RLIB" --extern serde_json="$SERDE" \
  --extern hex="$HEX" --extern sha2="$SHA2_010" \
  "$build/reader.rs" -o "$build/reader"
python3 -B native.py run "$build/reader" "$build/native.json" --temp /dev/shm
python3 -B verify.py --native "$build/native.json"
```

All pins are fixed by the local fixture. No new CPV4, activation,
FinalUse, signed authorization, public discovery, WAN delivery, crash
recovery, independent operator retention or Hepta quality is established.
The earlier public native receipts serve only as historical comparisons.
