# Fixed physical pread on an original sealed member

Both pinned HIA backends emit the exact same 448-byte Linux x86-64 static
ELF. This is a private test of real positional reads, not the original
logical cursor policy model, original metadata-only adapter, or the
synthetic cache-frame adapter. The original frozen test's live sealed model
file is duplicated to fd 0 in each process. No user path or fd selector is
accepted by the child. The probe has no socket, file mutation, fallback,
payload release, or production ownership transfer.

The fixed ELF checks a regular fd 0 and extent 16,397–65,536 using fstat.
Three calls to one pread64 site request exactly 16 bytes each: offset
16,381, crossing the genuine 16 KiB source chunk boundary, file extent
minus 3, and file extent. Every result is bounded by 16; no retries or
further reads occur. A failure exits 74 before writing the record. Success
writes 72 bytes: each little-endian u64 actual count followed by the full
16-byte original private read buffer, initialized to 0xa5. The only
syscall sites are fstat (text offset 0x11), write to fd 1 (0xd6), pread64
from fd 0 (0xf2), and exit (0x108). The duplicate is supplied by Rust
under the original owner’s lifetime, not obtained by the child.

The adapted existing fixture invokes the unchanged original borrowed Rust
Seek and Read on that file, and compares all three native counts (16, 3,
0) and output buffers byte-for-byte. The old Rust third read short-circuits
at EOF while native exercises actual kernel EOF. The 0xa5 suffix shows
both short-read and EOF output behavior, and the original kernel offset,
mode, length, seals, device and inode are unchanged. The logical cursor
reference and the physical shared file offset are separate. Both backends,
the wrong-fd refusal, earlier copy/cursor/metadata assertions, and the
real original fixture use the same existing mandatory module and locked
Rust build: `python3 -B -m unittest -v hia.tests.test_da_cell_sealed_member_copy`.
