# Same-description original Node lock handoff

This Linux x86-64 HIA emitter produces one fixed machine adapter for an
already open `owner.lock` file description. It does not open any file.
It checks fd 0 is a single-linked regular file and its inode/device
equals the literal no-follow name in the generated working directory.
It acquires nonblocking exclusive flock on exactly fd 0 and emits
`OLF1` on success. Exit drops only the child duplicate: the original
parent's still-open file description retains the lock. A distinct
competing description receives status 73 with no receipt. Type,
identity and other failures receive 70. The adapter has no file-content
access, write, unlock, rename, arbitrary path, or database call.

A disposable exact original Rust Node test passes a safe clone of its
file descriptor after the original open but before its unchanged flock
call. It verifies the file was initially unlocked and is still locked
after the native child exits. A separate native/Rust-opened description
does not enter concurrently. Warm and cold Node openings preserve
identity and active state, and dropping the last original owner releases
the lock. Both pinned x86 HIA backends emit the same machine artifact,
independently reconstructed from the review listing and verified before
execution. No portable or production filesystem/ownership claim follows.

The missing and wrong receipt controls each wait for genuine successful
HIA flock and observe its physical lock on the live original description.
The disposable caller then refuses the receipt before executing the old
flock or opening SQLite. The original early return drops the only
remaining description. A separately opened descriptor reacquires the
lock, and the closed SQLite main file remains byte-identical. These
controls test the original ownership/lifetime effect, not a newly
deployed receipt protocol.

At the unchanged original SQLite initialization cuts, a distinct native
description refuses before and after the actual commit while the original
owner remains live. The fixture then returns an ordinary test error. A
fresh description reacquires the same lock inode after unwind. Read-only
SQLite observes the precommit rollback versus the committed genesis before
the original cold recovery clears the marker and reacquires the same lock.
These are disposable error cuts, not a power-loss or production claim.
