# Fixed observation of the original sealed-member descriptor

The existing CSC1 fixture compiles its locked original Rust owner once. It
then gives each short-lived native child the same original live member (an
inherited fd 0 duplicate) before seal installation and after the original
metadata, seals and payload checking returns. The child opens no path or
socket and reads no payload. On Linux x86-64 both pinned HIA backends emit
the same fixed 328-byte static ELF. It uses one RX load segment and an NX
stack.

| Text offset | Linux operation |
|---|---|
| 0x11 | fstat(0, stat) |
| 0x26 | fcntl(0, F_GET_SEALS, 0) |
| 0x7c | write(1, record, 32) |
| 0x92 | exit(status) |

The record is little-endian device, inode, size (u64 each), mode and seal
flags (u32 each). The stat buffer is 144 bytes and the adjacent record is
32 bytes. A metadata failure exits 74 before emitting data, demonstrated
with an absent fd and with /dev/null (not a seal-capable input). A write
failure also exits 74 and is not a general pipe-delivery guarantee.

The exact frozen original compares its real kernel snapshot to every child
record and verifies size, mode, seals and shared kernel file offset remain
unchanged by observation. Every fixture member's pre/post pair retains
identity and extent, and the post state has file mode 0400 and all five
required seal bits, including EXEC. The image neither applies seals nor
decides whether to accept a member. Rust still owns lifetime, payload
checking, cancellation, selection and all production I/O. Previous
cache-only sealed adapters take synthetic framed input and do not observe
the actual original member or its pre/post seal state.

Run the existing mandatory `hia.tests.test_da_cell_sealed_member_copy`
module to qualify both images and the unchanged copy/cursor comparisons.
