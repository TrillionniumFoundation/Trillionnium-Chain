# Which native tests completed?

Two complete inventories have failures. A separate, narrower Cell replay
succeeded. These are distinct observations of the same Rust tree
`a60131473c1c9e2780703eec8b4c58e192b174ce`. They grant no release,
worker, training, payment, final use or model adoption authority.

## Matched all-feature inventory

Both runs used the binaries of commit
`43c7de4414a54b6030d5e5f6acd9612dbb34df69`, Rust 1.95.0 and the same
native lockfile. The first was a workspace Cargo run with all targets,
all features and no fail-fast. It experienced storage quota errors.
The second directly ran the same 458 test executables, checking their
digests before and after invocation. It used the corresponding crate as
working directory, two distinct binaries at a time and one libtest
thread per binary. Scheduling used descending outer duration from
the first run, breaking ties by source path. The sum of the second
run's per-process durations is 3,759.48 s. The elapsed wall clock is
different because invocations overlapped. Changes in disk pressure,
workload and launcher are confounded.

| Quantity | Cargo | Direct |
|---|---:|---:|
| Passed cases | 6,330 | 6,362 |
| Failed cases | 42 | 10 |
| Ignored cases | 92 | 92 |
| Binaries with at least one failed case | 21 | 8 |
| Binaries with no executed cases | 62 | 62 |
| Of these, binaries with no cases at all | 56 | 56 |
| Nested summaries excluded | 5 | 5 |

All-feature metadata identifies 344 integration test targets, 24 libraries,
12 binaries and 78 examples. Cargo includes those examples with
`--all-targets` even though their metadata says test=false. The one build
script is excluded. The [metadata check](tree.py) verifies this distinction
and reconstructs the original schedule digest.

The [reducer](reduce.py) uses the final outer summary for each binary,
checks the count at the start and checks both failure lists. It compares
the complete sets of rendered test names and ignored names across the
two invocations. Per-target hashes cover sorted distinct names with LF
terminators. The case identifier is the pair of source path and test
name. Within a target, line order can differ.

| Transition | Executed cases | Targets |
|---|---:|---:|
| No failure in either run | 6,329 | 436 |
| Failed only under Cargo | 33 | 14 |
| Failed only on direct invocation | 1 | 1 |
| Failed in both | 9 | 7 |

Each failure gets only the markers in its own captured output. Eight
direct failures carry PUBLIC_HOST_KERNEL_PARENT. One carries
PUBLIC_HOST_PROCESS_CAPACITY, the new failure. The remaining direct
failure, actual_pinned_peer_cli_follows_native_blocks_and_closes_shared_owner,
reports Disconnected. A different case in the same target reports a
parent condition. Attributing both to that condition would be inaccurate.
Under Cargo the counts were eight parent, two disconnected, three explicit
quota and 29 without any of these markers. Markers alone do not determine
cause. No refusal was overridden. A new full run in a qualifying
environment is needed even if selected follow-ups pass.

The [Cargo rows](roster14read.jsonl), [direct rows](independent14.jsonl)
and [case records](names31.jsonl) are reduced observations. Raw logs
and binaries remain local. The original Cargo log SHA-256 is
`67dda284cb4d9e5cb54adfff0f5f501b32e705488810475cbaeb5bb9a32f9f87`.
The schedule can be reconstructed byte for byte from the second file.
The hashes identify the observed records. Independently deriving the
name sets again needs both raw logs.

## Separate full-source check with scoped tests

The [reduced receipt](scoped.json) is for
`e41783be6085e74f405ef79772fd8ca3f5a5931c`. Its native tree is identical.
The auxiliary lockfile and the replay code changed between runs.
The [successor runner](../../ci/check_native_cell_successor.py)
completed 24 commands with source checks before and after each.
The locked graphs contained 26 members and 182 packages by default,
187 packages with all native features and 1 member with 153 packages
in the auxiliary workspace. It checked package identities, formatting,
canonical plan, inventory, encoding vectors and strict Clippy. Ten bridge,
twelve funding, twelve Cell and four task controls passed. One compile-fail
rustdoc behaved as expected. The earlier attempt on af10920 hit a storage
limit and is a failed observation. This result covers a fresh build on
the named successor. Hosted qualification and deployment remain separate.

* The complete local report SHA-256 is
  `48526b619d1139f6fea03d8526e89554fcb755ee016da9c8677971398cce3fd5`.
* The original pre-run and post-run source receipts had the same SHA-256
  `35ecdbd4aa1c74af11e7e611ea9adba522cf1c57c92faad3c137bcb4d625fe48`.
* Paths, raw output and compiler scratch locations are omitted.
  The reduced report retains command labels, log digests, return codes,
  source checks, binary digests and exact test names.

## Replay

Run the repository preflight at the root. In this directory Python 3.11+
can verify the published reductions without building the native code.

```sh
python3 -OB compare.py
python3 -OB tree.py
python3 -OB scope.py
python3 -OB test_compare.py
```

Run `python3 -OB tree.py --cargo` on a clean checkout with the named
Rust tree to compare the schedule with every locked test target. To
repeat the scoped controls from the repository root on a compatible
full checkout, provide two fresh disjoint paths outside the repository.

```sh
python3 -B scripts/ci/check_native_cell_successor.py --expected "$(git rev-parse HEAD)" \
    --out "$NEW_REPORT" --target "$NEW_TARGET"
```

A new run produces its own receipt. Source commit, local binary digests
and durations can differ.
