# Fetch a parent before requesting its child

**Two four-device runs completed nine native reads.** In the second,
the receiver reopened the parent in a new process before the controller
requested any child packets. After the child arrived, both runs reread
P and C from a single retained store with no new pieces.

The [prior relay](../cell_matrix_relay/README.md) already had all six
lines in the inbox at the start of its receiver clock. Here the first
consumer gets only the three P lines, verifies P and exits. A later
consumer gets only the three C lines. The two requests can be separated
by a complete P reread when no C line or child declaration is available
at the receiver. Once C has arrived, both versions can be opened in
separate processes with no further transfer input.

## What must be supplied

The same three source jobs retain the original lines. File f, piece j
comes from site `(f + j) % 3`. The public matrix switch calls the
original child D. Here its label is C. A line includes a lane of the
zlib-compressed owner declaration plus that site's compressed pieces.
The receiver reconstructs the declaration before asking for any load.

| Request | Input lines B | Encoded metadata B | Encoded pieces B | Other framing B | New pieces | Decoded payload B |
|---|---:|---:|---:|---:|---:|---:|
| P | 30,836 | 18,180 | 12,344 | 312 | 101 | 1,573,202 |
| C after P | 25,304 | 20,820 | 4,172 | 312 | 33 | 524,318 |
| Reopen either | 0 | 0 | 0 | 0 | 0 | 0 |

These are per-leg body sizes with final newlines. A coordinator that
retrieves each body then forwards it once handles two such legs, 61,672
bytes for P and 50,608 for C. The earlier provisioning cost is separate.
The encoded columns include base64. C reuses 68 parent pieces totaling
1,048,884 bytes. Its inputs contain the 16 changed pieces of each edited
matrix plus a runtime piece. The C owner record also contains the parent
TCV1, charged within the C metadata column. Repeated synthetic F32
patterns explain the small compressed payload. This ratio cannot be
applied to real training weights.

The original joint identifier uses H for the existing SHA-256 digest.
P and C below denote the exact uncompressed declaration JSON.

```text
ROOT_ID = H("MXR1" || H(P) || H(C))
CID     = H(C)
```

For a P-only first request, this implementation preconfigures ROOT_ID
and CID. The **additional input is one 32-byte sibling digest**, sent
as 64 hex characters here. Together the two external identifiers take
128 hex characters. The first worker calculates H(P) from its incoming
lines and recomputes the original joint identifier with CID. The next
worker checks H(C) on the received declaration, checks the original
parent declaration against ROOT_ID again, and compares the child's
embedded parent with P. The separate C read can use its local CID.
This is the missing fixed-width input for that specific computation.
A publisher independently supplying H(P) can instead establish P from
that value and postpone joint comparison until C arrives. These are
fixture selections. There is no general minimum for arbitrary metadata
encodings or external trust arrangements.

| Operation | Control files read B | Control files written B | Total control files B |
|---|---:|---:|---:|
| P initial | 0 | 13,698 | 13,698 |
| C after P | 13,698 | 15,610 | 29,308 |
| P reopen | 13,698 | 0 | unchanged |
| C reopen | 15,674 | 0 | unchanged |

The two pins occupy 64 binary bytes. The compressed P and C declarations
occupy 13,634 and 15,610 bytes. The uncompressed commands are rebuilt
locally and compared with the [earlier native receipts](../cell_matrix_relay/records/relay-1/result.json).
The table excludes OS metadata, SQLite files, code, diagnostics, process
arguments and transport wrappers. Commands between the local adapter
and native child still contain the whole declaration.

## Four-device evidence and ordering

The same three source devices read the previously installed lines from
relay rounds 1 and 2 respectively. Sites 0, 1 and 2 used Linux, macOS
and Linux. A fourth Linux device used a new receiver directory per run
and the unchanged V10b reader from `7f00287d`. The controller and jobs
shared one operator. The role assignments come from the operator.
The recorded digests and times cannot certify hardware identities.

The original controller clock, six source receipts and all receiver
receipts are stored under `records/matrix-phase-b1` and
`records/matrix-phase-b2`. The sources needed no new installation.
The checker matches each reopened lane to its original site inventory,
matches every phase command, TCV2 pin, selected snapshot and typed
result to the earlier reader observations, and validates exact store
continuity between all adjacent processes.

| Job interval in ms after controller start | b1 | b2 |
|---|---:|---:|
| Three P source jobs, enclosing interval | 0–5,774 | 1–11,812 |
| P load | 5,868–12,545 | 11,933–20,905 |
| P reopen before requesting C | — | 21,207–34,015 |
| Three C source jobs, enclosing interval | 12,794–26,526 | 34,230–57,964 |
| C load | 26,619–31,020 | 58,722–82,787 |
| P reopen | 34,247–41,613 | 83,232–89,568 |
| C reopen | 49,830–54,275 | 90,121–98,279 |

