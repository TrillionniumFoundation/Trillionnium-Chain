# Native Worker journal file and lock owner

This increment implements the complete retained `open_regular`, `try_lock`,
`lock_for_io` and `check_named_file` helpers in callable HIA-emitted native
code. The original Rust declarations are extracted unchanged and compiled as
independent comparison oracles. Real descriptors, copied raw paths, device and
inode identities, ownership/link checks, flock contention and the original
500 ms monotonic lock deadline are exercised.

## Actual qualification

The complete four-method suite passes in 52.169 seconds (outer producer
52.428151 seconds). It executes 63 original/native callable scenarios, 35
ordinary process protocol controls, strict C11 and C++17 consumers, eight
native emitter controls and 23 retained-evidence mutation refusals. All 69
original/native source inputs are captured before and after execution.
[The complete summary](summary.json) records source digests and raw declaration
identities; [the current-source readback](current-source-readback.json) verifies
that these actual qualified bytes are present in this candidate.

The ordinary ELF is 12,288 bytes, with 8,192 RX bytes and 4,096 RW bytes,
no dynamic loader and no executable writable segment. Its SHA-256 is
`505a9683d21385e8f5a58e051e6c4c7fb91dee8bc0a2c0e365533116c3d93df6`.
The real pinned HIA compiler emits the actual runtime image; the assembly
reference is a refusal check and cannot replace a failed HIA compilation.

The callable ABI preserves the hosting process's signal policy. The ordinary
entry explicitly matches Rust standard-descriptor sanitization, SIGPIPE
handling, 8,192-byte stdin buffering, first-read and later EINTR behavior,
EBADF handling, capacity-error priority and stdout LineWriter splitting.
One regression closes stdout before a writable journal is opened: sanitizing
the standard descriptor prevents the protocol response from overwriting the
journal. Error injection uses actual kernel notifications; fabricated successful
notification responses are rejected.

## Complete retained bytes

[raw.tar.gz](raw.tar.gz) is the one final full evidence archive, 42,740,909 bytes,
SHA-256 `a9da5cd25f814692edd61391332cb785f11452b8e312a562a6404a4f046e3986`.
It includes compiler inputs and streams, emitted and linked objects, original
Cargo dependencies and artifacts, ordinary raw inputs/outputs, actual kernel
controls, both C consumers, all evidence mutation trees and earlier failure
observations. The two superseded full archives are not duplicated.

The [compressed manifest](manifest.json.xz), [archive receipt](archive-receipt.json)
and [independent archive readback](archive-readback.json) account for all 32,559
members: 1,548 regular files and 31,011 internal hard links. Every regular member
and internal target was independently hashed after archive creation. Unique
payload is 136,055,929 bytes; logical repeated payload is 2,721,584,386 bytes.
The uncompressed manifest SHA-256 is
`eeaf72fc89b3e76fe1e2133ac7a8f34eccff2f4649e74c46eb322fd7f6903c17`.

Retained failures include invalid boolean acceptance, readerless stdout SIGPIPE,
directory stdin and oversized capacity priority, closed-stdout journal
corruption, first-read EINTR/EBADF, stdout EBADF prefix/suffix handling and a
stale Python cache refusal. The stale-cache record retains its report, four
actual pyc files and preflight streams; the original guard traceback was not
separately retained. Final gates use a unique initially absent cache prefix
and disable new bytecode writes.

## Integration and limits

The final normalized-source candidate passes all 93 partition/bootstrap methods
in 78.699430 seconds, with 4,455 global qualification inputs unchanged.
All 69 runtime-qualified inputs match, and 28 project boundary controls pass.
[The integration receipt](integration-receipt.json) and [raw observations](integration-observations.tar.xz)
retain the final results and earlier sparse-checkout and staged EOF-format
failures. Five extra final blank lines were removed, the exact assembly source
digest rebound, and the complete four-method runtime gate rebuilt and rerun.
Its actual native image is byte-identical. No gate was weakened.

The existing general-worker group runs all four methods and retains complete
evidence through its existing always-uploaded observation tree. The global
qualification source map explicitly includes the public C header; partition
controls require this assignment and reject omitted owner inputs. The existing
20-minute job deadline and workflow source-size limit are unchanged.

The inventory becomes 537 kernels, 170 native foundations and 946 HIA files.
This result covers the four named helpers. Full journal read/append/atomic
replacement, durability, complete Worker and Node integration, allocation and
unwind equivalence, cross-target execution, hosted acceptance, activation and
retirement remain separate requirements. All nine whole-project gates remain
open; all 26 original packages remain retained and zero are retired.
