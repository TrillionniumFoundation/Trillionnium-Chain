# Experimental native V3 owner batch

[entry.patch](entry.patch) proposes a local API change against candidate **7f00287d4b0a1a6af9bc55d33b002afc1de5556c**. The original candidate exposes parallel peers within one V3 member and a separate V2 member scheduler. **Only the experimental copy gains the V3 batch method.** Neither the checked-out candidate nor its Cargo target was edited. No release or activation is implied.

In 64 cold loopback trials, both the unmodified V3 entry and the experimental library delivered the entire 16,777,336-byte synthetic release, passed one complete V3 readback after receiver reopen and evaluated every typed value. With three dedicated dependency workers and a nominal 20 ms delay, concurrent acquisition of all members improved paired median time through computation by a factor of 1.402 relative to the original library. The factor was 1.334 relative to the single-member path in the same experimental build. The direct TCP benefit was inconsistent. All six deliberately incomplete releases were refused and retained their debits.

## What changes

The patch changes three files under `trillionnium/crates/trnm-data-availability/src/cell`, with 90 added and 31 removed lines.

- `bep52_peer/release/content_v3.rs` adds Unix-only `CellBep52ReleaseContentSessionV3::fetch_members_scheduled`. Its caller supplies the same V3 plan pin, loader context, ordered member indices, endpoint policy and a bounded local schedule. It validates the current owner, stages the existing two-pass scan debit for every selected member in a temporary counter, and commits the counter only when the whole set fits. A member-work cap refusal therefore spends no partial prefix. After admission all selected debits remain spent, even if a later member fails or a transport check refuses the operation. This conservative upfront admission can charge work that fails before service.
- `bep52_peer/release/members.rs` shares the existing scheduling implementation with the private V3 transport. The original V2 method supplies its original no-content argument. V3 passes the owner's already pinned TCV2 reference. One exclusive borrow of the original transport keeps its operation, absolute deadline, network reservations, refusals and cancellation handle. No new peer session or hidden fallback is created.
- `bep52_storage/peer/parallel/members.rs` carries that optional reference through the existing checks at cache preparation, verification of each original storage piece before CAS publication and final per-member readback. A crate-private input loses its unused Debug derive, as the existing opaque pin has no Debug implementation. Shared endpoints or payload digests retain the original scheduler's serialization. Full-version verification is still a separate mandatory call.

After the batch the V3 method rechecks the current owner. When that succeeds it accounts for individual member completions from the exclusive transport counter delta, including prior verified members when the batch returns an acquisition error. If the post-batch current check itself refuses, the method returns before crediting those completions, following the conservative single-member acceptance pattern. This last boundary needs dedicated mid-batch timing controls. A partially populated CAS can survive a refused batch. The operation is atomic only for the initial debit decision.

The patch adds no wire, stored schema, signed field or execution authority. The plan, BEP52 mapping and TCV2 content identities predate this experiment. After successful V3 verification, the application makes a separate local CTS1 admission under the same fixture inputs. That call exercises typed use without transferring authority from the V3 observation.

## Paired measurements

The harness builds the original and experimental M09 libraries independently from the same candidate files, flags and dependency artifacts. It runs four arms in balanced order in each round. Every combination of layout, delay and arm has four new child processes. The cold reader begins with zero payload, manifests and piece rows. Each source uses a separate local temporary SQLite store. Before listening, the harness checks the exact piece assignment and removes the synthetic producer CAS and raw files. Metadata and loader pins are available locally. Only ephemeral IPv4 loopback sockets are used.

- **Original** calls the original one-member V3 entry sequentially.
- **Local serial** uses that same one-member entry in the experimental build. This controls for recompilation and run-to-run variation.
- **Tail** calls the experimental scheduler once for Base and once for the three small dependencies together, retaining the same V3 owner.
- **All** submits all four members to that owner in one experimental call.

The 16 MiB Base contains four distinct 4 MiB pieces. Both layouts serve even and odd pieces from two separate providers. In the **paired** layout the first provider also serves runtime and rules and the second serves tokenizer. Each serializes its own calls. In the **independent** layout three extra worker threads serve the 34-byte runtime, 27-byte tokenizer and 59-byte rules individually. The label refers to worker assignment, with one host and one process per trial. All five connection addresses are distinct in either layout. The queued delay proxy releases segments after a nominal 10 ms per direction. Direct TCP has no added delay.

