# Ordinary Worker borrowed pipe step

The new HIA program owns the per-stream eight-attempt loop, the shared output-budget decision, progress, EOF, EINTR/EAGAIN and errno classification, and F_GETFL/F_SETFL selection. Its native adapter contains two single syscalls and no retry or collection policy.

The pre-existing worker_pipe_drain image remains unchanged. Its mmap/adopt/release ownership is not used here: it reserves both 8 MiB buffers before collection and would change the original Vec allocation and Rust ChildStdout/ChildStderr drop semantics. Its emitter writes authored native instructions; that is not claimed as HIA drain business logic.

Input: exactly 64 bytes, little endian. Magic WPB1 at 0; u32 phase at 4; u64 remaining/attempt/progress/raw-return/reserved/present/reserved at 8/16/24/32/40/48/56. Phase 0 starts drain, 1 returns a read, 2 acknowledges completed Vec append, 3 starts nonblocking, 4 returns F_GETFL, 5 returns F_SETFL. The scratch span is unused.

Output: 48 bytes of u64 action/remaining/attempt/progress/detail/next-phase. Actions: done=0, one read=1, append=2, drop original owner=3, std::io errno=4, output limit=5, F_GETFL=6, F_SETFL=7, rustix errno=8. Invalid frames return u32::MAX and short output returns u32::MAX-1 without any output or scratch write. Reads accept 0..8192 or -4095..-1. Nonblocking errors remain rustix::io::Errno; reads remain std::io::Error.

Every successful read is accounted before the same Vec::extend_from_slice call. Only after that call returns does phase 2 permit another read; an allocation failure/panic therefore cannot consume the next chunk. A read exceeding the remaining budget has already consumed its bytes but makes no debit or append. EINTR consumes one of the original eight attempts; EAGAIN ends this invocation with prior progress. EOF requests the original Option owner to drop and returns true. No close, duplicate, seek, mmap, ownership transfer or eager reserve is added.

The safe drain bridge is sealed to ChildStdout and ChildStderr, avoiding arbitrary buffered Read wrappers whose bytes may differ from their underlying descriptor. The original generic Rust fallback remains available when the selected profile is off. The caller's stdout-before-stderr, timeout, process group, descendant cleanup and wait ordering are not part of this leaf and remain original source.

This source candidate has no actual published parent, no full Worker qualification, and no publication READY. New leaf checks do not relabel the existing standalone image's 26 cases as CLI integration.
