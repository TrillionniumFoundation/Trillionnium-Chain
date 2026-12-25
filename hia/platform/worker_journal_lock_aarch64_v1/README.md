# AArch64 callable Worker journal lock platform

This module exposes the original journal path lock and snapshot lock boundary
through AAPCS64 function pointers. Its 20480-byte ET_DYN image has a 16384-byte
RX region and a 4096-byte RW region. It is callable by an embedding process;
it has no ordinary stdin/stdout executable protocol.

The source-owned HIA constructor accepts exactly the eight bytes WJLARM01 and
constructs the complete reviewed image in caller-owned output storage. Invalid
requests or insufficient capacity return 4294967294 without changing caller
buffers. The constructor uses the separately locked AArch64 direct object
backend. Target execution and compiler self hosting are separate claims.

The platform operations are try_lock_path, lock_snapshot, snapshot, and release.
Directory creation preserves raw Unix paths, parent symlink following, actual
umask, and completed side effects on later errors. Snapshot acquisition uses the
original bounded lock deadline and persistent .<basename>.snapshot.lock inode.
The embedded callable File image is unchanged and shares one actual statx cache
byte with following-directory metadata.

The installed worker_journal_lock.h retains the original C/C++ ABI and ownership
contract. Snapshot reports descriptor metadata. Release closes the owned File;
the explicit TaskExecutionLock unlock belongs to its separate composition.

adapter_linux_aarch64.S contains platform ISA source. HIA emits its reviewed
literal instructions; these literal stores are not counted as HIA business
decisions. abi_check.c binds syscall numbers, kernel structure layout, and
directory type values to installed native Linux headers. The original kernel
stat tag is locally renamed only to let libc and kernel ABI declarations coexist.

observe.py preserves all 66 original journal lock scenarios. verification.py
preserves the original command, status, filesystem, ownership, and pair
comparison checks for those scenarios. Native execution evidence is required
before this source is treated as qualified. This module alone does not qualify
TaskLock, ordinary transport, the complete Worker, compiler self hosting, or
production activation. Native allocation, unwind and unmap-fault parity remain
outside the original callable contract.
