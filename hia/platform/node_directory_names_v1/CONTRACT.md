# Directory names HIA contract

HIA validates complete Unix paths, requests open/fstat/getdents/close, parses bounded directory records, skips only exact dot and dot-dot names, and advances the cursor. Assembly executes admitted actions. Rust owns buffers, OsString values and the iterator descriptor.

The 64-byte NDN1 header carries phase, fd, capacity, cursor, valid bytes, raw syscall result, saved cleanup errno and reserved zero. Capacity is 32768..1048576. Each record has at least 20 bytes, a bounded two-byte length at offset 16, and a name at offset 19 with a terminator inside its own record. Arbitrary non-UTF8 bytes remain unchanged; inode/type/alignment do not filter names.

Six output words (fd, capacity, cursor, valid, name offset, name length) are published only for open/name success. Errors, EOF and close leave them untouched. Status 0 is success, 1..4095 is errno, 0x100000001 is contract refusal, 0x100000002 is path NUL, and 0x100000003 is EOF. Zero or removed-directory ENOENT getdents results end iteration.

Only a descriptor opened in the current transport invocation is subject to refusal cleanup; caller descriptors remain owned by their iterator. Ownership is cleared before cleanup close. Rust closes an admitted fd once on Drop or post-open allocation failure. EOF/error fuse iteration. Close is never retried. The final directory symlink is followed.

Retained leaf evidence records 11 native Rust cases, 3 wrapper-double cases, 993 emitted-step cases and 7 transport cases. These are bounded leaf results, not Node/Worker or publication results. Earlier failed controllers remain failures.

See [inheritance](INHERITANCE.md) and [consumer scope](../node_initialization_current_v1/DIRECTORY_NAMES29.md).
