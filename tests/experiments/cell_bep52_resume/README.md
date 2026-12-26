# Resuming a real BEP52 download after a local cancellation

**All 36 interrupted transfers left the requested number of verified 1 MiB pieces usable after process exit.** Reopening the same parent or switching to the Adapter child reused every one of those pieces. Switching to the shifted Base child reused none of the retained prefix. All 48 final requests, including 12 uninterrupted controls, completed native readback, current CPV4 verification and exact typed comparison.

The previous [cross-process study](../cell_bep52_processes) observed three failed opens before any peer payload had arrived. Here the application requests an orderly stop during a live transfer **after** the destination reports committed content. It uses the public cancellation handle. No peer sends an invalid request, no socket is forcibly closed by the harness and no operating system process is killed to interrupt delivery.

## Observations on ext4

The version names refer to the synthetic [split tensor experiment](../cell_piece_scale). Each complete snapshot has a 16,777,232-byte Base, a 128-byte Adapter, 63 bytes of rules and a 21-byte runtime marker. The Base has 16 full pieces and a 16-byte tail. The entire snapshot has 20 pieces, 16,777,444 bytes of payload and 4,194,304 logical F32 values. The parent, Adapter child and shifted Base child have distinct release roots, content commitments and logical results. The children are two alternatives with the same exact parent.

Each row below has four samples. The retained prefix is measured after both transfer processes have exited. Final payload is newly downloaded content in the **new** reservation only. Sent bytes sum application data sent by both peers across both requests, including the cancelled attempt where present. The final two columns show mean durations.

| Target | Parent prefix MiB | Reused MiB | Final payload B | Sent B | Final request ms | Through delivery ms |
|---|---:|---:|---:|---:|---:|---:|
| Parent | 0 | 0 | 16,777,444 | 16,810,165 | 807.16 | 807.17 |
| Parent | 2 | 2 | 14,680,292 | 16,827,050 | 806.83 | 1102.81 |
| Parent | 8 | 8 | 8,388,836 | 16,827,050 | 499.35 | 926.58 |
| Parent | 12 | 12 | 4,194,532 | 16,827,050 | 419.12 | 957.02 |
| Adapter | 0 | 0 | 16,777,444 | 16,810,165 | 720.11 | 720.12 |
| Adapter | 2 | 2 | 14,680,292 | 16,827,050 | 588.90 | 857.12 |
| Adapter | 8 | 8 | 8,388,836 | 16,827,050 | 520.96 | 815.06 |
| Adapter | 12 | 12 | 4,194,532 | 16,827,050 | 564.76 | 1041.17 |
| Shifted Base | 0 | 0 | 16,777,444 | 16,810,165 | 581.66 | 581.67 |
| Shifted Base | 2 | 0 | 16,777,444 | 18,928,042 | 606.43 | 769.61 |
| Shifted Base | 8 | 0 | 16,777,444 | 25,231,018 | 550.66 | 807.75 |
| Shifted Base | 12 | 0 | 16,777,444 | 29,433,002 | 659.04 | 1018.59 |

There are four rounds and three target blocks per round. Each block has one publisher, one original snapshot, the specified child where applicable and four isolated destination databases. Each prefix occupies each position in the block once. The target order rotates. There are three interrupted requests beside each uninterrupted control. Each case starts from an empty destination. Publishing, signed documents and the source store are shared within that block. No client receives locally prefilled payload. The workload is single-host IPv4 loopback and ext4 with separate worker processes. The environment had substantial scheduling and storage variability. Individual delivery durations ranged from about 370 ms to 1.82 s. Four samples per cell cannot establish a performance ranking.

## How the pause works

