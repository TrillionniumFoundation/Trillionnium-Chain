# Measured cost of locating a single Cell

The V3 authenticated rendezvous API accepts one TCM1 manifest. The
[previous local model handoff](../native_fork_cell_v1/online/README.md)
uses known addresses and a persistent complete-version fetch. This experiment
isolates the cost of a separate, current lookup. The two APIs have different
scope and session framing. Their byte counts cannot be added to report a
measured integrated service.

## Reproduction

Run `bash scripts/experiments/discovery_cost_v1/run.sh` from the immutable
clean Linux checkout as an ordinary user. The script creates a private fresh
export and places one extra test inside the existing M09 test module. This
keeps the original peer limits, service lifetimes, epoch handling, temporary
test identities and file materializer. It leaves the result and logs in the
printed directory. The release library suite with that test passed 943/943
on one host with one test thread. The first development export omitted the
content graph fixture and failed to compile. The script includes the pinned
fixture tree. The unmodified TCP control passed before adding the experiment.

Each of eight deterministic byte sequences uses a fresh loopback provider,
a new cache, and zero, one, two or four directory services. Every directory
receives the same one provider advertisement. Zero selects the original
direct Cell API with the address already known. An immediate second read
uses the same store and a new output file. Every output is compared to
the original bytes. Four rotations put each arm once in each position at
every size. These local services share one machine, one provider, one IP
address and one clock. They supply no evidence for operator independence,
public discovery, one-loss availability, or WAN throughput.

[Observed rows](measured.jsonl) are the first successful isolated cohort.
The subsequent full suite reproduced all counters with new timings.
The rows retain the rotation number, position, size, manifest ID and number
of directory services. Each announcement contains the observed cost tuple
and duration in microseconds. The cost tuple gives connections, response
bytes, reserved verification slots and signing calls. Each cold and warm
read gives the total tuple, discovery cost tuple and duration in microseconds.
The total tuple gives connections, response bytes, distinct downloaded
bytes, cached positions, downloaded positions and suppliers. Service rows
give connections, verification slots and signatures per directory over its
announcement and two reads. Slot counts describe accounting, not CPU time.
The measured intervals exclude fixture preparation, server setup and the
extra file comparison. Run `python3 -OB scripts/experiments/discovery_cost_v1/analyze.py`
for medians over four observations per condition. Timing is descriptive.

## Single-record accounting

[The independent reader](analyze.py) rebuilds each ordered manifest from
the fixture bytes, checks its ID and derives each exact response count.
With payload size N and m distinct 16,384-byte chunks including a final
short chunk, the TCM1 length is 230 + 36m for this family name. Cold data
responses take N + 239 + 45m bytes, including the manifest and m + 1
nine-byte headers. Warm reads need no data responses. The discovery
subset is already included in the fetch totals.

| Directory services | Cold response at 1,028 bytes | Cold response at 524,288 bytes | Warm response at either size | Client lookup verification slots per read |
|---:|---:|---:|---:|---:|
| 0 | 1,312 | 525,967 | 0 | 0 |
| 1 | 8,250 | 532,905 | 6,938 | 2 |
| 2 | 15,188 | 539,843 | 13,876 | 4 |
| 4 | 29,064 | 553,719 | 27,752 | 8 |

A single reply adds 28 + 1 + 3,600 + 3,309 = 6,938 bytes per directory.
An announcement receives 3,369 bytes separately. Over 256 reads we observed
13,189,552 response bytes including 3,108,224 discovery bytes and
10,019,776 downloaded payload bytes. The 224 announcements received
another 754,656 bytes. These are application replies only.

For successful single-round exchanges the native encoder implies 319
request bytes per lookup, 7,228 per announcement and 37 per data object.
These sizes are derived from the encoder, without packet capture. The
extra two-way application cost per lookup per directory is 7,257 bytes.
The one-time announcement adds 10,597 per directory in this experiment.
No TCP framing, retries, packet loss, unrelated service traffic, peer
discovery outside the pinned roster or authorization of model use is
included. The native sources are [discovery](../../../trillionnium/crates/trnm-data-availability/src/cell/discovery/pq/auth.rs),
[transport](../../../trillionnium/crates/trnm-data-availability/src/cell/network.rs)
and [manifest](../../../trillionnium/crates/trnm-data-availability/src/cell/manifest.rs).

For the smaller Cells this motivates testing grouping under a fixed
version and measuring newly downloaded bytes whenever a member changes.
A cache hit cannot establish a current provider authorization. A grouped
design must preserve independent context checks, expiration and revocation.
