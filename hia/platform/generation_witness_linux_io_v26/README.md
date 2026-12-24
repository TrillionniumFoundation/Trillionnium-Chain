# V26 Linux Unix-stream physical I/O

This additive Linux x86-64 provider supplies the clock, entropy, stream exchange,
and ownership callbacks declared by V23. It can be passed to the typed owned
Witness adapter without changing signed request bytes or checkpoint schemas.

The runtime object is emitted by an actually executed HIA program. Its physical
I/O body is maintained as a readable x86-64 ISA reference in
[unix_linux_x64.S](unix_linux_x64.S). Authoring assembles that reference and
generates the HIA ELF emitter; a native gate executes the emitter, compares the
entire resulting object, and checks all linked machine text and relocations.
The linked provider has five exports, no external imports, no C carrier, and no
runtime library dependency. The assembly reference is never the linked object.
This is an ISA-level physical adapter within the HIA migration. Generating an
ELF through HIA does not prove that the ISA body follows the protocol, eliminate
the authoring assembler, or establish whole-chain HIA source completeness.

## Ownership and local capabilities

`new(fd)` duplicates an existing Unix stream descriptor with close-on-exec.
The caller retains its descriptor on success and failure. The new context owns
one distinct descriptor and an anonymous page. It validates stream type and Unix
domain. It leaves shared file status flags unchanged.

The local callback action 1 returns eight little-endian elapsed monotonic
nanoseconds from the immutable constructor epoch. Action 2 returns 32 bytes from
the Linux kernel random source. Entropy is staged privately, published only on
complete success, and its stack staging is erased on every exit. Unsupported
actions and short outputs return UINT64_MAX without changing the caller output.

The pointer contract requires live, exclusive borrows. It does not accept stale
or arbitrary pointers and does not claim concurrent access to one context.
Close consumes on status 0 or 118; status 107 retains a busy context. The
release callback requires a live idle context. A consumed pointer must not be
reused. Linux close is not retried after interruption.

## Actual physical exchange

Transport accepts exactly 3554 request bytes, a deadline in the context clock,
3481 reply bytes, and the six-word V23 result. It calls the kernel directly with
per-call nonblocking and no-signal send/receive flags, avoiding changes to flags
shared with the caller's descriptor.

The deadline is checked before each operation and after successful sends,
including the final send. Partial reads keep the original deadline. A complete
reply reaches the authentication boundary even if its final observation is
late. Physical completion alone never authenticates a reply.

The descriptor retains terminal errno, sent and received progress, phase, and
actual monotonic observation. Readiness polling only advises retry: send/receive
owns terminal I/O error classification. Waiting is bounded by the original
remaining interval. No timeout or deadline is restarted after partial progress.

## Qualification

Run the [CI entry](../../../scripts/ci/run_generation_witness_linux_io_v26.py)
with an absolute fresh external output directory and the repository-pinned
HIA_TOOLCHAIN_ROOT, HIA_NATIVE_COMPILER and HIA_NATIVE_COMPILER_SHA256.

The gate builds both selfhost and direct HIA emitters. Each resulting provider
is loaded from a sealed memfd in an isolated Python process that imports no HIA
or Hepta interpreter/compiler module. A separate ordinary Unix-socket peer
observes the request and sends independently constructed reply bytes. The six
scenarios per backend are bulk and fragmented exchanges on blocking and
nonblocking caller descriptors, a normal partial reply followed by EOF, and an
already expired request that sends no bytes. The gate also observes constructor
fd ownership, kernel clock and entropy, unchanged caller flags, buffer guards,
and actual peer EOF after native close.

Raw command and worker records are retained. The independent reader rebinds
their hashes, the exact source interval, every emitted and linked object byte,
the backend/scenario roster, and the physical result descriptors. A build-only
receipt remains marked as not executed.

The physical gate does not qualify ML-DSA authentication, the owned V25 call
chain, full generation mutation, a 250 ms end-to-end service budget, all
allocation/error domains, other operating systems, Node integration, or
production activation. The integration and retirement flags remain false.
