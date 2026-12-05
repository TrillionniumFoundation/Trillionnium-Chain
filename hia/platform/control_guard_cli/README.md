# Offline HIA local guard CLI

This is an isolated Linux x86-64 executable for the existing
[local guard session](../../src/control_plane/LOCAL_GUARD.md), not an admission
service or deployment hook. Input is exactly one raw `NCPG0001` session on stdin;
EOF marks the end of the input. No arguments are accepted. On success stdout is
exactly the original raw receipt table, including its length/count header. On
whole-session refusal stdout and stderr are empty. A per-plan refusal inside an
otherwise valid session is represented by its original result row; it is not a
process failure. Nothing is read from or written to a project or active config.
Each invocation has fresh private state and the caller still chooses the key.

The 1 MiB CLI input and output envelopes match the existing qualification I/O
budget; they are not new network or protocol limits. Input over the envelope
returns 111 before f0, malformed in-envelope input retains original error 100,
and admitted HIA statuses (10–12 and 100–103) are returned unchanged. Adapter-only statuses are 110
(additional argv), 111 (input over cap), 112 (stdin/stdout syscall failure when
returned), and 113 (unexpected ABI output or munmap failure). Stdout is written
only after f0 completes and the staged output length is checked. A write failure
can truncate external output; kernel signal behavior is not redefined. Readers
must check the exit status and exact receipt length. Like any pipe-driven
executable, the process can wait for a peer; the qualification driver supplies
a finite execution and cleanup deadline.

All guard policy, streaming hashes and strict Ed25519 are unchanged HIA
and use the pinned compiler's `selfhost_elf` object profile, which exposes
only f0 and imports calloc/free. Pinned *flat* mode does **not** admit the
existing owning module: a minimal well-typed allocator-bearing module is
rejected; it is not silently routed through the Direct backend. The GNU
assembler/linker are explicit hosted build tools for the mechanical
[Linux ISA adapter](linux_x86_64.S) and its two allocator symbols.
This adapter does only bounded stdin/stdout, supplies distinct zeroed input,
output and scratch ranges, and provides calloc/free using anonymous RW
mmap/munmap. Unsigned multiplication overflow, allocations above input cap +
176, and kernel mmap failures return null. Each mapping has its own length
header and 16-byte-aligned zeroed payload. At most three mappings are admitted,
and a nonzero live-mapping count after f0 is an adapter failure before output. Verified HIA ownership and normal ABI
calls govern those internal allocator pointers. The final ELF has no dynamic
loader, libc, interpreter, policy proxy or runtime subprocess. The adapter is
reviewed ISA source, not HIA source or a formal verifier.

With the qualified compiler environment and locked Rust toolchain available:

```sh
bash scripts/project-preflight.sh
python -m hia.platform.control_guard_cli.build --output /new/physical/guard-build
/new/physical/guard-build/control-guard < session.bin > receipts.bin
cargo fetch --locked --manifest-path trillionnium/Cargo.toml
TRNM_HIA_GUARD_CLI_OUTPUT=/new/physical/guard-evidence \
  python -m unittest hia.tests.test_control_guard_cli -v
```

The qualifier builds the complete unchanged Rust guard and its strict real
signature provider, runs the original retained tests, uses actual Rust signatures
as input, and compares on real child processes. It separately exercises the CLI
length boundary, typed EOF, process-local signature custody, and actual kernel
address-space refusals with no output. Build and observed raw receipts are
retained in the evidence directory. This is no claim of activation authority,
persistent node integration, whole control-plane migration, or Rust retirement.
