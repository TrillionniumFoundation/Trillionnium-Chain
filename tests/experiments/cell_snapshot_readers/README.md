# Concurrent typed reads after Cell retrieval and retained recovery

Six loopback rounds compose native M09 interfaces at
`660e56ddb933c9a30740599d86ea932d07dc6f5e`. Each round alternates
the order of two synthetic releases. Both the F32 tensor values and the
declared runtime bytes change. The results cover a local, typed byte
selection under simultaneous readers. No model was installed, activated
or executed. No Hepta FinalUse permission was requested or granted.

## Where the public path stops

The project boundary in `AGENTS.md` excludes activation and deployed
materials. The local project preflight passed for all 26 packages.
The following native boundaries also restrict what this fixture can prove.

- The M09 CPV4 verifier in
  `trillionnium/crates/trnm-data-availability/src/cell/pq/content.rs`
  checks a supplied owner view and actual content. The time-local
  observation at lines 219–245 requires later current-owner checks.
- The separate M15 role system in
  `trillionnium/crates/trnm-release-bundle/src/pq_release.rs` lines 1–14,
  39–55 and 390–438 requires independent trust, a fresh checkpoint,
  trusted time and a current publication for a Cell activation check.
  It specifies external durable recording and installation boundaries.
  The activation role is distinct from the publication role. I found
  no standard conversion of the M09 CPV4 readback into those credentials.
- `trillionnium/crates/trnm-pon-node/src/release_finality.rs` lines
  85–99 explicitly report both Hepta FinalUse and production activation
  as false even after certificate verification. The public SP27-03
  adapter at `trillionnium/crates/trnm-research-protocol/examples/sp27_03_authorization_adapter.rs`
  lines 1–7 does not dispatch an effect.
- `docs/development/specs/pon/CELL_ORDINARY_HOST_HANDOFF_V2.md` lines
  19–84 and 103–117 require the authorized host, an approved installed
  daemon for the ordinary v3 path, registered workspace and Fleet state,
  descriptor, resource grant, journal and independent FinalUse policy.
  That route describes its own content-cache or CPR2 inputs. The public
  fixture provides no such deployed owner or ordinary-task grant.

The probe therefore exercises the native local snapshot and retention
interfaces. It never writes production state or fabricates an upstream
receipt. The transfer, retention and reader scheduling are experiment
code outside the main crates.

## Workload and sequence

1. `materials.py` generates TCM1, TCV1, TCV2, TMT1, TMA1 and CTS1
   independently of the Rust decoder. Each model uses a real dense
   Safetensors file containing one 8,192-element F32 tensor. The first
   half contains 0.25. The second half is 2.0 for A and −3.0 for B.
   Each release includes a 64-byte rules file and a distinct 16,401-byte
   runtime payload. Its model closure and environment are pinned together.
   A and B are independently published versions, with no asserted
   evolutionary lineage.
2. An isolated issuer uses the existing public signing APIs to produce
   two current CPV4 grants with distinct transient development publishers.
   Both are valid for synthetic times [110,180). This permits explicit
   historical reads in the experiment without modeling a grant after
   withdrawal. The owner roster, sequence, times, CTS1 and both TCV pins
   are independent of the network. No private key is loaded or saved.
   Ephemeral public verification inputs and signed files are removed
   with each round. The recorded files contain no key material.
3. Five native TCP seed processes serve five distinct content topics from
   separate stores. Two Python loopback UDP fixtures return the next hop
   and the topic's supplying address. The caller allows only the seven
   exact loopback ports. Each version uses **two original work orders**
   under one deadline. The model and rules share six attempts, and the
   environment has three. Each missing file takes two UDP queries and
   one TCP fetch. Nine cold attempts exceed a single native V1 session's
   eight-attempt ceiling. Both budgets are fixed before I/O. There is no
   retry, refill or transfer of unused allowance. This is caller-side
   scheduling, with no change to native caps.
4. CPV4 checks the received CAS at time 120. All network processes exit
   and all seed directories are removed. A fresh process repeats CPV4
   at 121 and uses the real TCA3 owner to reserve and acknowledge both
   complete versions, including their tensor manifests. CTS1 pins remain
   separate. The caller keeps a CVA3 floor outside the store. All duty
   IDs and lease heights are synthetic M09 inputs. There is no M12
   funding or settlement claim.
5. The receiver CAS is deleted. Another process reopens against the
   saved floor and repopulates a new empty CAS from the physical arena.
   Both CPV4 scans repeat at 122. This is a clean restart. The floor is
   kept by the local fixture on the same host.
6. Each pool prepares real immutable mappings with `prepare_cached`.
   `select_local_release_snapshot` validates both closures, schema and
   rules. The first selection has revision 1. Both complete releases
   are then resident. The process-local selection and the retention
   journal are different owners. Neither is a deployed CURRENT pointer.

## Concurrent reading and capacity results

Four scoped Rust threads hold read guards and admitted CTS1 handles on
one native pool. Each checks all model, rule and environment bytes, every
tensor segment and four scalar positions. The main thread waits for all
four first passes, observes that an exclusive guard would block and lets
the same handles read again. All four exit before one exclusive switch to
revision 2. The original ticket subsequently fails selected admission.