The first C request followed the completed P job by 249 ms in b1 and
the optional P reopen by 215 ms in b2. The timing evidence describes
what reached this new workflow. It cannot establish that the host had
never seen these public bytes in another experiment. The jobs took
54.275 s and 98.279 s from the controller's starting timestamp.
These are `Date.now()` intervals covering job dispatch, queueing, relay,
local work and intervening gaps. Overlapping source intervals are counted
once. The logs' `sent` and `output` counters include orchestration
representations or runner output. Neither is used as network traffic.

Inside the receiver, the sum of separately timed routines was 561.847 ms
for b1 and 1,362.907 ms for b2. The corresponding sums for native
process invocations, output parsing and immediate checks were 452.092 ms
and 803.477 ms. These monotonic durations were measured within each job.
Each of the nine native selections checked the complete 1,573,202-byte,
101-piece version and read all 393,216 F32 values. P filled a logical
1,581,395-byte cache. C raised that to 2,111,730 bytes, 134 pieces and
10 manifests. The C inputs were only 33 new pieces in both runs.

**Initial checker failure.** The four-step checker first applied to b2
omitted the real intermediate process logged in `pregate.json`.
That skipped a change in aggregate cache file lengths from 1,708,136
to 1,695,744 bytes. Its direct comparison of the P output inventory
to the C input correctly failed. During this intermediate P reopen
the native logical cache remained at 1,581,395 bytes, 101 pieces and
five manifests. The checker now verifies all five steps, keeps exact
physical inventory equality across every handoff, and confirms that
the skipped comparison still differs. File lengths alone do not
determine the cause of a change in physical storage.

The before and after arrays contain cache file count, summed file lengths,
allocated file bytes from block counts, control file count and summed
control lengths. The six timing entries cover startup and saved pins,
incoming lines or stored declaration, validation and command creation,
binary reading and staging, reader invocation and checks, then cleanup
and stored declarations. The native invocation is a fresh process.
There is no persistent model session or external connection in this adapter.

## When deferral saves body traffic

For this fixed encoding, 82.28% of the C line bytes are its base64
metadata. Let d be the fraction of P requests that never need C.
With the same preexisting root as the earlier relay, one fixed 64-byte
ASCII CID and one body leg, expected traffic for the staged inputs is
`30,836 + 64 + (1 - d) * 25,304` bytes. Compared with sending 56,140
body bytes eagerly, the staged transfer saves bytes if
`d > 64 / 25,304`, about 0.253%. If each body crosses two legs but CID
is supplied once at the receiver, that threshold is about 0.126%.
At d equal to zero both paths send every line and the phased route
costs 64 additional ASCII characters. This conditional calculation
excludes wrapper and receipt bytes, startup work, retained state and
controller latency. Neither run estimates d.

## Replay

Keep the sibling matrix relay, matrix switch and their public fixture
dependencies. Use Linux and Python 3.10 or newer. The local rehearsal
imports no native program. It runs five fresh processes in an isolated
directory, reading P once more before the C lines are even opened by
the coordinator. Its file cache holds 101 then 134 distinct raw pieces.
Every read consumes all three tensors through the Python projection.

```sh
python3 -B check.py
work=$(mktemp -d /dev/shm/matrix-phases.XXXXXXXX)
python3 -B replay.py "$work/run"
python3 -B check.py --replay "$work/run"
```

The receiver alone needs `phase.py`, the unchanged
`../cell_matrix_relay/restore.py` copied alongside it and optionally the
existing public V10b reader. The phase worker has no generator dependency.
For four independent job calls, use an absent STATE inside an isolated
work area. The P request can accept its three lines in any order.
Collect only P replies before its process returns. Request C afterward.
Use the earlier source worker's `read` subcommand and retain the first
line of each response. Each phase prints one JSON record.

```sh
ROOT_ID=fb9f4db8d6422e6c720dfe8bf2dd8eb2dd23bcf204f3327067a73b4e9dab6b46
CID=620265514963d4bf92b30611301b5ca28ec75b8454343b0c45c29e1d77197280
cat 0P.json 1P.json 2P.json | python3 -I -B phase.py parent "$STATE" "$ROOT_ID" "$CID" --reader "$READER" > parent.json
cat 0C.json 1C.json 2C.json | python3 -I -B phase.py child "$STATE" --reader "$READER" > child.json
python3 -I -B phase.py read-p "$STATE" --reader "$READER" > read-p.json
python3 -I -B phase.py read-c "$STATE" --reader "$READER" > read-c.json
```

For b2, after the parent finishes and before collecting C replies, run
the following separate request and preserve its receipt.

```sh
python3 -I -B phase.py read-p "$STATE" --reader "$READER" > pregate.json
```

Check the four or five native receipts using `python3 -B check.py --native DIR`
from this directory. The checker requires the original public binary
digest and verifies the same full version, selected snapshot, session
charges, persistent transitions and all three F32 digests as the earlier
four-device relay. The script stages only the incoming pieces under
the native reader's input directory, then removes those temporary
files after a successful read. Reopens use the retained cache without
a payload directory. The persistent pins and declarations are local
owner inputs. No CPV4 is issued. The experiment covers normal exits.
It provides no atomic failure recovery, authorization, public discovery,
independent operator guarantee or measured WAN throughput.
