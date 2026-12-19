# Native Worker journal atomic replacement

This component implements the complete retained `atomic_write(path, bytes)`
helper from `trillionnium/crates/trnm-worker-agent/src/worker_journal.rs`.
The callable shared image and the ordinary executable perform the actual file
creation, writes, synchronization, metadata checks, rename and cleanup. They
contain no Rust/Python journal implementation, host business proxy or fixture
table. This component does not retire the Worker package or implement the
separate JSON append, encode, snapshot-lock or task-state operations.

## Exact helper ordering

The native path parser first requires a Rust-compatible `file_name`. It then
requests exactly sixteen entropy bytes, builds the original temporary basename
`.` + raw basename + `.` + 32 lowercase hexadecimal digits + `.tmp`, and joins
it to the original nonempty parent or `.`. Only then does the temporary-open
boundary reject embedded NUL bytes. Paths retain arbitrary Unix bytes; they are
not decoded as UTF-8. Trailing slash/dot components normalize as Rust `Path`
does, while internal `..`, leading relative dot and non-UTF-8 bytes remain.
The original raw destination is retained separately for rename and its named
check. The parser derives from a separately reviewed 2,717-case actual Rust
1.95 comparison; that development observation does not itself qualify this
complete component.

The temporary file opens write-only with `O_CREAT|O_EXCL|O_NOFOLLOW|O_CLOEXEC`
and mode 0600. It deliberately does not acquire the additional `open_regular`
read, nonblocking, ownership, mode or link-count policy. `write_all` retries
EINTR and advances after short writes; zero progress returns the original
WriteZero category. File and parent `fsync` retry EINTR. Rename and cleanup
unlink do not retry EINTR. Both named checks obtain named metadata before
descriptor metadata, then check named regular-file type and device/inode.
The actual parent opens read-only with CLOEXEC and follows the original path
semantics; no extra DIRECTORY or NOFOLLOW constraint is introduced.

After a closure error, the temporary name is unlinked once and that cleanup
error is suppressed. No cleanup unlink occurs when temporary open itself
fails. The parent descriptor drops immediately after its sync attempt. The
temporary descriptor remains live through outer cleanup and then drops using
the qualified original debug EBADF guard and non-retried close. A failure after
rename can leave the replacement destination in place: this helper does not
promise rollback or transactional recovery from power loss.

## Original GNU entropy backend

The native implementation follows the pinned `getrandom` 0.4.2
`linux_android_with_fallback` backend. It resolves the actual `getrandom`
platform symbol with `dlsym(RTLD_DEFAULT, ...)`, performs its zero-length cold
probe, and caches either that function pointer or the unavailable sentinel.
Cold ENOSYS/EPERM select the file fallback. Other cold errors retain the real
function, and later warm errors do not silently switch backend. Publication
uses the original intentionally unsynchronized relaxed pointer cache; races
can initialize and probe more than once.

The fallback uses the original acquire/release cached-FD protocol with -1 and
-2 sentinels, a CAS initializer and private futex wait/wake. It opens
`/dev/random` with CLOEXEC, polls readiness with EINTR retry, closes that
descriptor, and then opens `/dev/urandom` with CLOEXEC. Successful initialization
caches the actual descriptor for the image lifetime. Failure resets the state
and wakes waiters, allowing a later retry. Entropy reads and function calls
advance after short success and retry EINTR. Zero, invalid over-count or
unexpected negative returns preserve getrandom's internal error category.
Nonpositive errno becomes the original ERRNO_NOT_POSITIVE internal error.

Dynamic imports are limited to libc startup/abort and the actual entropy
platform primitives `dlsym`, `__errno_location`, `open`, `poll`, `read`, `close`
and `syscall`. Those calls are an explicit platform ABI, not a runtime journal
delegate. Dynamic function resolution is completed before invocation using
BIND_NOW and GNU RELRO. The build retains the real native linker, link trace,
libc script, libc image, nonshared archive and system loader identities and
bytes. The ordinary executable uses the actual system loader and libc startup;
loading the callable library does not run ordinary stdio initialization.

## Native composition and private ABI

The exact qualified Worker journal file image is embedded unchanged in separate
RX and RW sections. The source-owned linker script enforces its original
8,192-byte RX-to-RW offset. The writer uses only the explicitly bound internal
metadata, checked-close and ordinary-stdio functions. It does not manufacture a
file owner for its write-only temporary descriptor. No loaded segment or stack
is both writable and executable.

`worker_journal_write.h` specifies the System V x86-64 callable ABI. The inputs
are two live immutable borrowed spans: raw path and arbitrary contents. The
original helper imposes no 64 MiB or JSON-row limit, and this entry adds none.
It retains neither span and publishes no owner. Status zero means success;
other results preserve stdio errno, the original semantic error or the wrapped
getrandom error classification. Native allocation failure has its own category.
The original entropy error is formatted into anyhow context; the status ABI
does not pretend it remains a typed downcastable getrandom error.