The second wave opens two **new** explicitly pinned historical handles
and two current selected handles together. The former use
`admit_local_release_snapshot` and the latter use
`admit_selected_local_release_snapshot`. They repeat the same two-pass
checks while all four remain live. The experiment's external Rust
`RwLock` coordinates borrowing. It demonstrates writer exclusion while
readers are active. No borrowed handle crosses the switch. This does not
measure nonblocking handover, starvation or writer latency.

| Measured result | Per round | Six rounds |
|---|---:|---:|
| Concurrent reader handles | 8 | 48 |
| Complete reads by those handles | 16 | 96 |
| Excluded write attempts with four readers active | 2 | 12 |
| One-unit capacity refusals preserving readable selection | 3 | 18 |
| CPV4 full checks including the post-GC survivor | 7 | 42 |
| UDP queries / TCP connections | 10 / 5 | 60 / 30 |
| Downloaded payload bytes | 82,166 | 492,996 |
| Receiver socket bytes in / out | 84,938 / 1,945 | 509,628 / 11,670 |

Both directions ran three times. The first download was 49,307 bytes,
the second 32,859. The shared 16,384-byte tensor-file prefix and 64-byte
rules payload were reused. CPV4 checks reserved 2,070,894 bytes across
the six rounds. These scans are separate from transport and typed reads.
Socket counts exclude IP and transport headers, fixture control pipes
and local I/O.

| Resident pool state | Unique bytes | Unique chunks | References | Closures |
|---|---:|---:|---:|---:|
| First version only | 49,307 | 6 | 6 | 2 |
| First plus second model and rules | 65,765 | 8 | 10 | 3 |
| Both complete | 82,166 | 10 | 12 | 4 |
| Second only after explicit eviction | 49,307 | 6 | 6 | 2 |

Three additional pools lower one ceiling at a time to 82,165 bytes,
11 references or three closures. Staging the second environment failed
in all three cases. The old selection remained readable. The admitted
second model stayed charged until explicitly evicted. Both currently
selected closures refused eviction. The limits measure resident payload
and mapping counts, excluding allocator overhead, transient buffers and
process RSS.

The physical arena allocates each of the six manifests separately with
4 KiB alignment. Here the nominal 122,880-byte capacity is fully used.
The older lease expires at synthetic height 100, the other at 200.
At height 100, expiry alone leaves both versions protected. Explicit
retirement removes the first duty from the active set. Its 61,440 bytes
remain allocated until the three physical objects are retired. Occupancy
then falls to 61,440 bytes, while cumulative initial copy accounting stays
at 98,614 bytes. The surviving version is restored into another fresh CAS
and independently rechecked with CPV4 at time 123. Lease heights and CPV4
times are distinct inputs.

## Verification and replay

Keep this directory beside
[`cell_dht_pinned_retrieval`](../cell_dht_pinned_retrieval/README.md).
Run the standard-library checker from this directory with Python 3.10+.

```sh
python3 -B verify.py
```

It checks all three recorded pairs, recomputes the independently framed
pins and byte unions, compares opposite socket ledgers, reproduces tensor
and whole-file digests and verifies each capacity transition. Log checks
cannot attest to execution. For actual native replay use Linux with
loopback TCP and UDP, a matching checkout and Rust 1.95.0. Follow the
project preflight before building from a development checkout.

```sh
(cd ../../.. && bash scripts/project-preflight.sh)
python3 -B run.py --cached-target /path/to/retained-target --out repeat
python3 -B verify.py repeat
```

The measured path links the prior seed probe and the new reader probe
sequentially against the original `tmp/libm09_0.rlib` and its matching
`release/deps` files including `.d` inputs. With a full source checkout
and previously cached dependencies the alternative command
`python3 -B run.py --out repeat` uses isolated locked offline Cargo builds
with one job. This larger build path was not run here. Output directories
must be new.

`records/metadata.json` binds the inputs and the three paired JSONL files.
The compact arrays used by the verifier have the following field orders.

| Record | Ordered fields |
|---|---|
| Member | component slot, manifest, UDP route, supplier port, cached chunks, downloaded chunks, downloaded bytes |
| Session | UDP queries, TCP attempts, received bytes, sent bytes, complete member reads |
| Authorization | model generation, test time, scans, reserved bytes, reserved chunks |
| Cache | logical bytes, chunk rows, manifest rows |
| Inventory and GC | catalog generation, active versions, expired active versions, occupied bytes, retired occupied bytes, initial copy bytes, historical objects |
| Resident pool | unique bytes, unique chunks, references, closures |
| Typed read | model generation, SHA-256 of model file followed by rules and environment, SHA-256 of raw tensor values, second-half scalar |

Development observations excluded from the six completed rounds are
retained here for reproducibility. The first external probe compilation
reported E0716 for a temporary cancellation flag. It now borrows a stable
flag. The initial dry run completed transport and stopped during retention
creation with OS error 2. A bare relative directory provided no usable
parent for the native parent-directory sync. The probe now supplies the
absolute temporary retention path on both creation and reopen. Neither
change modifies the native libraries.
