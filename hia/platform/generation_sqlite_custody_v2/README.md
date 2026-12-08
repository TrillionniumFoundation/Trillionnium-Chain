# M12 held SQLite main-file identity qualification

For an existing, regular disposable journal, the observer retains one Linux
`O_PATH | O_NOFOLLOW | O_CLOEXEC` anchor across a real SQLite close/reopen.
It observes three distinct kernel identities at a sampling boundary:

1. `fstat` on the retained independent anchor, opened before SQLite.
2. `fstat` on the actual main database descriptor of the real SQLite handle.
3. `fstat` on a fresh no-follow `O_PATH` open of the current named entry.

The second observation is **not** a pathname `stat`. The observer accesses the
exact lock-pinned amalgamation's actual `unixFile.h` from the same translation
unit as SQLite. It first calls the public `SQLITE_FCNTL_FILE_POINTER` on
`main`, then requires that its methods are exactly the compiled-in
`posixIoMethods` and its VFS is the qualified `unix` object. It declines any
unexpected implementation, missing handle, failed system call, symbolic link
or non-regular file. The amalgamation, public header, upstream build and
dependency manifest are hash-checked; the compiled artifact's source ID and
exact bundled compile options are independently checked by the test.

The observer emits only the six raw device/inode values on a successful
sample. An independent HIA leaf compares all three pairs, requires a nonzero
inode, and otherwise returns 100 without publication. Its three-buffer
`f0` input is 48 little-endian bytes in held/actual/current order; output
and scratch stay unchanged. The qualification harness passes only actual
successful observations to the leaf. A caller-supplied matching frame is not
evidence of custody; there is no deployable receipt or data authority.

In contrast, the pinned Unix implementation of `SQLITE_FCNTL_HAS_MOVED`
compares a pathname stat inode with a cached inode (when its inode record
exists) and does not supply the actual descriptor's kernel device/inode
pair. It is not used here as an identity receipt. B45's regular file/size
observation and in-journal identity are independent from this check.

Both Direct and Selfhost run the gate against exact observations from two
unchanged Rust journal histories. Tests swap byte-identical, different-inode
copies before SQLite OPEN, after OPEN, and across actual SQLite CLOSE/OPEN
while keeping the independent anchor. They also check final-component symlink
and missing-entry refusal, same-inode restore, and untouched cold Rust logical
results. Matching original Rust recovery bytes on both copies are deliberately
insufficient: the retained physical custody distinguishes them.

This is observational coverage of an existing main file while the original
anchor remains live. The samples are not an atomic pathname lock; pre-sample
ABA or after-sample replacement is not excluded. It does not bind sidecars,
ancestors, foreign VFS, mount changes, process restart, system power loss,
durable journal epochs or later writes. It neither replaces the existing
provider ABI nor authorizes recovery/retry or production activation.
