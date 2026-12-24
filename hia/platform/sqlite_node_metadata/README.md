# Fixed original Node SQLite metadata relay

This is a Linux x86-64 platform fixture, separate from the retained
8,193-byte owned-file stat profile. It is not a VFS, filesystem service,
sandbox, or production Store path. The HIA emitter writes one pinned static
ELF image by either stock build path. Its syscall instructions are reviewed
x86-64 opcode data in the HIA source, not verified HIA Core syscall semantics.

The relay receives no request, file descriptor, argv path, or environment
selector. The original test chooses the cwd of a fresh, private real Node
directory. The relay opens only literal `.` as a read-only no-follow
CLOEXEC directory, checks its type and effective UID, then opens only literal
`native.sqlite` relative to that held descriptor (read-only, nonblocking,
no-follow, CLOEXEC). It requires the held fstat and same-dirfd no-follow
current-name observation to agree on device and inode, be regular files and
have one link. It does not sample content, size, or allocated blocks. It
does not open SQLite, its companions, or the owner lock.

Success writes four fixed little-endian u64 values (directory device/inode
and file device/inode) to stdout only after successfully closing both
descriptors. Refusal closes any acquired descriptors, writes no accepted
receipt, and exits 70. A short stdout write is not a successful receipt.
The relay syscall surface is geteuid, openat, fstat, newfstatat, close,
stdout write and exit; it never reads file contents or modifies the
filesystem namespace.

The exact original Rust Node witness calls `Node::open`, `read_active`,
and the original namespace check; it compares the held/named file and
directory against Store's retained identities, with its independent Rust
descriptors held while the relay runs. A test-setup checkpoint of the real
SQLite schema ensures the observed main file exceeds the old fixture cap.
Checks repeat after closing and reopening Node. Before/after owned names,
typed publication tables, active State and parent descriptor count must
remain unchanged by the probe. Unchanged original Rust remains the writer
and authority, including configuration, companion and owner-lock checks.
This is evidence for the generated no-race fixture only.

```sh
python3 -B -m unittest -v hia.tests.test_sqlite_node_metadata
```
