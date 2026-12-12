# Actual native Worker procfs acquisition

This qualification was executed in an independent clean checkout of
[`40935445906c4533d0a875ad9457668a2a7a9f68`](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/40935445906c4533d0a875ad9457668a2a7a9f68).
Every qualified source input was checked against the exact committed Git blob
again before archival. The [report](report.json) binds the source tree, all
input identities, actual original executable and both native image identities.

The [reader contract](../../platform/worker_proc_identity/README.md) describes
the PID-only ordinary entry, original 1 MiB limit, close semantics and separate
inherited-descriptor fixture. The actual HIA emitter produces a **24,942-byte**
static Linux x86-64 ELF. It opens and reads the procfs descriptor itself, closes
it once before publication, and invokes the exact compiled native parser.

The exact-commit parser and reader suite passed **3 tests in 2.460 seconds**.
A further retained reader qualification passed **36 observations and 28
independent original real-I/O comparisons**. The original compiled Rust driver
executes the unchanged retained reader, parser and identity function, using the
same actual files, owned child and explicitly isolated kernel fault conditions.

Observed coverage includes real invalid-UTF-8/live/zombie/absent child rows,
fragmented PID delivery, thirteen regular-file bounds/parser fixtures, one real
directory-read error, seven transport refusals and eight kernel-enforced error
cases. In the blocked-publication control the proc descriptor was already
absent from the native process's fd table while its output write remained
blocked. The separate inherited-fd image differs from the normal image only at
byte 24 of the ELF entry point; all bounded read, close and parser bytes agree.

The [evidence archive](worker-proc-reader-evidence.tar.xz) includes the native
images and construction receipts, independent original executable, original
and native raw streams, disassembly, all source copies, final committed-source
checks, the complete logs and the packaging script. Its member manifest was
checked by reading every compressed member back and recomputing its byte count
and SHA-256. The earlier denied ptrace probe is retained separately.

The result does not claim an observed syscall trace or a measured single-EINTR
retry followed by recovery. A deliberately denied close is reported as such;
that case relies on process exit for final teardown and does not count as a
successful pre-exit close. Ordinary production execution has no new embedded
deadline: the original synchronous helper has none. Qualification applies its
own finite external deadline and cleans up only its owned children.

PID-reuse ownership, subreaper installation, descendant adoption, signaling,
full command deadlines and Worker/Node integration remain separate work.
Whole-chain replacement, retirement, hosted CI qualification and production
activation remain false.