1. Only the **parent Base** is requested in the interrupted stage. Its index is resolved from the native release plan. A separate read-only handle in the receiving process checks the chosen destination chunk via `CellStoreV1::chunk` at 500 µs polling intervals. Once the requested piece appears, it sets `CellBep52ReleaseSessionV2::cancellation_handle()`. There is no application byte-rate limiter or deliberate transport delay.
2. The native method returns the normal cancellation result. The original session charges its observed bytes, messages and refusal. It completes no member, reserves no complete readback and grants no use. Both processes exit. A third process opens the destination read-only, checks the exact pinned original manifest and independently validates every retained storage piece via `verify_storage_chunk`. Missing positions and order are checked against an independently reconstructed prefix.
3. A **new operation** explicitly funds a full release request. The application reopens the same destination and starts another provider process. The parent and both possible children have independent owner pins. Each transfer uses the native mapping, manifest, original deadlines and one non-resetting session across the requested members. The cache is matched by actual content. The Adapter child's Base payload is unchanged even though its manifest has a new parent context. Each retained full piece of the shifted Base is different. The unrequested 16-byte tail is common and has to be fetched in every case.
4. For the final version, `verify_complete` actually scans the full release. The consumer then closes its writable store, opens read-only, validates the current development CPV4 with local CPK2 pins and admits the exact CTS1 snapshot into typed residency. The original rule checks and every F32 bit comparison must pass. A cache hit never authorizes use on its own.

The new requester did not continue the cancelled accounting session. Each client stage and its provider had independent limits of four TCP connections, 18 MiB per direction, 2,200 messages, a 5 s request timeout and a 30 s deadline. Each client release has one complete readback at most. A cancelled case uses one connection followed by four new connections. A control uses four. The two stages together can exceed a single 18 MiB budget, notably when switching to a changed Base. The operator must provide the second reservation explicitly.

The relevant implementation paths relative to `trillionnium/crates/trnm-data-availability/src/cell` are `bep52_peer/release.rs` for application ownership and cancellation, `bep52_peer.rs` for checked I/O, `bep52_storage/peer.rs` for validation before individual piece publication and `bep52_storage.rs` for mapping checks. This experiment uses the public operations unchanged.

## Unread bytes and retained value

A requested stopping point is a lower bound on the committed prefix. A polling observer can be scheduled late. In this capture all 36 stopped with exactly the requested count. The auditor accounts for the actual number if a future replay commits a longer incomplete prefix. A transfer which completes before observing cancellation is outside the experiment and stops that replay.

For the 36 interrupted attempts, the destinations retained 276,824,064 payload bytes and the final versions reused 184,549,376 bytes. The remaining 92,274,688 bytes were true parent pieces that did not occur in the shifted target. These old chunks remained in the disposable store. Retention and garbage collection are separate decisions.

The cancellation signal can arrive while a block is outstanding. All 36 clients had sent one extra 16 KiB request beyond their committed prefix. The sources had already charged the corresponding response, a total of 590,292 extra application bytes. In 35 cases the client had read only its four-byte length prefix. In the other it had read none. The resulting 590,152-byte sender/receiver difference is retained in the logs. The application totals deliberately do not treat unread data as delivered content.

The local cancellation appeared in the native receiver's refusal count 36 times. The ordinary server returned an I/O connection reset in 35 cases and clean EOF once. There is no attribution of supplier fault. The application did not trigger a remote shutdown primitive. This suggests tracking cancellation reason separately from peer service quality in an application using these counters.

For this exact schedule, the interrupted request contributes 134 fixed client bytes before the final not-interested signal, 337 fixed server bytes, one extra 17-byte block request and one extra 16,397-byte response. Together these explain the **16,885-byte** cost above uninterrupted delivery for either target that reuses the prefix. For a changed Base, also add the old prefix bytes plus 30 framing bytes per previously delivered 16 KiB block. The checker recomputes frame bounds and all four endpoint counters. This extra cost is observation-specific.

## Offline use and expiry

The complete consumer uses logical fixture time 121. After the block's provider processes have closed, the supervisor checks the original source main-file digest and removes the entire origin directory. Two more fresh processes per destination read the same retained owner packet.

