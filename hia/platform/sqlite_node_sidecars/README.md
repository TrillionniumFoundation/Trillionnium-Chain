# Fixed SQLite WAL/SHM optional metadata relay

This test-only Linux x86-64 profile observes both fixed optional names in the
generated original Node directory: `native.sqlite-wal` and
`native.sqlite-shm`. The executable accepts no request or path argument. It
opens only literal `.` as a read-only no-follow CLOEXEC directory and checks
that the held descriptor is a directory owned by the effective UID.

For each fixed name in order, `newfstatat(AT_SYMLINK_NOFOLLOW)` accepts
only ENOENT as absence. An existing name must be a regular file with one
link, matching the relevant original `plain` metadata rule. The relay
neither opens the optional leaves nor follows links, and does not read
contents, issue locks, or change the namespace. The relay does not claim a
simultaneous snapshot of the two names under concurrent change.

The fixed 64-byte stdout response is eight little-endian u64 words:
directory device/inode, then the triples for WAL and SHM. A triple is either
`(0,0,0)` for absence or `(1,device,inode)` for presence. It is published
only after the held directory closes successfully; managed refusal closes
any acquired descriptor and exits 70 with no accepted receipt. Both pinned
stock HIA emitters produce the same static ELF. Its pinned opcode data is
not a proof of HIA Core syscall semantics.

The original Node witness calls the actual no-follow `plain` check and
independent original metadata for both generated active sidecars, repeats
with both legitimately absent after normal last close, then reopens Node
and rechecks the new active sidecars. The relay leaves the original lock,
typed publication tables, active State, namespace and parent descriptor
count unchanged. Both single-present permutations are also checked on
ordinary created fixture files, with no imposed concurrent rename or
failure injection. This is neither production VFS dispatch nor a
filesystem availability guarantee.

```sh
python3 -B -m unittest -v hia.tests.test_sqlite_node_metadata
```
