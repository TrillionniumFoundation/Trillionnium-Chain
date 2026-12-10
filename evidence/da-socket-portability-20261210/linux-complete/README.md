# Fixed 395 DA candidate: independent Linux normal execution

This execution used actual commit
`3950844bab5c0347de0d456c03476f895a7c266f`, tree
`0d31204f26c7810f06dfc91f52516f773040f7bb`, on
`x86_64-unknown-linux-gnu` with Rust 1.96.0. It is a new execution, not a relabeling
or replay of the earlier ROG ML-DSA candidate job that failed on a missing root
fixture. Those earlier source and failure identities remain unchanged.

| Stage | Durable job | Result |
| --- | --- | --- |
| Fixed source preparation | `1a260f7b783-10ced-50c5` | Exit 0; 1,926 actual committed input paths and 1,837 generator paths matched; 162 available archives matched the lock checksums |
| Normal native execution | `1a260f9c151-10ced-50dd` | Exit 0; four consumers compiled; strict Clippy and workspace format checks passed; three normal controls passed |
| Retained evidence packaging | `1a26103af06-10ced-5169` | Exit 0; no native tests repeated |

The native task used a new private source root, Cargo home and empty build target.
It copied only the previously observed source objects and cached dependencies,
then imported the real b967 parent, 395 child and supplemental fixture objects.
There were no network downloads. The actual cgroup readback was
`cpu.max = 200000 100000` and `memory.max = 8589934592`.

## Observed checks

Locked, offline `cargo check --all-targets` and `cargo clippy --all-targets -- -D
warnings` passed for `trnm-crypto-primitives`, `trnm-protocol`,
`trnm-data-availability` and `trnm-mvcc-fee`. Workspace `cargo fmt --all -- --check`
passed. All 1,926 source input identities and bytes matched before and after.

The compiled DA test binary listed **1,025 tests** on Linux. Exactly **three**
normal controls ran: returned IPv4/IPv6 nonblocking and close-on-exec flags,
healthy concurrent peer requests, and valid reversed replies with a short tail.
All three passed. The other 1,022 tests were not executed in this task.
macOS listed 994 tests and ran the same three selected control IDs; these are six
platform executions of three unique controls, not a complete-suite result.

The original Linux Cargo metadata output has 710,371 bytes and SHA-256
`becc8af72a69adb7756ad1d84c14542f901e50d53550d4e9cf2d589caa84f98e`.
It contains 135 target-filtered packages/nodes and 26 workspace members. The
original argv, working directory, 28 manifest/lock input hashes and fixed
commit/tree are retained. The lock SHA-256 remains
`b255badd8a690bde171450f1a25449085411ffad53c8b72b21b507585431cea8`.

`two-platform-source-and-artifact-readback.json` compares retained original
outputs. Both platforms' 1,926-path source-map files are byte-identical, SHA-256
`53abfabb77769dcd4358be4830993f78a2d7314ee07efb833cf214d0dba2a3e6`, and their 28
manifest/lock hashes agree. The compiler messages contain `zeroize` for the
observed ML-DSA 0.1.3 and SHAKE 0.1.0 artifact units on both platforms. This is
observed feature correspondence, not a memory-erasure proof.

## Complete retained-file collection

`original-linux-evidence-cas.tar.xz` is **1,430,028 bytes**, SHA-256
`beaea8759b63cc3bae128b2ff7833d49b1b81737d4eefee43855dc9bf2365f38`.
Its uncompressed tar stream is **9,543,680 bytes**, SHA-256
`fb4da43cf3ef7c43e4426ae63258983971641ff4da3c778b7beca58ee0cf9e71`.
`INDEX.json` has SHA-256
`c6a110377cd17aeeaca8278aba2daf335314025d0ec1ae08b108fb861defc4cc`.

The archive maps all **134 retained original files** in these two stages and
their owner scripts to **82 distinct byte objects**. Only byte-identical objects
are deduplicated. Original paths, byte counts, hashes and modes remain in the
index. Compiler and selected-test stdout/stderr are preserved in full.

With Python 3.10 or newer and its standard library:

```bash
python3 -I -B verify_original_linux_evidence.py original-linux-evidence-cas.tar.xz
python3 -I -B verify_original_linux_evidence.py original-linux-evidence-cas.tar.xz --restore /absolute/new/evidence-directory
```

The reader checks the archive, every object and every original filename,
38 command receipt/stream bindings, the three normal test outputs, the 1,926
before/after source paths and the actual resource-controller records. Its
optional restore path must not exist. A separate local restore passed with exit
0; `VERIFY_EXECUTION.json`, `VERIFY.stdout` and `VERIFY.stderr` retain that run.
The reader neither executes target content nor uses the network or Git. It is
not independent attestation of the original remote execution.

Three original `git cat-file --batch` stdout streams were not persisted by their
original commands. Their receipts explicitly retain the actual hash/length with
`stdout_retained=false`; the source maps and Git commit remain available. The
archive preserves this original retention boundary. Build binaries remain in
the task's private target; the retained artifact receipt binds the executed
binary's path, size and SHA-256 without duplicating the build cache.

All qualification and production activation flags remain false. These controls
do not establish cross-region throughput, independent provider availability,
72-hour durability, complete model execution, whole-chain quantum security or
the Apple concurrent fork/exec exclusion assumption. No production flag,
historical source map, alert state or original failure was altered.
