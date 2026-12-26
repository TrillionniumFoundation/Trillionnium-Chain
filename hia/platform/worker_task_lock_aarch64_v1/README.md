# AArch64 TaskExecutionLock foundation

This module composes the exact qualified AArch64 JournalLock/File image with the
existing genuine HIA `hia/src/worker_agent/task_lock_path.hepta` program. The qualified Linux target uses 4,096-byte kernel pages. The
three public interfaces keep the existing TaskExecutionLock ABI and raw Unix
path behavior.

## Ownership and direct code

`adapter_linux_aarch64.S` is the explicit Linux AAPCS64 ownership boundary.
The HIA constructor emits its reviewed relocatable object, copying the exact
JournalLock image supplied in its request into two immutable object sections.
These emitted ISA literals are platform code. The path and task-id decisions
are executed by the separate genuine HIA path object.

The final ordinary shared ELF exports only acquire, snapshot and release.
The direct backend's abort and memcpy calls resolve to private, source-owned
support functions. The complete path text, every CALL26, the complete platform
text, every inter-section branch and both embedded JournalLock sections are
checked against the actual linked owner. The owner has no dynamic runtime
imports, no writable executable LOAD, a non-executable stack and GNU RELRO.

Release performs one explicit flock(LOCK_UN), ignores that result as the
original Drop does, and then invokes the qualified File close/unmap path.
A duplicate descriptor can remain open while another owner reacquires the
lock. This behavior is part of the retained qualification corpus.

## Reproduction and qualification

The source reference uses the native AArch64 assembler with `-L`,
`lock_offsets.inc`, and the two exact JournalLock image slices. The fixed
reference object is 23,496 bytes. The generator accepts that complete object
and the 20,480-byte qualified JournalLock image, and checks both identities
before emitting HIA. It does not invoke a compiler or assembler at runtime.

Build the constructor and unchanged path through the pinned direct AArch64
backend. Execute the constructor on real Linux AArch64, rename only f0, abort
and memcpy in the path object as specified by `elf_binding.py`, and link the
two objects with the original `owned.map` and `owner_sections.ld`, using
`contract.LINK_FLAGS`. These flags select AArch64, a 4,096-byte maximum page
size and separate code; the unmodified generic linker layout can otherwise
produce a writable executable LOAD. Check the actual kernel page size before
execution and run `inspect_owner` before loading the resulting library.

Semantic qualification retains all original filesystem cases, the complete
original path-value corpus and the original C11/C++17 reusable consumers at
both optimization levels. The reference is compiled from the exact original
TaskExecutionLock, Drop, path and acquisition declarations plus the original
journal helpers; source recovery must preserve their historical identities.

This module is a callable native foundation. Full Worker/Node integration,
ordinary service protocol qualification, self-hosted AArch64 compilation,
allocator panic/unwind equivalence and production activation have separate
acceptance requirements.
