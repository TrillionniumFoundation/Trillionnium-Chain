# Linux AArch64 callable file owner

This platform module provides the seven callable file and lock lifetime operations used by the Worker TaskLock composition. The original owner layout, tagged status domain, raw Unix paths, statx availability cache, single-close policy, and bounded lock behavior are retained.

The reviewed AArch64 instructions are represented by `emitter.hepta`. Runtime construction executes that HIA program and checks its complete output against the separately authored image. The literal platform instructions are not counted as HIA business decisions. The target profile uses the pinned direct HIA backend and does not claim compiler self hosting.

The image has separate 8192-byte RX and 4096-byte RW regions and no standalone entry point. Keep a mapped image alive through every owner's lifetime, and follow the pointer and exclusive-access requirements in `worker_journal_file.h`. The retained ordinary stdin protocol is outside this callable module's scope.

`abi_check.c` binds the syscall and metadata layouts to actual native Linux AArch64 headers. Authoring uses those headers and the reviewed instruction listing; native execution and functional equivalence require separate qualification. This module alone does not qualify or retire the full Worker, Node, or chain.
