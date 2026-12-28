# Resolving a local model again after each native tip change

Run `bash scripts/experiments/native_fork_cell_v1/run.sh --online` at a
clean Linux checkout. The additional test uses the [same public
control](../README.md) and the original serialized Node owner. All serving
addresses are loopback. Node, provider and receiver stores are separate.
The new test consults the active Node immediately before classification,
including after each of three cold Node reopens. It reads a known local
catalog and rejects missing and ambiguous selections. No network directory
or remote current-use authority is assumed.

The tuple used for local selection includes the native tip, local generation,
release, artifact and complete TCV1 commitment. Each read opens the local
receiver again, verifies the version, prepares it in RAM, drops the database
and checks the current tuple before consuming it. A second check follows
classification. The local owner is serialized. No distributed lock or
authorization of an external effect follows from these comparisons.

| Native observation | Local behavior |
|---|---|
| First paid snapshot, generation 76 | Three receivers load the first version |
| New tip, generation 128 | Old handle refused even though model bytes agree. Fresh selection succeeds |
| Second paid snapshot, generation 204 | The first version alone has no match. All receivers load the second |
| Competing branch reaches equal work | The second version stays selected |
| Competing branch becomes heavier, generation 205 | Both prior tuples are refused. New reads restore first-generation predictions without network access |

## Byte accounting and a restricted minimum

There are four mandatory chunks per version. The 52-byte descriptor and
3,644-byte prefix start on provider 0, the 1,028-byte varying range on 1
and the 3,084-byte suffix on 2. Each chunk gains a second copy on the next
provider cyclically. The second version only adds a new 1,028-byte range.
Manifest copies are held everywhere. Data replication is via local verified
store writes. All nine subsequent downloads use the original persistent
V3 TCP protocol.

For any mandatory uncoded chunk, a single copy would be lost if its only
provider were absent. Therefore surviving every single omission requires
at least two copies of every distinct required chunk. Conversely, two
distinct holders per chunk guarantee coverage by every surviving pair.
The lower bounds for total stored payload are 15,616 bytes for the first
version and 17,672 bytes for both together. The observed placement attains
both. This excludes manifest bytes, framing, disk pages, caches and repair
traffic. It assumes direct copies, fixed boundaries and no regeneration.
It gives no optimality claim for encoded storage or balanced per-node load.

The Python reader enumerates all 7^4 nonempty placements and finds 81
minimum-payload assignments. Rust separately reads the actual stores for
each of the eight holder subsets. The number of complete subsets increases
from one to four. No individual store has a complete version. These counts
are deterministic and do not imply equal outage probabilities.

| Acquisition per omitted provider | Connections | Requests | Payload | Response bytes |
|---|---:|---:|---:|---:|
| Cold first | 2 | 16 | 7,808 | 9,012 |
| Cold second, empty database | 2 | 16 | 7,808 | 9,012 |
| Warm second, known surviving donor | 1 | 5 | 1,028 | 1,863 |

The experiment omits each provider in turn by excluding its address.
This models a known absence. It does not measure time to discover an
outage or repair after a lost connection. The warm case relies on a known
chunk holder and all local shared chunks. The one-connection improvement
over the earlier three-way query saves 20 response bytes and two requests.
A cold or changing directory may cost more than that saving.

The archived readback is `measured.json`. The first six-test execution
passed but strict Clippy rejected a range loop in the test module. The
successor enumerates the receiver paths directly. The result must match
the archived bytes exactly, including all three omission cases. Use
`python3 -OB scripts/experiments/native_fork_cell_v1/online/test_live.py`
for offline checks.
