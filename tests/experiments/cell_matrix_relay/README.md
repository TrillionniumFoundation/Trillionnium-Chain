# Six files for a public parent and incremental child

**Two four-device relays completed 12 native loads.** Three source
jobs supplied different pieces to a fourth machine through the existing
operator job channel. The receiver selected the original parent, switched
to the child with 33 new pieces, reopened both, and loaded the child
again in a separate empty cache. Each complete selection consumed all
393,216 F32 values. A separate one-machine Python rehearsal records the
same files and typed outputs without invoking the native reader.

The [matrix switch](../cell_matrix_switch/README.md) parent P and original
child D are labeled P and C here. Each complete version has three
128 by 1,024 F32 matrices, composition rules and a runtime file. The
child replaces exactly 16 pieces of each of the last two matrices and
one runtime piece. The parent contains all 101 original pieces. The
child transfer contains the 33 replacements. Together the raw union
contains 134 distinct pieces and 2,097,520 bytes.

## What each source holds

For zero-based file f and piece j, the assigned site is
`(f + j) % 3`. All sites supply pieces from the same matrix files.
No source needs any other site's pieces. Each packet also contains a
contiguous third of its version's compressed declaration. Parent and
child declarations are 41,334 and 53,648 decoded bytes. For each one the
receiver joins sites in numerical order and decompresses once.

| Site | P pieces | P raw B | P line B | C pieces | C raw B | C line B | Index B | Stored B |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | 34 | 524,420 | 10,312 | 11 | 180,224 | 8,452 | 497 | 19,261 |
| 1 | 34 | 524,406 | 10,292 | 12 | 180,254 | 8,520 | 497 | 19,309 |
| 2 | 33 | 524,376 | 10,232 | 10 | 163,840 | 8,332 | 496 | 19,060 |
| Total | 101 | 1,573,202 | 30,836 | 33 | 524,318 | 25,304 | 1,490 | 57,630 |

These are logical file lengths. A site keeps its two lines as P.json
and C.json, plus index.json. The supplied worker needs no original
generator, release library, other lanes, credentials or sockets.
The site reads its index twice when serving both lines. The three sites
together therefore read 59,120 file bytes. A line contains the site,
phase, common root and two base64 fields. The data field is a zlib stream
of file number, piece number, two-byte big-endian length and piece bytes.
Both indices occupy one byte each. All lengths include the final LF.
The fixed synthetic pattern compresses exceptionally well. These ratios
do not predict trained model traffic.

The six bodies cost 56,140 bytes per leg. Sending them to sites once,
returning them to a coordinator once and writing the returned bodies to
a receiver once accounts for 168,420 body bytes. The two relay legs
after provisioning alone cost 112,280 bytes. Count the 64 ASCII hex
characters for the root separately when supplied as an argument. The
recorded local replay additionally captured 1,743 bytes of generation
output, 4,014 site receipt bytes and 4,709 receiver report bytes. Report
lengths vary. The local coordinator wrote the last leg to files. Its
subprocess stdin and stdout total was 122,746 bytes. These are
application counts. Script delivery, provider job wrappers, process
arguments, logs, transport framing and retries require separate accounting.

Unlike the earlier [striped copy](../cell_v10b_striped_copy/README.md),
this layout sends each original matrix piece once and requires all
three lanes. It adds no erasure coding or single-site tolerance.
The exporter holds both full versions, and the coordinator can see
all six lines. The protocol cannot prove independent custody.

## Four-device observations

The two runs used the same devices under one operator. Sites 0, 1 and 2
used Linux, macOS and Linux respectively. A separate Linux receiver used
the previously built V10b reader from the matrix switch at candidate
`7f00287d`. Its recorded binary SHA-256 is
`032a31231d54dc22de272425150a23ee5a830e856a0d3cb3c10653b72022f04f`.
Role labels are retained. Device identifiers, host paths and job scripts
are excluded. The operator supplied the role mapping. The receipts alone
do not authenticate the physical machines.

The coordinator installed both packets at each site, then started fresh
read jobs after that site's installation returned. The P and C reads
could overlap. It relayed the exact returned lines to the fourth device.
Each run produced three installation receipts, six read receipts, the
controller clock and a receiver result. All six returned lines in each
run matched the retained export byte for byte. The common bodies are
stored once under `records/export`. The two native runs have separate
receipts under `records/relay-1` and `records/relay-2`.

| Coordinator interval in ms | Run 1 | Run 2 |
|---|---:|---:|
| Export | 307 | 394 |
| After export to first source dispatch | 382 | 358 |
| First install dispatch through last source reply | 19,784 | 16,513 |
| Last source reply to receiver dispatch | 364 | 2,552 |
| Receiver job dispatch through return | 3,173 | 5,280 |
| Entire window | 24,010 | 25,097 |

These disjoint intervals use the controller's `Date.now()` wall clock
at millisecond resolution. They include job scheduling, queues, remote
calls, staging and coordinator work. The checker verifies each source
job's ordering within the window. Adding the durations of all overlapping
jobs would double count time. The clock's `sent` field counts JavaScript
string length in the orchestration code. Its `output` field can include
tool and runner text. Both are excluded from transfer byte totals.

