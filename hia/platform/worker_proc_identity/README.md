# Native Worker proc identity reader

This component executes the retained Worker's bounded `/proc/<pid>/stat` read
and identity parse in one static Linux x86-64 process. The normal executable
accepts a PID, opens the proc path itself, reads from the descriptor it actually
holds, closes that descriptor, and calls the exact compiled
[HIA identity parser](../../src/worker_agent/proc_identity.hepta). Its result
cannot be populated with a caller's claimed process identity or supplied stat
bytes.

The original operations are `descendant_owner::read_bounded`, `parse_identity`,
and `identity` in
[command_runtime_exec.rs](../../../trillionnium/crates/trnm-worker-agent/src/command_runtime_exec.rs).
The original file remains the independent comparison source. This component
does not close the full Worker process-supervision or process-control authority
work: PID reuse checks, descendant adoption, pidfds, child signaling, pipe
ownership, command deadlines, and the runtime owner's integration are separate
operations.

## Runtime contract

`proc-identity.elf` requires exactly one process argument (`argv[0]`). Stdin is
exactly one little-endian `u32` PID followed by EOF. The executable has no path,
descriptor, qualification-mode, or claimed-identity runtime option. PID zero
and the entire `u32` range retain the original lookup semantics.

The executable privately formats `/proc/<decimal pid>/stat` and opens it with
`openat(AT_FDCWD, ..., O_RDONLY | O_CLOEXEC)`. It reads at most 1,048,577 bytes,
which is the original `MAX_PROC_BYTES + 1` bound. A successful EOF with at most
1,048,576 bytes reaches the parser. A larger input is a limit error before any
UTF-8 or numeric parsing. The 1,114,112-byte private anonymous mapping holds the
path, record, and raw bytes in nonoverlapping regions.

The held proc descriptor is closed exactly once on ordinary EOF, read error,
or limit failure, before output publication. The actual `close` result is
reported. A close error neither replaces the original operation's outcome nor
causes a retry; this preserves the original Rust `File` drop behavior and avoids
retrying a potentially reused descriptor. Interrupted open, read, and write
operations are retried. The original synchronous read helper has no embedded
wall-clock deadline; this adapter does not add one. Qualification runs own a
five-second external deadline and kill/reap only their newly created processes.

Only actual `ENOENT` becomes the original `None` result, including `ENOENT`
returned from a read. `EACCES`, `EIO`, `ESRCH`, `EBADF`, and other errors remain
errors. Every unsuccessful semantic result leaves the 20-byte identity region
zero. Success contains the parser's actual PID, parent PID, process group, and
start time; it does not substitute the requested PID into the parsed identity.

### Result record

The fresh `WPIO0001` namespace is a private, 64-byte little-endian observation
record, described in [abi.json](abi.json). It changes no retained Worker wire
format or stored schema.

| Offset | Size | Value |
| --- | --- | --- |
| 0 | 8 | `WPIO0001` |
| 8 | 4 | Outcome: 0 some, 1 none, 2 OS error, 3 parser error, 4 input limit |
| 12 | 4 | Zero on success; otherwise positive errno, parser error, or limit code 100 |
| 16 | 4 | Requested PID; zero in the separate qualification entry |
| 20 | 4 | Stage: 1 open, 2 read, 3 parser, 4 bound |
| 24 | 8 | Number of bytes actually read from the held descriptor |
| 32 | 4 | Parsed PID |
| 36 | 4 | Parsed parent PID |
| 40 | 4 | Parsed process group |
| 44 | 8 | Parsed start time |
| 52 | 4 | Reserved zero |
| 56 | 8 | Signed `close` syscall result; `-4096` means no descriptor was opened |

Parser detail codes 1–7 preserve the independently qualified parser's UTF-8,
shape, PID-prefix, empty-number, invalid-digit, overflow, and field-count
distinctions. A complete record exits zero even when it reports an operation
error. Malformed transport exits 64 without a result. Setup or delivery failure
exits 71; signals and timeouts remain execution failures. Callers must inspect
the complete record's outcome, rather than interpret process exit zero as a
successful identity lookup.

## Native construction and source binding

[emitter.hepta](emitter.hepta) is compiled and executed by the pinned native
HIA compiler. It constructs the static ELF and appends the exact, resolved
machine text from the same stock-compiled identity parser used by the kernel
tests. Its build-only envelope is `(mode:u64, parser_length:u64, parser_text)`;
the mode is never a runtime argument. Malformed envelopes and insufficient
output capacity return `0xfffffffe` without changing output or scratch.

