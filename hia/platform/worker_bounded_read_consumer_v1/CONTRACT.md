# Ordinary Worker native bounded reader

The explicit `worker-bounded-read-candidate` feature and
`TRNM_WORKER_BOUNDED_READ_PROFILE=selfhost` select the qualified native HIA reader
at the ordinary Worker proc-file boundary. Selecting only one of this pair is
an error. Host and target must both be Linux x86-64, with the actual Rust 1.95.0
compiler at commit `59807616e1fa2540724bfbac14d7976d7e4a3860`.

## Call and ownership

The source retains the original read_bounded function unchanged. Conditional
imports select the native implementation without editing the two existing call
sites, complete child scan, retries, pidfd ownership checks, or cleanup deadline.
The shared Rust adapter owns its File and Vec. Eight actual HIA functions decide
the 32-byte probe, reserve order, adaptive read sizes, short reads, EINTR, EOF,
errno and the 1 MiB plus one-byte limit. The assembly transport performs one
Linux read syscall. No file descriptor is reopened, duplicated or sought.

## Publication

The publisher binds 36 current Git source files, including itself, the native
producer, original and selected adapters, original I/O fixtures, integration
code, tests and build loader. Sources require their exact regular-file modes;
the original executable preflight uses 0755 and all other declared sources use
0644. The manifest and lowercase archive hex are separate outputs. The loader
accepts only the exact 27,300-byte qualified archive and pinned HIA compiler
identity.

Publication first executes the committed native producer and all thirteen
original/native I/O methods, fifteen source controls, strict Clippy and format
checks. It writes two external candidates. Installation and a normal source
commit are required before the ordinary qualifier accepts them. The native
producer compiles its captured toolchain source bytes directly at their actual
path; a valid stale bytecode cache cannot substitute its implementation.

    HIA_TOOLCHAIN_ROOT="$PINNED_HEPTA_SOURCE" \
    python3 -I -B hia/platform/worker_bounded_read_consumer_v1/publish.py \
      --root "$CHAIN_ROOT" --head "$CHAIN_HEAD" \
      --compiler "$HIA_NATIVE_COMPILER" --rust-bin "$PINNED_RUST_BIN" \
      --output "$PUBLICATION_OUTPUT"

## Ordinary execution

After the two outputs are committed, execute:

    python3 -I -B hia/platform/worker_bounded_read_consumer_v1/qualify.py \
      --root "$CHAIN_ROOT" --head "$CHAIN_HEAD" \
      --rust-bin "$PINNED_RUST_BIN" --output "$QUALIFICATION_OUTPUT"

The qualifier runs 22 real Git and filesystem controls, both complete ordinary
Worker test profiles, strict Clippy, and the actual CLI. Both profiles retain
all original methods and add two ordinary-call tests. It checks both complete
native text sections at their actual exported symbols, retains complete ELFs,
and exercises the actual compiled build scripts on labeled complete-source
fixtures. No ignored or filtered ordinary methods are accepted.

Qualification covers this bounded reader. Other native Worker profiles require
their own refreshed source bindings and coexistence runs. This candidate does
not retire a Rust package, activate deployment, establish an arbitrary
concurrent-file snapshot guarantee, or qualify AArch64 execution.