| Receiver measurements in ms | Run 1 | Run 2 |
|---|---:|---:|
| Whole local restore routine | 582.308 | 578.986 |
| Python projections, six reads | 251.564 | 258.913 |
| Native processes, six reads | 291.998 | 287.709 |
| P initially empty | 53.382 | 57.055 |
| C after P | 48.054 | 58.871 |
| C reopen | 54.389 | 39.303 |
| P reopen | 42.387 | 38.201 |
| C in separate empty store | 53.273 | 54.813 |
| C reopen in second store | 40.513 | 39.465 |

The last six rows partition the native-process row and include per-process
startup and exit. The receiver routine also covers reading the inbox,
reassembling, checking inputs, reading the binary, staging and cleaning its
temporary data. Preassembled lines are present at the start of that timer.
All receiver measurements use its own monotonic clock. In both runs the
controller window greatly exceeded local loading time. The job route and
small synthetic workload do not isolate link speed, saturation or a
general performance advantage of warm reads.

For the two real relays the application body count remains 56,140 bytes
per leg per run. Each run's six receipt-checked lines crossed the three
logical legs above. Actual site receipts total 4,010 and 4,009 bytes
respectively, and each retained receiver result is 10,237 bytes. The
controller clock files are separate records. No physical network byte
counter or release authorization was involved.

## Local verification

Keep the sibling matrix switch and its listed public dependencies. Use
Linux and Python 3.10 or newer. No third-party package is needed.

```sh
python3 -B check.py
work=$(mktemp -d /dev/shm/matrix-relay.XXXXXXXX)
python3 -B replay.py "$work/repeat"
python3 -B check.py --replay "$work/repeat"
```

The default check verifies both four-device captures, then the local
rehearsal. The last output line describes the selected rehearsal or
external receipt. The two relay lines report the native runs separately.
The checker pins the scripts and archived inputs, derives all original
bytes independently from the public matrices, checks line digests,
site inventories, miss and read counts, verifies the selected F32 values
against the reference and checks the local stage timings. Replays may
have different times and a different zlib build. The replay checker
regenerates packets with its local zlib. For remote records using a
different build, supply the six actual returned lines with `--inbox`.

The one-machine rehearsal coordinator clock spans 2.312 s from generation dispatch
through receiver process exit. The receiver measured 1.137 s internally,
including 18.856 ms of declaration, lineage and payload checks and
1.069 s of Python projections across six loads. The observer has a
single run per order. The rehearsal involved no remote jobs. The generation step builds the sibling catalog
including its local alternatives and exports only P and C.

## File job interface

1. From this directory create a new export. A coordinator measuring
   total time can start a single local clock immediately before this
   command. The output includes all six lengths and digests and their
   common content identifier.

```sh
python3 -B export.py "$work/export"
ROOT_ID=fb9f4db8d6422e6c720dfe8bf2dd8eb2dd23bcf204f3327067a73b4e9dab6b46
```

2. Supply each job with `source_site.py` and just its own two lines.
   In an otherwise empty working directory set I to 0, 1 or 2. Install
   accepts two LF-terminated lines in P then C order and creates a
   previously absent directory. It flushes files and the directory.
   Each read starts a new process. The first stdout line is the exact
   original packet and the second a separate receipt.

```sh
cat "${I}P.json" "${I}C.json" | python3 -I -B source_site.py install stored "$I" > install.json
python3 -I -B source_site.py read stored "$I" P > answer-P.txt
python3 -I -B source_site.py read stored "$I" C > answer-C.txt
```

3. At the receiver save the **first** returned lines with their LF as
   `0P.json`, `1P.json`, `2P.json`, `0C.json`, `1C.json` and `2C.json`
   under INBOX. Save the three install receipts and six second lines
   separately as nine rows in SITES. Order is immaterial. The receiver
   needs only `restore.py`, INBOX, ROOT_ID and optionally the public
   reader from the matrix switch. OUT must be a new file.

```sh
python3 -I -B restore.py "$INBOX" "$ROOT_ID" "$OUT" --reader "$READER" --temp /dev/shm
```

   Omit the reader option for Python alone. The same JSON is printed
   and written. Stop the coordinator clock after the result arrives.
   Separately retain dispatch, arrival and receipt lengths from that
   same coordinator clock. Source and receiver fields `elapsed_ns`
   use their own monotonic clocks. UTC fields are for local context.
   Cross-machine UTC subtraction has no verified precision here.

4. Back in this directory, check the returned site and receiver records.
   The native option requires the exact previously archived V10b
   executable digest. Omit it for a Python-only observation or an
   independently rebuilt executable. The checker validates native
   results whenever the report contains a binary digest.

```sh
python3 -B check.py --sites "$SITES" --restore "$OUT" --inbox "$INBOX" --native
```

The receiver has no fixture-generation dependency. It checks the joint
declaration identifier, parent root, original version and snapshot pins,
per-piece and file contents, and reads all 393,216 F32 values in each
step. The first store receives P, then only C replacements, then reopens
C and P without additional payloads. A separate empty store receives
all 101 pieces for C reconstructed from the six lines, then reopens C.
Cold here describes the initially empty application cache. The inbox
already holds both transfers. A cold C read still depends on the 68
unchanged parent pieces. The optional native subprocess receives
only the pieces needed by its current step in its payload directory.
Earlier staging files and the Python store remain on the same machine.

The receiver reuses public metadata and local pins. It issues no CPV4,
validates no new grant and demonstrates no activation, FinalUse,
operator identity, continuous retention, power-loss durability, public
discovery or live decentralized service.
