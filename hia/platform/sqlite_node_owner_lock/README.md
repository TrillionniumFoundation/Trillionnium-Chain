# Fixed original Node owner.lock identity relay

This test-only Linux x86-64 HIA platform emitter is distinct from both the
`native.sqlite` metadata emitter and the smaller owned-file stat profile.
The executable accepts no request, descriptor, path argument or environment
selector. Only the generated original Node fixture determines the current
directory.

The fixed relay acquires metadata only: open literal `.` as a no-follow,
read-only CLOEXEC directory, then open literal `owner.lock` relative to that
descriptor with read-only, no-follow, nonblocking and CLOEXEC flags. Require
regular single-linked held and current name observations with the same
device/inode. Return four little-endian u64 words (directory device/inode and
leaf device/inode) after both successful closes. Refusals close acquired
descriptors and cannot publish accepted metadata. The relay has no flock
or any other lock call, file-content read, write permission or namespace
operation. Opcode data are pinned, not proved HIA Core syscall semantics.

The exact original Node warm and cold fixture compares this receipt with
the real `node.owner` descriptor and original `Node::namespace` path. It
does not open a second Rust owner descriptor or acquire a competing lock.
Linux fdinfo confirms that the original advisory exclusive flock record is
unchanged through both native observations; parent fd count, the namespace
snapshot, typed SQLite table images and active State also remain unchanged.
Both stock emitters emit the same pinned owner image. The test independently
checks that only the fixed literal storage differs from the pinned SQLite
metadata relay and that a directory with only `native.sqlite` cannot be
used by the owner profile.

This proves metadata observation on the generated, owned no-race fixture
only. No production lock, availability, sandbox, ownership decision, or
platform migration gate is claimed.

```sh
python3 -B -m unittest -v hia.tests.test_sqlite_node_metadata
```