Private native path allocation uses an anonymous mapping rather than Rust's
sequence of OsString/PathBuf/format allocations. Exact allocator growth,
allocation panic/unwind behavior, diagnostic backtraces and libc interposition
outside the named entropy ABI are not parity claims. The debug-only impossible
futex/readiness assertions abort in this private image; Rust panic unwinding
and its text are not reproduced. These scope limits must remain visible in
qualification rather than being counted as full process-runtime equivalence.
Real kernel entropy, file errors, error priorities, observable mutation and
descriptor ordering still require their actual original/native differential.

## Ordinary process protocol

The executable accepts no command-line arguments. Each request consists of
four little-endian u64 values `(1, path_length, bytes_length, 0)`, followed by
the exact path and contents bytes. Each response is 32 bytes: `WJWRITE1`, a
little-endian status and two zero words. Multiple requests share the same
native entropy and statx caches. Clean EOF exits 0; malformed/truncated/input
I/O framing exits 64; allocation or output transport errors exit 71.

Normal startup and stdio reuse the qualified Rust-compatible standard-FD
sanitization, SIGPIPE ignore, 8,192-byte buffered input, first-read versus
read-exact EINTR behavior, EBADF handling and last-LF stdout transaction split.
Each response is explicitly flushed. The callable API does not change signal
policy or sanitize the host's standard descriptors.

## Reproducible HIA construction

Run `bash scripts/project-preflight.sh` before editing or building. With the
repository-pinned Hepta revision and exact native compiler configured, use:

    python3 -B -m hia.platform.worker_journal_write.build --output /private/new-build

The checked-in HIA emitter constructs the complete relocatable ELF object.
The actual pinned native compiler builds and executes that emitter; its result
must equal a separately assembled reference before the native linker consumes
it. Reference assembly is a refusal check, never a product fallback. The build
retains complete compiler input/output, source and tool identity, emitter
refusals, the actual emitted object, both linked artifacts and all platform
link inputs. Construction success does not imply semantic qualification.

## Complete qualification gate

The dedicated test constructs both the actual HIA native products and an
original Rust 1.95 callable/ordinary adapter. It inserts the complete `parent`,
`check_named_file` and `atomic_write` declarations without editing their bodies.
Its original dependencies are an offline, locked projection of the complete
original Cargo graph with the original getrandom `sys_rng` feature and no
additional getrandom `std` feature. Selected GNU entropy sources, actual
compiler bytes, dependency libraries and raw build streams remain available.

The gate requires 40 original/native kernel-control cases, four independent
default-libc cases, 42 ordinary-process controls and four actual C11/C++17
executions against both implementations. Each C consumer writes and verifies
67,108,865 bytes through a read-only input mapping with guard pages, canaries,
a raw non-UTF-8 path, replacement, empty content, closed stdout and unchanged
callable SIGPIPE policy. This preserves the original helper's domain beyond
the separate journal reader's 64 MiB bound.

Kernel controls retain their actual USER_NOTIF request and response bytes.
Every reply supplies a kernel error or continues the real syscall. The short
write case uses a real file-size limit, actual seven-byte progress and the
subsequent real EFBIG refusal. The controller never fabricates successful
entropy, metadata, write, rename or sync results. Every requested error branch
must be reached; an unobserved branch cannot count as a pass.

Some glibc versions satisfy entropy through a vDSO path without an
interceptable syscall. Default-libc successes are therefore retained
separately. Error-control subprocesses load the same reviewed, source-bound
qualification-only `getrandom` provider for both implementations. It only
forwards to real `SYS_getrandom`, adds no journal logic or replacement entropy,
and never enters the delivered product. Its source, complete native forwarding
instructions, actual compiler and linker, platform inputs and loaded symbol
identity are checked independently. Optional compiler-generated ENDBR64 is
admitted without changing the syscall arguments or result.

The independent reader applies every relocation in the fixed HIA-produced
object itself, then compares all linked business instructions, constants,
initial state and the complete embedded file image. It decodes every PLT/GOT
slot and requires the exact limited libc imports, BIND_NOW and GNU RELRO.
This binds actual linker output without assuming all hosts share one linked
ELF hash or a particular glibc version. The original and native observations
must use the same actual host libc bytes and version. A successful run on one
host does not claim that another CI image has been exercised.

The reader also checks exact compiler/core/wire/object identities, original
dependency construction, raw kernel responses, required control reach,
directory bytes, descriptor lifetimes and ordered original/native syscalls.
Ordinary controls cover actual input and output errors, closed standard
descriptors, raw paths, directory targets, symlink and hardlink replacement,
read-only destinations and lengths outside the signed allocation domain.
Twenty-nine retained negative controls must be refused again during final
readback, including jointly resealed compiler receipts, linked instructions,
platform call targets, wrong original/native results and fabricated successful
kernel replies.

Run the complete source-bound gate with a fresh private evidence directory:

    HIA_WORKER_JOURNAL_WRITE_EVIDENCE=/private/new-evidence \
      python3 -B -m unittest hia.tests.test_worker_journal_write

The final qualification receipt determines whether a particular source
snapshot passes. This roster and a build-only result do not certify it.
Development failures and missed default-libc notification branches remain
failed or NOT_REACHED observations. Whole-Worker retirement, whole-journal
ownership, exact allocation/unwind equivalence and activation remain outside
this component's qualification.
