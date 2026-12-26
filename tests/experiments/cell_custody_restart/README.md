# Recovering a retained synthetic release when the original peers are gone

**Result.** All 16 fresh processes recovered the five files from independent
copies of a closed TCA3/TCR1 store. The eight with a fresh local owner
statement reproduced the original inference exactly. The other eight also
reconstructed the original TCV2 and CTS1, but four lacked a current grant
and four had only an expired one. None of those eight ran inference.

This synthetic Linux experiment exercises public M09 interfaces from
Trillionnium-Chain `660e56ddb933c9a30740599d86ea932d07dc6f5e`.
It uses one host, fresh processes, separate working directories and new
files with distinct device/inode pairs. Copying a cleanly closed image on
one host is narrower than a portable backup guarantee. These processes
share a filesystem and trust domain. They do not model independent
operators, live SQLite backups, crashes, an operating-system sandbox,
a production clock, Hepta FinalUse or consensus activation.

## Check and replay

Keep the sibling directories `../cell_dht_pinned_retrieval/` and
`../cell_typed_inference/` in place. From this directory, Python 3.10+
and its standard library can check the retained evidence without sockets.

```sh
python3 -B verify.py
```

The verifier independently builds the TCA3 contract wire, both catalog
events and CVA3 floor, the full aligned payload arena, the five source
objects, the original TCV2 and CTS1, all typed numerical outputs and both
ends of each owner's message ledger. It verifies file and probe digests
and checks 19 native sources when the source checkout is present. For the
SQLite files it checks their reported inventory and page geometry. The
actual Rust reopens check native schema, state, allocation and catalog
identity. The retained records contain public fingerprints without signing
material or raw signatures. Re-execution is required to exercise the
signature and store implementations.

For a fresh native run, use Linux, Rust 1.95.0, Python 3.10+, loopback
sockets, Unix socket pairs and cached locked Cargo dependencies. Run
`bash scripts/project-preflight.sh` from the project root first. Then run
from this directory with a new output directory.

```sh
python3 -B run.py --out replay
python3 -B verify.py replay
```

The default path uses a temporary isolated build with Cargo offline,
locked and single-job. The retained run used the following lower-disk
alternative with the matching baseline `tmp/libm09_0.rlib` and the
`release/deps` libraries and dep-info from `cell_contention_profiles`.
The fresh Cargo build path was not run for these records.

```sh
python3 -B run.py --cached-target "$CARGO_TARGET_DIR" --out repeat
python3 -B verify.py repeat
```

The runner copies the earlier external typed experiment into a temporary
module, adds an include for `recovery.rs` and calls the original transfer
entry and typed routines unchanged. The native crate sources and existing
probe files remain untouched.

## Four independent restart paths

Four trials cover the same synthetic generation 3 and generation 4 child
weights as the typed inference experiment. The publisher reconstructs
the exact one-step updates with the prior Python oracle. This run
replays the resulting models and does not retrain them. Both heads use
a [4,1024] shared encoder, runtime divisor 1,024 and a pinned composition
file. The original and both permitted replays in each trial yielded 16/16
old-task signs. The normal update had 16/16 new-task signs and the small
update 8/16. The checker recomputed all 768 hidden values and 384 logits
from the four original and eight restarted evaluations.

1. A local development issuer receives only public release metadata. It
   creates a transient key, pins the public CPK2 roster and signs sequence
   1 for the complete TCV2 with validity [110,180). The private seed never
   leaves the issuer. The roster lifetime is [100,250). All clock readings
   are synthetic.
2. Five native TCP seed processes and two UDP discovery fixtures serve
   each cold release. The native consumer verifies complete CPV4 at 122.
   All seed processes exit, both UDP fixtures close and their directories
   are removed. At 123 another process rechecks CPV4 and reads every
   coefficient through the typed M09 snapshot. It reserves and acknowledges
   one complete TCA3 duty with a TMA1 tensor plan. The original CVA3
   anchor is saved separately. The storage lease spans synthetic heights
   [10,200), and inventory uses height 20. Heights are separate from CPV4
   times. The fixture has no settlement or funding claim.
3. After the writer exits, the runner requires exactly three regular
   retained files, including no live WAL or SHM sidecars. It makes four
   byte-identical copies with distinct inodes. No receiver CAS, standalone
   TCV2, CTS1, magnet table, cached grant result or resident selection is
   copied. Each target gets independent owner expectations, an external
   floor and the public roster. Only the expiry control gets the historical
   grant. The source CAS, original retained directory and issuer publication
   file are then deleted. The issuer keeps public metadata in memory.
4. Every target begins a fresh process with a new CAS showing zero bytes,
   zero chunks and zero manifests. The native store opens against the
   external CVA3, reads the original duty and checks the owner-supplied
   loader pins, target generation, version and model root. It calls
   `populate_cache` for the acknowledged operation. Each resulting CAS
   contains 18,465 logical bytes in six chunk rows and five manifest rows.
5. Two online targets receive only a preconnected trusted local Unix
   socket as their authority channel. The full and grant-only order is
   reversed for each model on its second trial. The same issuer signs
   sequence 2 at 180 and sequence 3 at 181, each ending at 230. Requests
   name the exact TCV2 and CTS1. The consumer checks the independently
   expected sequence, time, full roster, loader and content pins. Both
   routes call `verify_cached_at_with_pins` and `content_at` under a
   bounded read budget. They create fresh revision-1 selections and use
   the same typed forward computation as the original.
