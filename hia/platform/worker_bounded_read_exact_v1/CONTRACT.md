# Worker bounded read with native HIA scheduling

This source candidate implements the Linux x86-64 bounded File reader. Ordinary Worker selection remains pending committed production and consumer qualification.

The oracle is the literal read_bounded function from command_runtime_exec.rs at M8. File::open, owned descriptor, typed errors, the 1 MiB limit and one extra probe byte are preserved. The assembly transport performs one read syscall. HIA decides probing, reserve requests, each read size, append acknowledgement, EINTR retries, EOF, errno and limit results. Rust retains ownership, Vec allocation and typed error construction at the ABI boundary.

## Pinned behavior

The reference is Rust 1.95.0 commit 59807616e1fa2540724bfbac14d7976d7e4a3860, library/std/src/io/mod.rs: default_read_to_end with an empty Vec, no size hint, and Take<File>. A 32-byte stack probe precedes the first, infallible append. Later full buffers request try_reserve(32) before any next read. Read sizes follow actual spare capacity, the initial 8192 maximum, full-read growth and the two-short-read uncap rule. Take clips each request to 1048577 minus bytes already read. Exhausting that budget makes no further syscall; reserve ordering is retained.

This state machine covers direct Linux File reads. They do not report initialized but unwritten spare bytes or both data and an error. It does not implement arbitrary Rust Read objects. An allocation failure in the initial append terminates through the original Vec allocation handler; later try_reserve failures become the original typed OutOfMemory error. Descriptor identity, close-on-exec and closure on return remain obligations.

Reference: https://github.com/rust-lang/rust/blob/59807616e1fa2540724bfbac14d7976d7e4a3860/library/std/src/io/mod.rs

## Callable protocol

Input is exactly 96 bytes: BRD2, u32 phase, then u64 total, actual capacity, raw signed read result, requested bytes, unclipped planned bytes, maximum read size, consecutive short reads, and four zero reserved words. Phases are initial=0, probe reply=1, probe append acknowledged=2, reserve acknowledged=3, vector read reply=4 and vector commit acknowledged=5.

Output is 64 bytes: u64 action, total, detail, planned bytes, next maximum, next short count, next phase and zero. Actions are EOF=0, probe read=1, append probe=2, reserve=3, read into spare Vec storage=4, commit initialized bytes=5, errno=6 and length limit=7.

Validation precedes output publication. Invalid input returns u32::MAX; valid input with output shorter than 64 returns u32::MAX-1. Scratch is unused. Read responses are bounded by the preceding requested size and actual live storage. HIA retains no descriptor, pointer or process-global state.

## Qualification

Retain complete emitted code and the actual caller ELF. Compare the literal original function and native candidate on stable files, real FIFO interruption, descriptor lifetime, exact syscall request traces, allocation failure in isolated subprocesses, and controlled filesystem changes at observed read boundaries. Observer wrappers call the actual syscall and preserve its return value. Fixture controls are labeled separately from production executions. Finite tests do not establish a snapshot guarantee for every concurrent modification, an AArch64 implementation, release activation or whole-chain completion.

## Reproduce on the committed source

The qualifier binds its actual Git root, full commit, complete source roster,
logical index, flags and physical source identities. Fifteen real Git and
filesystem controls cover hidden changes, aliases, missing inputs, modes,
source replacement and a timestamp-valid stale bytecode cache. The native
builder compiles the captured toolchain source bytes at their actual path. Its caller fixture retains the literal original function.
Thirteen native/original methods and strict Clippy run from fresh external
directories. Ten allocation subprocesses retain both streams and their status.

    HIA_TOOLCHAIN_ROOT="$PINNED_HEPTA_SOURCE" \
    python3 -I -B hia/platform/worker_bounded_read_exact_v1/qualify.py \
      --root "$CHAIN_ROOT" --head "$CHAIN_HEAD" \
      --compiler "$HIA_NATIVE_COMPILER" --rust-bin "$PINNED_RUST_BIN" \
      --output "$QUALIFICATION_OUTPUT"

The native compiler and Hepta source are checked against the original locks.
Use the actual Rust 1.95.0 binary directory. Output must be a fresh directory
outside the checkout. The command builds the HIA archive, runs the genuine
caller comparisons, and preserves the complete resulting ELF. It does not
select this reader in the ordinary Worker or alter the original Rust caller.
