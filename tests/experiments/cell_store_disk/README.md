# Cell delivery on a local ext4 filesystem

This test repeats the direct and one-auxiliary-store cases of the sibling `cell_shared_store` experiment on a second Linux host. The content, owner checks, read limits and TCP quotas stay fixed. The runner moves all temporary seed, receiver, issuer and staging files between private ext4 and tmpfs directories on this host. It checks the mount type with `findmnt`. The release and network operations use the same locally built Rust binary for both conditions.

## Scope and controls

* Public build inputs are pinned at `984ab6ad177ad2cdf275f7890b427a0ae957b1a1`. A temporary example combines the existing public probe with the frozen support code. Cargo uses one build job, locked dependencies, offline mode and Rust 1.95.0. The complete runner uses nice +10.
* Each filesystem has four cycles. Each cycle starts with an independent generation 2 primer in a new private directory. Four generation 3 cases follow. Each method runs cold and from a copy of the checkpointed primer. Each case appears once at each position. Filesystem order alternates by cycle. No release is retried.
* One release contains three synthetic 524,376-byte F32 matrices, a 44-byte composition and a 30-byte runtime. The complete version has 101 pieces. A warm case needs 33 new pieces in two changed matrices and the runtime. Separate one-file seeds serve five cold files or three warm files on IPv4 loopback. Each request has one connection, 1 MiB each way, 256 messages and a 3 s request timeout. The receiver has 20 s. The unchanged seed controller has a 10 s readiness poll after sending the startup input. The observed startup interval also includes process creation, setup input and identity checks.
* Direct handles all files serially in the final CAS. Hybrid writes members 0, 1, 3 and 4 to that CAS and concurrently stages member 2 alone. The hybrid adds 524,376 bytes of piece writes per candidate. Warm staging copies 262,232 bytes before retrieval and 262,144 bytes during merge. These are application piece lengths. Database metadata, journaling and physical device writes are excluded.
* Each release uses its own temporary development authorization. A successful delivery requires the expected parent and release identities, native CPV4 verification, snapshot admission and typed reads. A new process repeats the authorization and typed reads after provider and staging removal. The verifier checks the exact frame lengths against both endpoints, both cache inventories and the expected 393,216 F32 values through per-matrix digests.

## Captured results

Each filesystem completed 4/4 primers and 16/16 first-pass candidates. Every one of the 84 providers per filesystem met the original readiness poll and completed a normal TCP session. The 52 matrix providers per filesystem reached readiness in 79.833–146.542 ms on ext4 (median 103.825) and 7.953–20.698 ms on tmpfs (median 15.499). The 32 small-file providers had medians of 12.472 and 3.244 ms respectively. No timed-out startup or incomplete release is excluded.

The same budgets and data produced identical counts per filesystem, including the four primers. Each received 1,476 pieces carrying 23,072,968 payload bytes. Each receiver group accounted for 23,120,040 RX and 36,768 TX application bytes including peer framing. Each filesystem incurred 4,195,008 extra piece-write bytes in its eight hybrid cases and completed 40 scans and 15,728,640 typed reads.

The table contains medians in ms for the four generation 3 releases per row. Rate is the sum of newly required bytes for completed releases divided by 1,048,576 and by the sum of receiver decision seconds. All four releases per row completed. Local setup pipes, owner material, headers below the application layer and filesystem traffic are outside the peer byte counts.

| Storage | Cache | Method | Fetch | Decision | CPU to decision | Through typed read | Controller elapsed | New MiB/s |
|---|---|---|---:|---:|---:|---:|---:|---:|
| ext4 | cold | direct | 293.000 | 312.063 | 92.251 | 326.192 | 689.024 | 4.8268 |
| ext4 | cold | hybrid | 281.818 | 401.412 | 130.237 | 415.091 | 801.653 | 3.5983 |
| ext4 | warm | direct | 134.947 | 153.892 | 63.106 | 175.669 | 464.975 | 3.2230 |
| ext4 | warm | hybrid | 91.118 | 198.951 | 83.393 | 213.657 | 487.196 | 2.4917 |
| tmpfs | cold | direct | 46.608 | 58.327 | 49.979 | 70.629 | 165.181 | 25.5046 |
| tmpfs | cold | hybrid | 36.889 | 59.529 | 67.241 | 77.579 | 174.053 | 25.1937 |
| tmpfs | warm | direct | 31.786 | 47.926 | 45.171 | 66.946 | 150.046 | 10.9573 |
| tmpfs | warm | hybrid | 21.821 | 45.842 | 55.136 | 64.968 | 154.614 | 11.9415 |