[adapter_linux_x64.S](adapter_linux_x64.S) is a build-only independent reference
listing. The builder reconstructs that listing, checks its frozen source and
machine-code digests, rejects relocations, and checks every syscall and call
site. The bytes produced by the actual HIA emitter must match the independently
reconstructed reference exactly. The reference assembler is never used as a
fallback product emitter. The source-authoring tool
[generate_emitter.py](authoring/generate_emitter.py) can reproduce the checked-in
HIA source, and `--check` verifies its exact match.

The executable has one RX load segment, a nonexecutable RW stack, and no ELF
interpreter or dynamic loader. Its runtime uses only `mmap`, `openat`, `read`,
`close`, `write`, and `exit`; the appended identity parser is independently
checked to contain no syscall instructions and no imports. Python, Rust,
binutils, and the HIA compiler are build or qualification tools. None is used by
the produced runtime executable.

The builder captures the compiler pin, all composed HIA inputs, its supporting
build files, and inspection tools, then checks them again before publishing a
build receipt. The parser machine text is copied without patching; its only
adapter call target is image offset 4096.

## Separate inherited-descriptor qualification image

The default build emits only `proc-identity.elf`. An explicit build request can
also emit `held-reader-fixture.elf`, whose separate ELF entry adopts inherited
fd 0 as the raw input descriptor. It does not parse a PID or open an arbitrary
path. The fixture permits real regular-file, directory-error, and oversized-file
observations that normal procfs cannot reliably produce on demand.

The two images differ only in byte 24, within `e_entry`: normal entry
`0x4000b0`, fixture entry `0x4000b4`. Every other byte is identical, including
the common bounded-read, close, parser-call, and output body and the entire
compiled HIA parser. The builder independently checks this equality. No fixture
flag or injected fd is accepted by the normal executable. Fixture observations
are explicitly labeled separately from genuine PID/procfs observations.

## Qualification

After the standard pinned HIA environment and exact retained Rust toolchain are
configured, run from the repository root with a fresh output directory:

```sh
python3 -m hia.platform.worker_proc_identity.build --output /tmp/trnm-proc-build
python3 -m hia.platform.worker_proc_identity.qualify --output /tmp/trnm-proc-qualification
python3 -m unittest hia.tests.test_worker_proc_identity_owner
python3 hia/platform/worker_proc_identity/authoring/generate_emitter.py --check
```

The qualifier records 36 actual runtime observations and 28 independent Rust
comparisons. The Rust driver extracts the original five declarations verbatim,
compiles them with the repository-pinned Rust version, executes the original
real I/O, and projects its result for exact comparison. It does not replace the
original reader or parser with a host-language model.

Coverage includes:

- One owned child with physical invalid-UTF-8 and valid command names, an
  unreaped zombie, and the same child after reaping. A held pidfd anchors these
  observations, and only this fixture's own child is signaled during cleanup.
- Actual publication blocked in a full stdout pipe. While the native process is
  physically blocked in `write`, its fd table is inspected to show that the proc
  descriptor has already been closed; its eventual output then matches the
  original identity.
- Thirteen real files covering all parser error classes, exact 1 MiB input,
  invalid UTF-8 at the exact bound, one byte over the bound, and a 2 MiB file.
  Shared open-file offsets independently confirm that no more than 1 MiB + 1
  bytes were consumed. An actual directory read produces and preserves `EISDIR`.
- Seven protocol refusals: short PID records, extra payload including a claimed
  identity, and an attempted runtime fd argument.
- Eight kernel-enforced fault cases in newly created qualification children:
  open `EACCES`/`ENOENT`; read `EIO`/`ENOENT`/`ESRCH`/`EBADF`; and close
  `EIO`/`EINTR`. The original Rust reader is run under an equivalent filter after
  its dynamic loader has finished. A filter-denied close is reported separately:
  it does not claim pre-exit descriptor closure, and the process's final exit
  performs teardown.

The receipt does not claim an observed syscall trace or an observed
single-`EINTR` retry followed by completion. The adapter's retry and single-close
branches are bound to the independently reviewed fixed machine code. On the
development host, an attempted `strace` probe failed with `PTRACE_TRACEME` /
`PTRACE_SETOPTIONS` `EPERM`; that failed observation is not a successful trace.
Finite qualification deadlines remain distinct from production command
supervision, which is still open.
