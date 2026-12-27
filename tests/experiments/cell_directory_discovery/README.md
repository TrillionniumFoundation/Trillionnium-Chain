# One directory entry, two complementary snapshots

With one known loopback directory and a four-byte collection name, a new
reader found replacement providers, reopened an earlier checkpoint and
completed generation 4. It immediately loaded 5, 7 and 4. A static reader
told only which original provider remained could make no further progress.
Giving that reader a new list of current endpoints restored the same path.

All transfers use TCP at 127.0.0.1 on one Linux machine. The directory,
providers and readers are separate local processes. The directory is a
trusted single point of contact with a volatile registration table.
This application experiment exercises discovery within that table.
It provides no public discovery, DHT, operator independence, authenticated
authority, consensus or native protocol evidence.

## Replay

Use Python 3.10+ with the standard library, Linux loopback and a small
writable tmpfs. Keep the two sibling directories
[cell_matrix_site_directory](../cell_matrix_site_directory/) and
[cell_matrix_weight_profiles](../cell_matrix_weight_profiles/). The
checker compares the saved event clocks, service ledgers, actual client
frames, previous file receipts and output digests without opening sockets.

```sh
python3 -B verify.py
work=$(mktemp -d /dev/shm/cell-lookup.XXXXXXXX)
nice -n 15 python3 -B experiment.py "$work/records"
nice -n 15 python3 -B experiment.py "$work/withdrawal" --kind normal32 --withdraw
python3 -B verify.py --records "$work/records" --withdrawal "$work/withdrawal"
```

All listeners bind only to loopback and request an ephemeral port.
The harness exchanges these values privately with its own workers.
No external endpoint or provider address is supplied to the directory
readers. Timings use one host's monotonic clock. Replays require enough
CPU time to meet the four-second leases. A missed deadline stops the
run. No system clock or lease is adjusted. Clock-independent bytes and
outcomes agreed in a separate replay.

## Schedule and controls

The providers use the previous three selected archives, with
16B for the repeating reference, TTPPBB for near-normal F32 and TTBPBB
for F16. Each has six releases and a map per release. A site stores
at most one of the three encoded roles per origin. Two different roles
are needed to decode an extent. Sites 0 and 2 cover origin 2, sites
0 and 1 cover origin 3. Only site 1 holds origin 4 in snapshot A.
Only site 2 holds it in snapshot B. All sites have complete maps.

Each trial rotates the order of three reader policies, running each
against the same live services. The static control receives the current
site list out of band. Locate receives one directory port, obtains
current endpoints and asks the providers for inventory. Cached receives
one directory port and obtains each live site's advertised inventory
with its endpoint. All modes fetch the current map from a provider.
Provider registration includes inventory in both directory modes.
Readers receive no source paths or model generator.

1. Start the directory and three A providers. Each registers its port
   and 56-byte inventory for four seconds. A cold client fully loads
   generation 2. A separate empty client requests 4, persists all
   complete pages and partial lane ranges, syncs and exits.
2. Providers 1 and 2 exit normally. Provider 0 refreshes before its
   first expiry. In the expiry series the controller waits past both
   old deadlines. A fresh reader sees site 0 alone and cannot extend
   its checkpoint. No traffic targets the retired addresses.
3. Two fresh listeners register the B inventories. A static reader
   given only the surviving original endpoint still waits. This extra
   control is outside the three matched schedules. The updated static
   reader gets all current addresses. A fresh empty client on B
   alone still cannot finish generation 4.
4. A new client in each mode reopens its A checkpoint under B. It
   completes 4 and requests 5, 7 and 4 with retained pages. Each of
   these four requests refreshes discovery and the selected map.
   The last read uses no new lane data.

Each policy has eight matched requests and five successful full reads.
The three waiting cases are A alone, the one-provider gap, and B alone
without retained content. Adding the extra static control gives 25
requests per trial. Across nine expiry and three voluntary withdrawal
trials, 180 complete reads and 120 expected deferrals occurred. All
36 resumed sequences completed, including every version switch.