6. The issuer exits. Its endpoint closes and the two online directories
   are removed. Both offline targets start with closed inherited channels
   and standard input connected to the null device. At 182 the missing
   statement case stops in the caller before an authorization attempt.
   The expiry control submits the original signed grant against its last
   known sequence 1. Native CPV4 refuses it with `PQ content lifetime`
   before a new authorization scan. The stale sequence is never treated
   as proof of a current owner view.

| Route | Original peers | Authority IPC B | Metadata reconstruction scans | Successful CPV4 scans on restart | Inferences |
|---|---|---:|---:|---:|---:|
| Fresh metadata and grant | Closed | 12,903 | 0 | 1 | 4/4 |
| Fresh grant and local reconstruction | Closed | 5,805 | 1 | 1 | 4/4 |
| Offline with no statement | Closed | 0 | 1 | 0 | 0/4 |
| Offline with an expired statement | Closed | 0 | 1 | 0 | 0/4 |

IPC and scan columns are per restart. The table's inference column counts
all four trials of each route. The offline cases deliberately reconstruct
metadata to isolate availability from permission. A service could decline
missing authorization before spending those resources. This experiment
does not address independently provisioned, currently valid offline
authority or a policy for learning withdrawals while disconnected.

## What survived and what had to be supplied

All sizes in this table are bytes per copy for this exact fixture.

| Item | Size | Function |
|---|---:|---|
| `objects/payload.arena` | 36,864 | Five independently aligned slots containing 16,732 payload bytes |
| `objects/retention.sqlite` | 28,672 | Physical obligations |
| `versions.sqlite` | 32,768 | Catalog with a 6,121-byte TCA3 contract, TCV1, TMA1, loader terms and history |
| Independent CVA3 floor | 44 | External lower bound on the original catalog |
| External expectation JSON | 739 | Operation, generation, model and environment IDs, root and three release pins |
| Independently supplied CPK2 | 2,047 | Full local authority pin, checked against each fresh reply |
| **Total before the disposable CAS** | **101,134** | **98,304 retained file bytes and 2,830 trusted input bytes** |

The totals use regular-file lengths and exclude directory entries,
filesystem metadata, code, runtime and the newly populated CAS. The
expiry control adds 3,573 bytes for its earlier grant. The independent
operator must also supply the correct store configuration, application
profile, required roles, composition index and profile, network, parameters,
current clock, owner state and execution environment. These are fixed in
the fixture. The file list is a sufficient set of inputs for this
experiment, with a separate current authorization requirement.

The exact arena reservation for this unshared five-slot layout is
`4096 × sum(ceil(file_size / 4096))`. Sizes 16,460, 86, 86, 55 and 45
give nine pages. The same per-object alignment applies to other inputs
under this profile. SQLite page counts and the envelope sizes are
observations for this fixture.

The contract holds the complete TCV1 and tensor plan. With matching
external pins, composition index 3 and profile, the caller reconstructs
CTS1 through `CellReleaseSnapshotV1::new`. It reconstructs TCV2 from
the actual material with `CellVersionContentV2::capture_cached`. The
reconstructed value must match the pre-existing owner commitment. No
capture output supplies its own expected pin. The generated bytes match
the publisher's 3,492-byte TCV2 and 3,606-byte CTS1 by full digests in
all 12 reconstructions. Neither capture nor snapshot creation grants use.

## Costs and time limits

Every owner request is 145 bytes including framing, mode, time and the
two complete commitments. A fresh reply costs 5,660 bytes including the
complete 2,047-byte CPK2 and 3,573-byte CPV4, current sequence, time and
framing. Full replies add 7,098 bytes of raw metadata. Local reconstruction
therefore saves 55.01% of this particular uncompressed IPC exchange. It
requires another complete 16,732-byte, six-chunk scan. The caller allocates
one original cumulative two-scan session for reconstruction and verification
and a single scan for the full route. No retry resets that allowance.

Four source downloads used 40 UDP queries and 20 TCP fetches with 77,772
received and 7,508 sent application bytes, including 66,928 payload bytes.
The original local roster and grant setup added 5,632 bytes per trial.
The restart exchanges totalled 51,612 bytes for full replies plus requests
and 23,220 bytes for grant-only replies plus requests. They transferred
zero weight bytes. File copying, process pipes for fixture setup and
results, local SQLite work and network headers are outside those channel
figures. Sixteen successful CPV4 scans and twelve capture scans together
reserved 468,496 logical payload bytes. Their logical limits do not measure
physical I/O, memory footprint or throughput.

An available statement's time window ends no later than the earliest of
its expiry, key expiry and scheduled revocation, subject also to fresh
owner policy. At the original evaluation time 123, sequence 1 has at most
57 logical ticks remaining. Even uninterrupted storage cannot extend this
window. If each future grant covers at most L ticks and the initial
remaining window is R, a horizon of H ticks requires at least
`ceil(max(0, H − R) / L)` additional grants. This necessary bound assumes
continuous authority and timely renewal. No positive offline freshness
period follows from it. In this experiment the last fresh grant ends at
230 and no authority beyond that time was exercised.
