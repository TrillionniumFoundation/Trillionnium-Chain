# Shared private submission owner linkage

These are hidden static-link symbols for a future automatic adapter in the
**same final owner image**. They do not expand the public dynamic ABI and do not
implement automatic submission. Link exactly one `adapter.o`; neither duplicate
its singleton context nor embed another file metadata cache.

| Symbol | Linux x86-64 contract |
| --- | --- |
| `trnm_worker_private_owner_context_v1` | Public getter. Returns the one opaque context in RAX; lifetime is the loaded image. |
| `wpm_context_acquire` | RDI is that exact context. Acquires its process-local mutex; returns zero. No file authority is conferred. |
| `wpm_context_release` | RDI is the held context. Releases once, after all retained file descriptors have been dropped. |
| `wpm_file_metadata` | RDI=dirfd, RSI=NUL-terminated raw Unix path, RDX=flags, RCX=144-byte writable normalized stat destination. Returns zero or negative errno. Use only the qualified flags: `0x1000` for an FD/empty path or `0x100` for named no-follow metadata. |
| `wpm_file_close` | RDI is an owned live File descriptor. Performs the exact retained debug close check and actual close; returns its actual close status. A failed close must not overwrite the operation's primary error or be falsely reported as a closed FD. |
| `wpm_create_dirs` | RDI is a live NUL-terminated raw path, RSI is its byte length. Complete retained `create_dir_all` behavior. Returns zero, `1<<32 | errno`, `3<<32 | 6` for a NUL path, or allocation category `5<<32 | errno`. |
| `wpm_path_parent` | Assembly-only result: RDI=path, RSI=length; RAX=parent prefix length and RCX=the independent Some flag. Preserve `Some("")`; never substitute `.`. |
| `wpm_statx_state` | The exact shared file image's cache byte. Adapters must use the qualified helper instead of writing this state. |

The context is 64 bytes, aligned to 64 bytes, and private to the owner. Callers
must not inspect or mutate it. Callee-saved registers follow SysV. The mutex uses
the ordinary Linux private-futex ownership states 0, 1 and 2. Allocator failure,
panic, poisoning and unwinding equivalence remain explicitly unqualified.

The automatic adapter must admit its arguments before creating parents, acquire
this same context, open and flock one retained inode, and replay the complete
held history before selecting an append or retained result. Pure replay output
does not authorize an inode or release any lock. A retained result still needs
its original named-inode check. Clock sampling, new-record serialization and
automatic errors remain that adapter's separate source-bound responsibility.

The manual adapter's `openat` flags are `0xa8442`: the source-requested flags plus
the `O_LARGEFILE` bit that the pinned rustix 1.1.6 `linux_raw::openat` always adds.
The fixed Cargo.lock crate checksum and original dependency build bind this
choice. Exact-flag fault comparisons retain the earlier omitted-bit failures.
