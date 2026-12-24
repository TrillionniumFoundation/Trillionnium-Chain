# One-held-directory fixed original Node namespace observation

This Linux x86-64 test-only HIA platform image consolidates the three
retained metadata profiles into one process and one held acquisition of
the generated Node directory. No runtime input, supplied fd, path selector
or environment selector is accepted. The three narrower ABIs are unchanged.

The relay opens literal `.` once, read-only, no-follow and CLOEXEC, then
verifies that the held descriptor is a directory owned by the effective UID.
It opens the mandatory `native.sqlite` and `owner.lock` one at a time,
read-only, no-follow, nonblocking and CLOEXEC. Each held regular single-link
file is matched by device and inode to the current fixed no-follow name,
then closed. The optional `native.sqlite-wal` and `native.sqlite-shm` are
checked by name, not opened; only ENOENT becomes absence. All four names
are resolved relative to the same held directory descriptor. No file
content, write access, lock syscall or namespace mutation is involved.

After all acquired descriptors close successfully, the relay emits 96
bytes: twelve little-endian u64 values in order: directory dev/ino,
database dev/ino, owner dev/ino, then triples for WAL and SHM. Each optional
triple is either zeroes (absent) or `(1,dev,ino)`. Managed failure closes
acquired descriptors, exits 70 and does not yield an accepted receipt. This
is a sequence of OS observations, **not an atomic namespace snapshot**.
The pinned opcode data is not a proof of HIA Core syscall semantics.

Both stock emitters produce the same static ELF. The same real original
Node `namespace`/warm/cold harness compares it with independently observed
and retained narrower-relay evidence, showing unchanged current Node held
lock, active state, typed tables, namespace and parent descriptor count.
Real optional absence is checked after normal last close. Ordinary static
fixtures also check each optional presence combination and refusal of each
missing mandatory leaf. No production dispatch, availability guarantee,
original error precedence, configuration/migration checks or lock authority
is claimed.

```sh
python3 -B -m unittest -v hia.tests.test_sqlite_node_metadata
```