Decision measures setup and prefill, member fetches, merge, authorization and inventory through CPV4. CPU is summed across the receiver process. Controller elapsed also includes directory and copy preparation, issuer creation, provider startup and shutdown, stage cleanup, the typed read and independent read-only reopening. It excludes build time and cycle bookkeeping.

### Where the difference occurred

Each value below is the mean of four paired differences in ms, computed as hybrid minus direct. The verifier checks the four phase differences sum to the decision difference before rounding. The first table uses medians, which do not generally add.

| Storage | Cache | Setup and prefill | Fetch | Merge | Admission and inventory | Decision | Hybrid earlier |
|---|---|---:|---:|---:|---:|---:|---:|
| ext4 | cold | 8.145 | 1.826 | 95.083 | 1.062 | 106.116 | 0/4 |
| ext4 | warm | 47.421 | -45.171 | 46.007 | -2.719 | 45.538 | 0/4 |
| tmpfs | cold | 1.191 | -9.311 | 5.870 | 2.976 | 0.726 | 3/4 |
| tmpfs | warm | 2.783 | -10.026 | 3.703 | -0.221 | -3.761 | 4/4 |

For this ext4 warm case, the measured setup, merge and admission differences add to 90.709 ms. A mean fetch saving above that value would have been necessary to lower mean decision time with those other costs fixed. The observed saving was 45.171 ms. On tmpfs the warm decision improved, although mean controller elapsed increased by 0.841 ms. Comparing only fetch times would miss both distinctions. With four pairs per condition the sample supports a local scheduling choice, without establishing a stable policy for other machines or workloads.

### Multi-host boundary

On the earlier host the independent startup-only control in `../cell_shared_store/startup-replay.json` reached readiness for a single matrix on tmpfs twice, in 37.187 and 48.702 ms. Both ordinary-path controls hit the 10 s poll limit. A later mount-type query identified that host's `/tmp` as ext4. In the present capture the repository's temporary work area is ext4 and `/tmp` is tmpfs. The runner verifies the actual data paths rather than relying on the directory names. Both hosts used the same synthetic fixture and Rust probe source. Host load, CPU, compiler environment, device, mount settings, process scheduling, path, and concurrency differ. The startup-only comparison does not isolate any one cause. No samples were pooled across hosts.

The present evidence covers normal process exit and reopening. It leaves abrupt interruption, power loss, device cache durability, production data availability and public WAN transfer unresolved. It does not measure Hepta model quality or production release authorization.

## Reproduce

Keep `cell_shared_store`, `cell_multisource_delivery` and `cell_dht_pinned_retrieval` alongside this directory and retain the pinned Git snapshot. The offline checker uses Python 3.10 or newer and Git. It needs the unmodified tracked build inputs for the source comparison. Run from the repository root.

```sh
bash scripts/project-preflight.sh
python3 -B tests/experiments/cell_store_disk/verify.py
```

For a fresh run use a Linux account with initial nice value zero, a locally installed Rust 1.95.0 toolchain, an offline Cargo cache, a disk-backed repository and `/dev/shm` on tmpfs. Use a new private work directory. The verifier uses the records and source digests from that run. Timing, ephemeral ports and grant digests can differ. To use a separately staged copy of the frozen scripts, pass `--support /path/to/cell_shared_store` to both commands and keep its two fixture siblings in place.

```sh
bash scripts/project-preflight.sh
work=$(mktemp -d "$PWD/.git/cell-disk.XXXXXXXX")
export RUSTUP_TOOLCHAIN=1.95.0 CARGO_BUILD_JOBS=1 CARGO_NET_OFFLINE=true
probe=tests/experiments/cell_store_disk
nice -n 10 python3 -B "$probe/run.py" --work "$work" --out "$work/records"
python3 -B "$probe/verify.py" --records "$work/records"
```

An observed readiness timeout is retained as an attempted startup. It earns no release credit. If the primer times out, warm candidates in that cycle are explicitly skipped. Timing summaries cover completed releases only, and the checker exposes the startup and skip counts separately. An unexpected error stops the run. A verifier PASS means the stored observations reconcile. The completion count must still be read separately.