| Layout | Arm | Direct fetch ms | Direct complete ms | Delayed fetch ms | Delayed complete ms | Delayed complete MiB/s |
|---|---|---:|---:|---:|---:|---:|
| Paired | Original | 251.69 | 582.20 | 682.54 | 1,003.04 | 15.69 |
| Paired | Local serial | 231.52 | 653.63 | 722.16 | 1,099.04 | 14.93 |
| Paired | Tail | 207.67 | 538.06 | 583.95 | 867.21 | 17.55 |
| Paired | All | 201.95 | 533.60 | 580.19 | 866.95 | 17.78 |
| Independent | Original | 236.09 | 606.21 | 699.88 | 1,050.61 | 15.26 |
| Independent | Local serial | 223.95 | 585.90 | 694.35 | 981.49 | 16.21 |
| Independent | Tail | 246.80 | 615.71 | 558.39 | 892.02 | 17.51 |
| Independent | All | 198.11 | 555.32 | 433.29 | 740.86 | 21.62 |

Fetch covers the acquisition calls and receipt collection. Complete starts before receiver opening, session construction and listener creation. It includes provider and proxy joins, same-process CAS close and read-only reopen, V3 verification of seven pieces and both closures, local admission and all-element computation. The original fixture checks all 4,193,278 F32 inputs and outputs of y = 2x + 1. Python independently reconstructs the files, mappings, content and snapshot identities, and full input and output digests. Process wall time additionally includes generation, provider staging and cleanup. In the delayed independent layout, original and all process medians were 1,357.53 and 1,037.60 ms.

Times are medians. Rates are total newly acquired payload divided by summed complete durations, in MiB/s. Speedups are medians of matched baseline divided by treatment durations within a round and clock condition. All beat original in 4/4 delayed complete pairs in each layout. The paired-layout median ratio was 1.112. Active peers in the delayed all arm peaked at two with paired workers and five with independent workers. For the latter layout the three small calls took 260.64 ms in local serial and 89.67 ms in tail. Overlapping durations are never added to infer batch wall time.

On direct TCP, independent all achieved a paired complete ratio of 1.013 against original and 1.063 against local serial, winning 2/4 in the latter comparison. The serial controls themselves varied between builds. Treat this as a small descriptive comparison. It does not establish a stable direct-network improvement, WAN capacity or tail-latency bound.

## Invariants and refusal evidence

Each successful cold trial used five connections, 16,792,344 application RX bytes and 18,129 TX bytes from the client perspective. Aggregate source usage was 14 loads, 117,440,512 reserved read bytes and 184,680,416 reserved hash bytes. The measured original-piece staging peak was 8 MiB. Maximum process RSS was 80.48 MiB. Logical work reservations are distinct from physical I/O. Proxy bytes reconcile separately, with TCP/IP overhead and external metadata provisioning excluded.

All live trials use a six-connection ceiling, 64 MiB per direction, 10,000 message credits, a 5 s request timeout and one absolute 60 s deadline established after fixture generation. The window is 64 requests. The experimental scheduler allows up to five reserved peers and 8 MiB staged original data globally. The source owners retain the [prior allocation](../cell_v10b_dependency_delivery/README.md) of 24 loads, 192 MiB logical reads, 768 MiB hash credits and 10 s total source CPU. There are four V3 member attempts, 33,554,672 scan bytes, 14 scan piece references and one 16,777,336-byte, seven-piece terminal scan. The wire and work ledgers and every source CAS are checked independently.

- After each of the 64 successful requests and six incomplete requests, an additional member request and an additional full read were refused on the same owner. Their counters did not advance. These checks occur after the timed interval.
- In the six incomplete trials no source holds rules. The Base, runtime and tokenizer actually crossed TCP. The final member used a declared empty location list. Two delays crossed with original, local serial and an experimental four-member batch capped at one active member preserve a deterministic completion prefix. All cases transferred 16,777,277 payload bytes on four connections. Each recorded 16,791,943 RX bytes, 17,978 TX bytes, four charged attempts and three completed members. The batch returned an error with no success report. The final read reserved its entire allowance, completed zero times and no typed callback ran. A separate inventory check after timing verified all six retained pieces and the absent 59-byte payload. These controls test a deterministic late refusal. They do not establish failure semantics with multiple simultaneously outstanding network operations.
- Two additional warm controls used fully verified fixture stores with no transport. After one cached runtime acquisition, the experimental four-member request exceeded the remaining allowance. The member ledger stayed at one attempt, one completion, 68 reserved bytes and two piece references. An empty batch was a no-op. The remaining three members then succeeded together, and both libraries completed the original scan. Pre-cancelled requests on fresh owners were refused with zero transport and member debit.