## Discovery costs

Every exchange is a fresh connection with a four-byte length for
each direction. Requests include a one-byte kind and four-byte
collection name. L and V also carry the version. With n current
providers, L returns endpoints, site IDs and lease clocks in a framed
pair of 23 + 11n bytes. The inventory exchange I costs 69 B per
provider. V returns endpoints, lease clocks and the 56-byte inventory
in 23 + 66n bytes per pair. I, L and V together give discovery cost.
M adds 14 B to a map and D adds 22 B to a lane range.

| Eight matched requests | Discovery connections | Discovery B | Total F32 framed B |
|---|---:|---:|---:|
| Updated static list | 22 | 1,518 | 4,888,144 |
| Directory then providers | 30 | 1,944 | 4,888,570 |
| Directory with inventories | 8 | 1,636 | 4,888,262 |

Each matched F32 schedule reads 4,879,328 lane bytes. The repeating
and F16 profiles use 15,660 and 2,437,056 lane bytes respectively.
The F32 cold-start process medians over three expiry trials were
147.871, 137.262 and 145.386 ms in table order. Controller timing
includes launch, discovery, map acquisition, TCP transfer, decoding,
digest computation and process exit. Three runs give limited timing
evidence.

Each trial shares six registrations at 79 B each. Count the additional
474 B once per trial. For a standalone directory deployment include
the full registration expense. A static address update has no measured
distribution cost in this control. The two discovery strategies share
the same full inventory registrations. Cached discovery saved 308 B
relative to Locate over the eight requests. With a hypothetical
locator-only registration carrying a site ID in place of the inventory,
six registrations would be 330 B smaller. The inventory directory
would then save total bytes only above 330 / 14 provider appearances,
at least 24. This schedule has 22. That alternate registration is a
size calculation.

## Reopening the F32 checkpoint

| Request under cached discovery | New lane B | Total framed B |
|---|---:|---:|
| Cold version 2 | 1,475,804 | 1,476,806 |
| Version 4 on A | 1,480,020 | 1,481,291 |
| Version 4 with only site 0 | 0 | 897 |
| Empty reader on B | 1,480,020 | 1,481,291 |
| Resume version 4 on B | 4,384 | 5,435 |
| Version 5 | 131,672 | 132,869 |
| Version 7 | 307,428 | 308,644 |
| Back to 4 | 0 | 1,029 |

The checkpoint has 1,564,980 raw bytes, 4,384 partial lane bytes
and 23,082 bytes of control for a total of 1,592,446 B. The gap
and resume clients each read that entire file. Only decoded reference
hits and complementary encoded roles carry over. Each complete read
checks its selected map generation, rebuilds the byte stream and
matches the reference output digest in the checker.

## Expiry versus voluntary withdrawal

In the nine expiry trials, 2.431 to 3.601 s of registration time
remained after each normal A provider exit. No readers issued requests
in that interval. Site 0 renewed its lease. Residual registration time describes the gap
before scheduled cleanup. It gives no observations of actual reads
during that gap.

The three additional F32 trials send a 24-byte W exchange per retiring
provider. Each waits for a removal receipt before exit. A separate
lookup then observes the surviving site before the original deadlines.
Client outcomes and data amounts match the expiry trials. Across
three paired F32 runs, median time from the second old provider exit
to the first dynamic lookup returning just site 0 fell from 3,001.667
to 128.262 ms. Whole-trial medians were 5,693.205 and 2,835.622 ms.
The change includes the deliberate lease wait and intervening client
startup. It is a controlled scheduling comparison.

Each record retains relative nanosecond clocks, service readiness
durations, the directory's current site masks, caller transfer-finish
clocks, and application ledgers at both endpoints. A ledger row is
connection count, framed request bytes and framed reply bytes.
Across all 12 trials the checker accounts once for 2,298 connections,
110,160,381 application bytes and 109,902,348 lane bytes. Totals include
the extra static control, registrations and withdrawals. TCP/IP headers,
local control pipes, process arguments, archive staging and receiver
file reads are outside these totals.
