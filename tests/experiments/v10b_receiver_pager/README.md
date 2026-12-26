# SQLite page residence and the cost of complete receiver checks

A single experimental binary runs the full V10b development receiver with its connection-local cache either left at its original setting or given a target of 48 MiB. The [fixed plan](PLAN.md) uses identical work, reversed order on a second schedule, a separately measured memory-backed holdout and unmodified per-height validation. Storage-engine page residence was the only setting varied between the two arms. Both use ordinary WAL with full synchronization and foreign keys enabled.

## Why measure this

In the earlier [long-window test](../v10b_reserved_horizon/) the repeated history walks dominated receiver work. The [bounded arithmetic pools](../v10b_history_factorial/) already avoid some calculations. [Borrowing an exact-hit BLOB](../v10b_packet_row_copy/) and [a different delta-table layout](../v10b_delta_layout/) did not establish stable gains. Neither addressed how often SQLite had to repopulate its own pages. The [prior development plan](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md#L5580) explicitly preserves full checks and recognizes cumulative quadratic work.

Each full run starts from the measured original 128-block history on a fresh receiver. It processes another 320 blocks, ten with 256 transfers then six empty per 16. A separate Legacy producer and AuthenticatedV1 receiver run on independent local stores and threads. Persistent progress is handed over and checked at h135, h215, h295 and h375. The [original holdout](../v10b_reserved_horizon/) and these paired runs agree on every shared packet, state, receipt, application checkpoint identity and positive or pending confirmation answer. Clean final recovery checks all 448 retained packets and all 71,680 distinct confirmations. Each full run yields 51,200 new positives. Each smoke experiment uses the earlier 16 plus 64 workload.

### Keeping the acceptance path fixed

[The patch generator](pager_setup.py) appends two opt-in fragments in an isolated checkout at revision `7f00287d4b0a1a6af9bc55d33b002afc1de5556c`. It leaves all preexisting functions intact. Only the external observer calls the added methods. Both arms run the same instrumented executable. The original V10b binary provides a logical reference, independent of the measured times. The additions have no production or consensus authority.

* [The Node helper](pager.rs.in) only selects `PRAGMA cache_size=-49152` for the designated receiver when requested and outside a transaction. It does so after each normal open. All other connections stay at their default settings. The default receiver's setting reads back as −2,000 in KiB units. Journal mode, full sync, key enforcement, cache setting, page size and page count are checked. The setting is per connection. No persistent schema, durability, arithmetic pool limit, filesystem or host setting changes.
* [The observation helper](counters.rs.in) is in the existing SQLite I/O boundary of the copy. It uses SQLite's synchronous connection-status calls with reset zero, retaining no handle. It reads current cache bytes and cumulative hits, misses, writes and spills. A miss is a lookup that missed SQLite's cache. The OS may serve it from memory. These counters do not measure physical disk reads or latency.
* The [external driver](observer.py) preserves the earlier workload and adds identical snapshots. The [verifier](verify_pager.py) validates the 72 counters on each admission and activation, comparing the 52 non-time fields and all three arithmetic-pool snapshots directly across arms. It checks complete calls, wall nesting, commit sites, handovers and orders. All live runs have three history verifications and two observed commit sites per height.

Pager samples are taken immediately after initial open, after expected-target checking before each admission, after the ordinary receiver work through confirmations, following each handover, and after the final recovery. Counter differences include their own read-only observation queries. The [accounting](analysis.py) separates ordinary pairs, the gaps between them and all activity of the newly opened connections up to their first observation. The sum of live components plus initial counts equals the sum of the cumulative terminal observations across receiver connections through the last live check. Final independent recovery is separate. Cache bytes are the largest sampled SQLite estimate. The recorded process resident high water comes from Linux. The observer requires a high water under 2 GiB at the samples, without claiming general memory qualification.

### A payload coverage limit

The [byte calculation](volume.py) uses the original packet widths. At height h, the number of distinct bytes of packet data is

    A(h) = 49,508 h + 51,456 (10 floor(h/16) + min(h mod 16,10)).

Write W[h] = A(h) − A(h−1). For h from 129 through 448 the predicted packet bytes charged to admission are 2 A(h−1) + 5 W[h−1] + 4 W[h]. Activation sees A(h−1) + 2 W[h]. Record calls are 4h + 17 and 2h + 4 respectively. The checks validate these per-phase identities, including all heights after a reopen. Every long run therefore contains 22,920,460,160 logical packet bytes, 560,640 record calls and 960 complete walks. The larger page target removes none of this work.

At h448 the distinct packet payload is 36,587,264 bytes, requiring at least 8,933 pages of 4,096 bytes even at perfect packing. The original target corresponds to 500 pages and the larger target to 12,288. A hypothetical strict K-page cache with no alternate source of packet data would need at least max(0, ceil(A(h−1)/4096) − K) reloads per complete parent scan. With three such walks per live height the idealized floors are 5,046,123 and zero. Actual SQLite cache targets are soft and the engine also uses other pages. These are conditional capacity calculations, not measured misses. Even payload alone first exceeds the nominal targets at heights 24 and 615 if the same shape continues. The new target cannot change asymptotic behavior.

## Observed results

Each entry is default → larger target. For each pair there is one independent process per setting. The memory-backed repeat reverses the busy disk run's order. The wider disk pair also runs the larger arm first. Times are seconds, rates are distinct new positive transfer answers per elapsed second. The plan-to-drain interval runs from the first planned live release through the last live result. It includes the receipt checks and all late arrivals. Separate totals retain startup and final independent recovery.

| Live schedule | Plan late >6 s | Release late >6 s | Plan late >8 s | All/s | Plan-timely/s |
|---|---:|---:|---:|---:|---:|
| Disk 160 ms | 159 → 140 | 158 → 139 | 141 → 122 | 581.106 → 597.950 | 290.553 → 328.873 |
| Disk 268.867925 ms | 67 → 0 | 65 → 0 | 35 → 0 | 527.672 → 565.428 | 414.222 → 565.428 |
| Memory 160 ms | 143 → 131 | 143 → 130 | 122 → 111 | 633.262 → 669.286 | 348.294 → 391.532 |

| Live schedule | Admission + activation | History within those calls | SQL commit timers | CPU after prefix |
|---|---:|---:|---:|---:|
| Disk 160 ms | 78.747 → 77.418 | 62.777 → 65.494 | 7.332 → 2.774 | 102.08 → 107.27 |
| Disk 268.867925 ms | 79.078 → 68.098 | 64.241 → 59.271 | 5.809 → 0.648 | 106.04 → 98.22 |
| Memory 160 ms | 72.837 → 68.393 | 63.957 → 60.066 | 0.067 → 0.096 | 104.83 → 99.69 |

The deadline applies to each receiver step. Its count includes steps without a new positive. The timely numerator includes the positive answers returned in steps that finish within six seconds of the original plan. The source also preserves release-relative and eight-second counts. These are development timing objectives. They grant no production qualification. In the 64-arrival zero-spacing smoke pair, plan-late steps **increased** from 7 to 10, with 5.123 → 5.733 s in admission and activation.

The live totals including gaps and receiver handovers were identical within each arm across the long processes. Page hits increased from 16,335,759 to 27,159,109, misses fell from 10,849,174 to 25,760, writes were 18,604 and spills zero in both. Within the ordinary before/after samples alone, misses fell from 10,592,355 to 1,743. The largest sampled occupied pager grew from 2,112,088 to 43,791,184 bytes. Peak process RSS across runs was at most 229,784 KiB. Larger caches for multiple concurrent nodes require separate provisioning. A target is neither a reservation nor a hard upper limit.

The disk 160 ms default prefix took 12.783 s and already had 18 live releases queued when it finished. The larger arm took 7.378 s and had none. Queue reconstruction always begins with the actual prefix completion. The CPU column is process CPU between prefix completion and the last live result, so work already performed in parallel with startup falls outside it. Whole-process CPU including setup also increased for this pair from 136.815 to 142.080 s.

[Results](summary.json) retain each nested timing separately and [periods](periods.json) split each run in quarters. Let each observed step cost be completion minus the later of release and previous completion. The first step uses prefix completion in place of previous completion. The recurrence exactly reproduces all original finishes. For sensitivity, split this cost into the two disjoint commit timers and everything else. Recombine the initial service availability and releases, remaining work, and commits from either setting. The two diagonals are measured. The six other combinations are fixed-trace projections. Swapping only commits into the wider default leaves 38 plan-late steps. Swapping only remaining work leaves zero. For the memory-backed repeat those numbers are 144 and 131. This exercise holds other intervals fixed even though scheduling and storage can interact. It cannot assign a causal effect to a single timer.

The larger setting improved the timely rate in all three long pairs here. The two dense schedules still missed deadlines. The short run regressed, disk commit times varied, and no replicated uncertainty interval is available. Each arm retains all historical work, so cache sizing alone cannot give a sustained long-history service bound.

## Reproduction

Use Python 3.11+ from the repository root, keeping adjacent experiments. Let V10B be the unmodified checkout at the pinned revision. Use a separate clean detached copy, with independent files, for COPY. The original files are never patched. The setup script verifies a clean index, the complete patch scope, original hashes, preflight and exact modified inputs. With no write flag it only displays a diff.

```sh
bash scripts/project-preflight.sh
d="$PWD/tests/experiments/v10b_receiver_pager"
python3 -B "$d/verify_pager.py" "$d/observations"
python3 -B "$d/analysis.py" | cmp - "$d/summary.json"
python3 -B "$d/analysis.py" --periods | cmp - "$d/periods.json"
python3 -B "$d/test_pager.py" --source "$V10B"
python3 -B "$d/pager_setup.py" "$V10B"
```

A fresh Linux run uses Rust 1.95.0 and cached locked dependencies. Set DISK and VOLATILE to independent temporary roots on a disk-backed and a memory-backed volume respectively. Use one compilation job. No concurrent timed job is required. The original calibration remains fixed while wall times on other hosts may differ.

```sh
set -eu
test "$COPY" != "$V10B"
python3 -B "$d/pager_setup.py" "$COPY" --apply-to-copy
export RUSTUP_TOOLCHAIN=1.95.0 CARGO_NET_OFFLINE=true CARGO_BUILD_JOBS=1
export CARGO_INCREMENTAL=0 CARGO_PROFILE_TEST_DEBUG=0 CARGO_PROFILE_DEV_DEBUG=0
work=$(mktemp -d "$DISK/cache-control-XXXXXXXX")
ram=$(mktemp -d "$VOLATILE/cache-repeat-XXXXXXXX")
(
    cd "$COPY/trillionnium"
    MALLOC_CONF="narenas:1,dirty_decay_ms:0,muzzy_decay_ms:0" CARGO_TARGET_DIR="$work/target" cargo build --locked --offline --profile test \
        --lib -p trnm-pon-node --message-format=json
) > "$work/build.jsonl"
for stage in smoke_default smoke_large dense_default dense_large wider_large wider_default repeat_large repeat_default
do
    dir="$work"
    if [ "$stage" = repeat_large ] || [ "$stage" = repeat_default ]
    then
        dir="$ram"
    fi
    python3 -B "$d/run_pager.py" --reference "$V10B" --root "$COPY" \
        --cargo-json "$work/build.jsonl" --out "$dir/$stage" --stage "$stage"
    python3 -B "$d/verify_pager.py" "$dir/$stage" --stage "$stage"
    if [ "$dir" = "$ram" ]
    then
        cp -R "$ram/$stage" "$work/$stage"
    fi
done
python3 -B "$d/verify_pager.py" "$work" --pack "$work/data"
python3 -B "$d/analysis.py" "$work/data"
```

Each stored process output is reconstructed exactly from the shared reference and the compressed [observations](observations/). The tests include 9,324 finite startup-overlap schedules, a separate input-volume calculation and six internally inconsistent measurements. The same observer and linked library hashes are required across arms. The study does not measure distributed consensus, model quality or production capacity.
