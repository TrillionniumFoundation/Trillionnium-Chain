# Fixed original Node advisory lock qualification

This test-only Linux x86-64 HIA emitter produces a bounded raw machine
adapter for a generated original Node namespace. It receives no name
parameters. It opens only literal `.` and the relative existing
`owner.lock` read-only, without following links. It requires a single
linked regular held descriptor and an equal current no-follow inode/dev
observation, attempts nonblocking exclusive flock, and publishes
`OLK1` only while the actual lock is held. Stdin carries exactly one
release control byte `R`; one kernel poll limits the hold wait to 3
seconds. Following a successful close, stdout publishes `REL1`.
Competing flock exits 73 without a receipt. Wrong control/EOF/timeouts
exit 74 with no released receipt. Other refusals exit 70. The executable
does not create, write, read contents of, truncate, remove or rename any
owner file or access the database.

The staged image has no loader or runtime wrapper and is identical
from both pinned HIA emitters. A reviewed assembly listing is present
only so tests can assemble and independently compare the fixed opcodes;
its reconstruction is never the executed test binary. The new bounded
adapter does not give the HIA language generic syscall semantics.

The test opens a real original Node, checks Node-held → native refusal,
then native-held → original Node `WRITER_BUSY` and independent native
refusal. After release the original Node can open cold and sees the
same active State and lock inode. The original Rust process, file
locking call, database and production authority are unchanged.
