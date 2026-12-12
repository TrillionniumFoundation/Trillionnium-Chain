# Original tensor parser fed by native sealed bytes

The original frozen tensor verifier consumes the exact stdout bytes from
each pinned HIA-emitted Linux x86-64 image. The child receives the original
owner's actual sealed member as fd 0. It accepts no path, arbitrary offset
or descriptor selector. The child checks a regular 0400 file, all five
original immutable/EXEC seal bits, and a positive extent at most 64 KiB.
It reads in positional requests of at most 4 KiB and checks real kernel
EOF with one final byte request. No lseek, fallback, retry or mutation is
used. In the test harness successful process exit and exact retained
extent are required before any parser call. A failing pipe or late I/O
error can emit a prefix; that prefix is never consumed by the parser.

Both pinned native compilers emit the same fixed 416-byte static ELF.
Its only syscall sites (text offsets) are fstat (0x11), F_GET_SEALS on
fd 0 (0x5c), write to fd 1 (0xaa), pread64 from fd 0 (0xdb) and exit
(0xe8). The child never opens or owns an ambient original name or
socket. The original Rust observes unchanged kernel offset, extent,
mode, seals, device and inode on the actual held descriptor.

In the existing mandatory sealed-runtime fixture, the unchanged public
tensor parser verifies both original materialized files from bytes
returned by each native image, reads every byte and observes EOF.
The test compares the full approved readback to the unchanged original
borrowed reader, not just to a side-by-side byte sample. The same pinned
original parser and bytes also exercise the original tensor roster
metadata error under a valid but incompatible tensor contract. The
original borrowed reader and native-fed parser must return that exact
rejection before consuming the weights. Both phases and the previously
qualified copy/cursor/metadata/pread checks share one locked Rust build.

This is a disposable bounded acquisition-to-parser differential, not
live parser-driven syscall routing, a deployed tensor package or Rust
owner replacement.