* Time 169 is inside the signed interval [110,170). All 48 rechecked authorization, scanned the current full version and reproduced the expected typed result. Mean native process execution through this read was 126.69 ms.
* Time 170 is the exclusive end. All 48 received the native lifetime decision with zero reserved payload scans, no typed callback and unchanged cache inventory. Mean native execution to this outcome was 7.95 ms. The signing key's fixture interval [100,200) still included 170.

These logical times do not change system time. This covers switching to a predeclared direct child and the expiry of its own grant. No remote grant refresh, signed withdrawal, governance decision, production adoption, crash or chain reorganization is implied. All inputs are synthetic. Only the local controller supplies the current target and public declarations. No deployment key or real model is involved.

## Totals and timing

The run completed 48 final transfers with 228 TCP connections in all. Both sides together sent 899,939,428 application bytes and received 899,349,276. Every final request had full readback, totalling 805,317,312 bytes. The two authorized scans per case reserved a further 1,610,634,624 bytes, with 402,653,184 verified F32 values. Each of the 12 blocks has its own synthetic issuer material. Public declaration files occupy 490,160 bytes across all blocks. Repeated local logical imports count 7,363,760 bytes separately. No peer total includes local files, controller IPC, TCP/IP headers or retransmissions.

The final request time includes provider and consumer startup, local declaration import, connection and transfer, verification, read-only reopen, CPV4, typed read and joins. Through delivery additionally counts the complete interrupted attempt and its independent prefix inspection. The two offline checks and shared publishing are separated. Summed block elapsed time including preparation and offline checks was 56.217 s. Summed child CPU was 31.159 s for 312 child processes. Maximum wait4 RSS was 72,524 KiB per child, potentially including pre-exec pages. The largest directory observation before provider removal was 124,318,364 bytes. Neither number is an aggregate memory or peak storage guarantee.

The host used Rust 1.95.0 with one build job, niceness 10, a 180% job CPU quota and a 2 GiB job memory ceiling. An initial rehearsal stopped because a harness assertion used a different cancellation message string. The assertion was corrected to the exact native result before running the full recorded schedule. The archived run includes every scheduled case without replacement.

## Check and replay

Keep the earlier application and scale experiments, their dependencies and Git object `984ab6ad177ad2cdf275f7890b427a0ae957b1a1` available. From the repository root use Python 3.11+.

```bash
bash scripts/project-preflight.sh
python3 -B tests/experiments/cell_bep52_resume/audit.py --brief
```

The checker recomputes source pins, roots, manifests, piece inventories, frame counts, declared budgets, expected weight digests, expiry outcomes and per-attempt accounting. The compressed round files are readable via `json.loads(zlib.decompress(base64.b64decode(raw)))`. Each endpoint usage array is connections, received and sent bytes, received and sent message attempts, refused connections and completed fetches. Raw clocks are nanoseconds. Brief groups use 0 for parent, 1 for Adapter and 2 for shifted Base. The suffix is the requested full-piece count, with zero denoting uninterrupted. Rows show average verified, reused, final payload, combined sent and extra sent bytes rounded down, then mean pause, independent inspection, final request, delivery and offline times in ms, median delivery ms and logical MiB/s through delivery.

The original worker additionally verified its binary, generated application helpers and all nine linked libraries. Offline checks without the build verify source and record consistency. New native signatures, cancellation and live timing require a replay. On Linux, provide a writable ext4 parent directory and an offline Cargo dependency cache. Start at normal priority. The example does not set cgroup quotas.

```bash
bash scripts/project-preflight.sh
d=tests/experiments/cell_bep52_resume
w=$(mktemp -d "${EXT4_TEMP:?}/cell-resume.XXXXXXXX")
export RUSTUP_TOOLCHAIN=1.95.0 CARGO_NET_OFFLINE=true CARGO_BUILD_JOBS=1
nice -n 10 python3 -B "$d/study.py" --work "$w/build" --out "$w/records" --temp "$w"
python3 -B "$d/audit.py" --records "$w/records" --work "$w/build" --brief
```

An optional `--cached` argument to both programs can identify a compatible prior locked library build. The application assembles test helper fragments into the new work directory only. The previous studies and repository crates remain unchanged.
