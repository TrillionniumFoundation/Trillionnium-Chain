# Reusing one decoded parent during a complete V10b history walk

This experiment asks whether the second of two adjacent reads of the same record can avoid one JSON parse without dropping any SQL reads or checks. It retains all cumulative history work. A short control, an independently reparsed long shadow and two reversed-order pairs run against fresh local development ledgers. The only modified Node file lives in an **isolated build copy**. The [fixed plan](PLAN.md) and [storage amendment](STORAGE.md) distinguish the disk-backed series from a failed earlier run.

## What stays fixed

The [V10b development plan](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md#L5580) calls for full validation, identical owner, clock, error and cancellation rules, and complete final writeback checks. The [source generator](prepare_handoff.py) pins the revision, the original file and the exact diff. It appends copies of three functions from [native_authenticated.rs](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store/native_authenticated.rs#L573) and adds a guarded dispatch at the original history entry. The omitted operation is a single deterministic JSON decode. No new validity verdict is consumed.

* In the original loop, line 835 loads the current record. During its verification, line 648 loads the parent, checks its commitment and height, then drops it. After progress and cancellation checks, line 835 loads that parent again as current. The order of those two observations is important.
* The experiment moves the previously decoded parent into a loop-local optional value. It is consumed on the next iteration only. All fresh SQL reads, typed extraction, 16 KiB bound, original exact-input cache lookup and error handling run first. Ordinary hits take the exact original path. The [new branch](codec.rs.in) on an ordinary miss compares the full canonical encoding of that parent with **all bytes of the new row**. A failed serialization, absent hint or mismatch takes the usual parser and canonical check. Complete schema, block ID, digest, account and retention checks still run. Each iteration reads the block and all deltas, binds the parent and expected height and eventually verifies genesis, state and any readback.
* The dispatch requires an active SQLite transaction and the original arithmetic cache. The sole eligible observer thread enables it around each receiver admission and activation, then resets it. [Mode and counters](counters.rs.in) hold no record, validity bit or row bytes. No value is offered across walks, owner calls, transactions, reopen, publication boundaries or threads. A cancellation drops the local value on ordinary return. This experiment holds callback positions fixed. Wall-clock cancellation outcomes can differ with runtime. No forced-cancellation measurement was made.
* [The original record pool](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store/native_authenticated/history_arithmetic.rs#L265) still accounts for every byte, hit and ordinary miss. The original retain routine clones a typed record and charges the same byte buffer and both cloned string capacities. Original limits are 64 entries and 4 MiB per pool, three pools in total. The single transient value and measurement counters are local working memory outside retained material. No cache-size change from the [separate pager experiment](../v10b_receiver_pager/) is applied.

**Why the branch gives the same typed record.** The first load is the original validated parent load in this very walk. Its ordinary hit also requires exact original bytes. Record, StateCommitment and Root have derived serde implementations with named strings, unsigned integers, options and fixed byte arrays. The pinned store uses serde_json::to_vec. There is no intervening mutation of the typed value. If the canonical encoding C(p) of this already decoded parent equals fresh bytes b, deterministic decoding of b yields p. The [shadow](verify_records.py) actually decodes b and compares the complete typed result on every such miss. The fallback path remains available without relying on SQL-key equality, the height or the snapshot alone. The argument is specific to these types and this read path. A different codec or mutable value would need a new argument.

Mode 0 executes the original body with the common dispatch guard. Mode 1 uses the one-step transfer. Mode 2 uses it with independent reparsing in addition. The latter two paths pay for the added telemetry. These timing comparisons are within the same instrumented binary. The unmodified [held-out receiver](../v10b_reserved_horizon/) supplies the logical comparison only.

## Counting opportunities before inferring speed

For this append workload at height h, admission walks the old and new heads. Activation walks the new head. They have h−1, h and h adjacent parent positions. The original counters check 4h+17 and 2h+4 complete record SQL reads respectively. For N steps there are therefore exactly 23N reads outside the disjoint two-read positions. Those outside reads are never replaced.

Within one walk of d positions, distinct parents and a non-evicting pool of K entries allow at most K of the second reads to hit. Thus at least max(0,d−K) miss. Summing over walks gives a floor L, computed by [coverage_pool.py](coverage_pool.py). Under continuous full occupancy, unchanged original bytes and an ordinary available cache lookup, the two reads of each position hit together or miss together. There is no insertion into a full pool and clearing is test-only in the source. Each of these synchronous calls has a full record pool at both ends in all long runs. Fresh owners are considered separately.

Let M count exact second-read misses. Let U count ordinary misses outside the positions. The miss count is then 2M + U with 0 ≤ U ≤ 23N and M ≥ L. For L positive the fraction of original parses that the direct path can save satisfies

    L / (2L + 23N) ≤ M / (2M + U) ≤ 1/2.

This counts JSON parses on ordinary misses. SQL conversion, serialization, digest work, packet checks, state, receipts and all writes still cost time. The original record_computations counter increments on a cache miss before the codec runs and continues to count misses. The separate saved_parses field counts actual omissions. The bound does not apply to startup, a partly populated pool, a different walk shape or a different cache policy.

For heights 129–448 the three walks per height give 276,640 adjacent positions, L = 215,200 and 560,640 original calls. The interval is 49.1593567–50% of 437,667 ordinary parses. The shadow checked 215,204 typed matches. The four positions above the floor occur at h136, h216, h296 and h376, the first heights after the four local handovers. The observation alone does not identify the exact retained keys. The 7,259 unpaired misses fit within 7,360 unpaired reads. Each full run still checks 1,247,466,395 record bytes and 22,920,460,160 packet bytes. At a fixed cache capacity the remaining history work grows quadratically with the final height even if every eligible parse is saved.

## Workload and clocks

The [driver generator](generator.py) extends the original 128-block development observer. A Legacy producer and an AuthenticatedV1 receiver run in one process on separate stores. New blocks arrive for 320 steps. Each group of sixteen contains ten blocks with 256 legitimate transfers and six empty blocks. The independent producer fixes the exact expected packets and answers. The short smoke control has 16 initial and 64 live blocks. The disk order is short shadow, long shadow, dense original, dense direct, wider direct, wider original. Each stage gets a new process and fresh stores. The dense schedule uses 160 ms spacing with the reservation gate disabled by the original fixture. The 268.867925 ms schedule uses the original enabled application reservation gate. **Compare within each pair.** The two schedules vary both pace and producer reservation policy. Neither changes Node acceptance.

At every height the driver checks all packet bytes, parent target, timestamp, declared height, required work, admission ID, activation ID, complete active state against the producer and independent ledger accounting. The local protocol clock follows the fixture's ten-second steps. Work is two units per block here. The driver compares entire native confirmation responses at depths five and six, requires both depth and work and verifies the transaction IDs. The response at five stays pending. At six, twelve additional work units are present and the positive is counted exactly once. Four local receiver handovers include one freshly confirmed and six still pending batches each. The application checkpoint encoding switches from version 1 to version 2 at the second handover. Both stores reopen for final comparison of every packet and all 71,680 confirmations including the prefix. All stages keep production activation off.

Every full stage has 320 new steps and 51,200 new positive transfer observations. The six-second plan deadline applies to step completion, including checkpoint work. It is measured from the originally scheduled release of that step. The alternative release clock starts when the producer actually made the packet ready. These are **service** delays after the confirming block is scheduled or released. They exclude the transaction's earlier wait for six successors. The eight-second threshold is retained separately. An empty block can contribute confirmations from an earlier loaded block. Conversely a late step may have no new positive. Rates divide all new positives or only plan-timely positives by the span from the first scheduled live release through the final live completion including drain. Neither time horizon includes subsequent independent recovery. Separate fields preserve cold startup, CPU after prefix, whole-process CPU, whole wall time and recovery costs. CPU after prefix comes from Linux process ticks and includes both producer and receiver.

The [ledger check](verify_records.py) reconstructs each output byte-for-byte from [compressed observations](observations/) plus the original history and verifies the digest. It checks work and all response identities against the unmodified prior fixture. It compares the 52 non-time fields and all three pool snapshots for every measured phase. Each meter holds two five-count vectors, the process high-water mark in KiB, two 72-field owner observations and three pool snapshots. In order, each five-count vector records routed walks, offered parents, offered ordinary misses, exact matches and independent shadow reparses. Mode 0 has zeroes in these new vectors. Mode 2 reparses every matched input. The external admission interval includes the intermediate snapshot and counter switch. Record timers for admission and activation are disjoint from each other, but nested within the external intervals. History, packet, delta and commit timers should never be added to the enclosing time.

## Measured disk-backed results

For each pair the entries below read original → direct, even though the wider pair ran the direct arm first. There is one independent process per arm per schedule. [The complete totals](summary.json) include the short and long shadow controls. [Quarter-by-quarter costs](periods.json) preserve the growing history length. All direct long runs omit exactly 215,204 parses of the original 437,667. They keep 222,463 parses and all 960 history verifications, ordinary pool accesses and two commit sites per step.

| Schedule | Record time (s) | History (s) | Admission + activation (s) | Two commit timers (s) | CPU after prefix (s) |
|---|---:|---:|---:|---:|---:|
| Dense | 15.420 → 13.906 | 61.820 → 60.556 | 78.612 → 70.050 | 8.194 → 0.935 | 102.36 → 101.00 |
| Wider | 15.808 → 13.952 | 63.706 → 60.819 | 75.132 → 71.026 | 2.457 → 1.504 | 105.22 → 101.70 |

| Schedule | Plan >6 s | Release >6 s | Plan >8 s | All confirmations/s | Plan-timely confirmations/s |
|---|---:|---:|---:|---:|---:|
| Dense | 145 → 134 | 145 → 134 | 132 → 118 | 590.151 → 654.976 | 321.632 → 373.336 |
| Wider | 38 → 10 | 37 → 9 | 19 → 0 | 532.957 → 552.335 | 463.672 → 524.718 |

The long shadow has 147 plan-late steps and a 15.794 s record duration. The short shadow has 393 independent reparses and three plan-late steps. The two tests are consistency controls. CPU and wall time vary with other host work. The reduced record count alone cannot explain the large disk commit variation. The dense pair saved about 1.515 s in record timing, while commit timing also fell by 7.259 s. Record time was 9.82% lower in the dense pair and 11.74% lower in the wider pair. Each of the eight paired quarters also showed lower record time. These quarters are dependent observations within the same two pairs. The dense packet and delta clocks both rose slightly. Neither live schedule cleared every original six-second deadline. A larger randomized replication would help estimate the expected service benefit. Maximum measured process RSS was 207,144 KiB.

### Inclusion versus confirmation clocks

The [settlement calculation](settlement.py) independently matches each batch at its original inclusion height, its pending answer five steps later and the first positive at six. For batch j, elapsed time from inclusion plan to positive is the confirming-step plan age plus six scheduled intervals. The additional span is 0.960 s in the dense run and 1.613207550 s in the wider run. [Per-clock observations](settlement.json) also retain actual packet release and the receiver's acknowledgment of the inclusion step. These do not measure the wait from client submission to first inclusion.

| Schedule | Within 6 s of inclusion plan out of 51,200 | Rate within 6 s of inclusion plan | Inclusion-plan p95 (s) | Inclusion-ack p95 (s) |
|---|---:|---:|---:|---:|
| Dense | 25,856 → 28,160 | 298.026 → 360.237 | 32.821 → 24.637 | 2.471 → 2.180 |
| Wider | 41,472 → 46,080 | 431.695 → 497.101 | 9.953 → 7.129 | 2.355 → 2.188 |

The denominator is identical across clocks in each run. Measuring only after the receiver acknowledges the inclusion step omits the queue in front of that step. This can substantially overstate service to the original schedule.

## How much delay can this mechanism explain?

[The timing analysis](effects.py) checks the serial recurrence against every observed completion. The initial availability is the measured prefix completion. At each step service is the completion minus the later of actual release and previous completion. Split service into record wall time and all remaining elapsed time. Recombining prefix and release times, remaining time and record intervals from either arm gives two measured diagonals and six fixed-trace projections. These projections keep every observed amount of work and only change its duration. They do not resolve scheduling feedback or independent disk variability.

[The deadline calculation](frontier.py) goes further. Hold release times and remaining work fixed. Write a[j] for release, using max(prefix, release) at j=0. Let u be remaining time, w positive record time, D[i] an absolute deadline, and λ a common nonnegative factor applied only to w. Expanding the FIFO recurrence gives

    finish[i] = max over j ≤ i of (a[j] + sum from j through i of (u + λw)).

Every deadline can hold only if λ is at most the following exact minimum, and that condition is sufficient in this model.

    min over j ≤ i of (D[i] − a[j] − sum(u[j..i])) / sum(w[j..i])

[The stored thresholds](frontier.json) use exact integer comparisons, retain a tight interval for each schedule and deadline and check each nonnegative limit by direct replay. A negative ratio proves impossibility under these fixed inputs even in the mathematical limit of zero record time. No actual process disables a check. The calculation cannot bound other workloads where producer timing and resource use react to the implementation.

In the dense original trace, substituting only the candidate record timer would give 141 plan-late steps versus 145 observed. Even the zero-duration lower envelope leaves 110 plan-late steps and 17,920 late positives. The h295–448 interval starts no earlier than 36.703395507 s after the local anchor. Its observed non-record service alone totals 45.679363747 s, exceeding the final absolute plan deadline of 67.040 s by 15.342759254 s. The dense direct trace still has 81 plan-late steps in its zero-record envelope. In the wider original trace, substituting only the candidate record timer would leave 28 late steps, compared with 38 in the original run and 10 measured in the direct run. For the wider direct trace the all-timely plan limit is λ ≈ 0.868677 at six seconds and λ ≈ 1.141133 at eight seconds. With its remaining costs and releases held fixed, the record stage would need another 13.13% reduction for the original six-second plan.

The limited claim is a measurable change to a specific repeated codec operation in an isolated branch. There is no reduction in SQL volume or proof of long-run stability. This study does not establish production qualification, distributed consensus, model quality or useful training updates per second.

### Readback correction

One extra experimental assumption failed. The initial offline verifier assumed the last Linux VmHWM reading would dominate all earlier readings. The wider direct process exited successfully, but live index 299 read 180,712 KiB and its final reading was 180,608 KiB. The verifier stopped the sequence before launching the wider original process. The study records this discrepancy. No inference about its cause is needed.

The corrected offline test checks every individual reading and the final reading against the same strict 2 GiB bound, reports their maximum, preserves the terminal reading and counts decreases. It reconstructs the original verifier digest and checks the failed inequality. All previous outputs were rechecked and the remaining arm then ran. No process output was overwritten. No Rust source, observation, SQL behavior, time limit, or qualification condition changed. These samples establish only the recorded process measurements.

## Reproduction

Use Python 3.11+ with sibling experiments intact. Let V10B be an unmodified detached checkout of revision `7f00287d4b0a1a6af9bc55d33b002afc1de5556c`. The source flag checks the exact original and generated files. For offline arithmetic replay without that checkout, omit the source flag.

```sh
bash scripts/project-preflight.sh
d="$PWD/tests/experiments/v10b_record_handoff"
python3 -B "$d/verify_records.py" "$d/observations"
python3 -B "$d/effects.py" | cmp - "$d/summary.json"
python3 -B "$d/effects.py" --periods | cmp - "$d/periods.json"
python3 -B "$d/settlement.py" | cmp - "$d/settlement.json"
python3 -B "$d/frontier.py" | cmp - "$d/frontier.json"
python3 -B "$d/test_handoff.py" --source "$V10B"
python3 -B "$d/prepare_handoff.py" "$V10B"
```

The last command displays a diff. Use a separate disposable, clean detached checkout at the same revision with independent files for COPY, a disk-backed local temporary directory for DISK, and a Linux host with Rust 1.95.0 and the locked dependencies already cached. Do not patch the original checkout. The allocator settings belong to the single build job only. No experiment-specific settings enter the tested process except the observer arguments, locale, temporary directory and thread count.

```sh
set -eu
test "$COPY" != "$V10B"
python3 -B "$d/prepare_handoff.py" "$COPY" --apply-to-copy
export RUSTUP_TOOLCHAIN=1.95.0 CARGO_NET_OFFLINE=true CARGO_BUILD_JOBS=1
export CARGO_INCREMENTAL=0 CARGO_PROFILE_TEST_DEBUG=0 CARGO_PROFILE_DEV_DEBUG=0
work=$(mktemp -d "$DISK/record-control-XXXXXXXX")
(
    cd "$COPY/trillionnium"
    MALLOC_CONF="narenas:1,dirty_decay_ms:0,muzzy_decay_ms:0" CARGO_TARGET_DIR="$work/target" cargo build --locked --offline --profile test \
        --lib -p trnm-pon-node --message-format=json
) > "$work/build.jsonl"
for stage in smoke shadow dense_plain dense_carry wider_carry wider_plain
do
    python3 -B "$d/run_handoff.py" --reference "$V10B" --root "$COPY" \
        --cargo-json "$work/build.jsonl" --out "$work/$stage" --stage "$stage"
    python3 -B "$d/verify_records.py" "$work/$stage" --stage "$stage"
done
python3 -B "$d/verify_records.py" "$work" --pack "$work/data"
python3 -B "$d/effects.py" "$work/data"
python3 -B "$d/frontier.py" "$work/data"
python3 -B "$d/settlement.py" "$work/data"
```

[The tests](test_handoff.py) reconstruct the complete process outputs using the pinned history and compressed pieces, verify the common executable and receipts, reject eight internally inconsistent measurements and cross-check the source transformation. Separate bounded checks enumerate 1,728 ordinary codec and control-flow cases, 5,116 small retained pools and 21,024 finite service comparisons. These arithmetic checks complement the measured Rust shadow. They do not establish general equivalence for arbitrary input types or provide an external attestation of the host.

The first memory-backed short output is archived separately under [prior](prior/). The subsequent attempted long shadow failed with SQLite SystemIoFailure 778 at generated line 538 during initial catchup, before enabling the measurement route at line 752. No replay receipt existed for the incomplete attempt. The retained failure summary includes the original log digest and omits machine-specific log content. The cause is unassigned. The disk series starts again with a fresh short control in the same executable. Independent of these measurements, an earlier scheduling request returned an unknown launch outcome and left no stage or log. An exclusive fresh-log check protected the retry against duplicate execution. No new performance result is inferred from either event.