The experimental copy also passed ten retained native unit tests, with 1,105 other tests filtered out. These include V2 empty, shared-chunk and shared-endpoint controls, V3 nine-member TCP readback, budget exhaustion, cancellation and original deadline behavior. The library passed a direct `clippy-driver -Dwarnings` metadata check and the changed Rust files passed rustfmt. These are targeted checks. The full workspace, release pipeline, additional feature combinations, non-Linux systems and third-party review remain outside this run.

## Reproducibility

The adjacent [fixture and oracle](../cell_v10b_three_modes/README.md) and [dependency runner](../cell_v10b_dependency_delivery/README.md) must be available unchanged. Run from this directory with Python 3.11 or newer. The first command checks the supplied receipts. With an existing pinned candidate at `V`, the other commands check the exact original M09 tree, replay the diff in memory and verify applicability without modifying the checkout.

```sh
python3 -B validate.py
python3 -B validate.py --candidate "$V"
git -C "$V" apply --check --whitespace=error-all "$PWD/entry.patch"
```

For a fresh run, use Linux x86_64, Rust 1.95.0, rustfmt, Clippy, GNU patch, locally cached locked dependencies and a disposable candidate checkout including the eight public test vectors. Keep all build and trial directories outside that checkout. Allow at least 256 MiB of free /dev/shm space plus build storage. The original experiment used existing Cargo test artifacts as read-only inputs, omitted `--cargo` and requested nice 10 with a 2 GiB cap and 140–180% CPU quota. The following example uses a new dependency target and the Cargo JSON selector.

```sh
set -eu
W="$(mktemp -d)"
export RUSTUP_TOOLCHAIN=1.95.0 CARGO_NET_OFFLINE=true CARGO_BUILD_JOBS=1
(
  cd "$V"
  bash scripts/project-preflight.sh --audit
  cd trillionnium
  cargo test --locked --offline -j1 -p trnm-data-availability \
    --example parallel_throughput_observer --no-run --target-dir "$W/target" \
    --message-format=json-render-diagnostics > "$W/libs.jsonl"
)
deps="$W/target/debug/deps"
nice -n 10 python3 -B build.py --candidate "$V" --work "$W/build" \
  --deps "$deps" --cargo "$W/libs.jsonl"
nice -n 10 python3 -B run.py --work "$W/build" --out "$W/runs" \
  --deps "$deps" --cargo "$W/libs.jsonl"
nice -n 10 python3 -B native.py --candidate "$V" --work "$W/build" \
  --deps "$deps" --testing "$W/retained"
python3 -B validate.py --candidate "$V" --work "$W/build" --records "$W/runs" \
  --native "$W/retained/native.json" --deps "$deps"
```

The builder checks 320 M09 files, Cargo.toml and Cargo.lock against Git before and after creating its own trees. It resolves 13 direct dependency artifacts using Cargo fingerprints. It compiles both M09 libraries directly with identical rustc settings, opt-level 0, debug assertions and checked overflow. The drivers use opt-level 2. The native test build checks all 255 Rust sources and eight vectors, and uses the existing development dependency profile. Binary and artifact hashes are consistency evidence. The performance results apply to these builds only.

Each `records/trial-*.txt` contains one base64-encoded zlib-compressed JSON array. `metadata.json` records source, library, driver and trial fingerprints. `native.json` records test selection and outcomes. Early build attempts needed Cargo manifest context for Borsh, removal of the internal Debug derive, and a local binding rename in the driver. The four-case smoke run preceded the formal cohorts. No incomplete formal trial was discarded.

The next prerequisite for candidate adoption is a specific V3 integration review, including concurrent mid-batch cancellation, independent failure timing and accounting for late owner refusal. Local provisional use of verified fixture bytes supplies no CPV4 grant, sealed handoff, durable availability, Hepta FinalUse, consensus or model-quality evidence.
