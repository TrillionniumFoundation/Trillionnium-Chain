# Test-only inherited original Node directory identity

This distinct Linux x86-64 metadata relay accepts one narrow inherited
descriptor role on standard input, not a request stream. It does not open
current directory, accept path arguments, or get the original SQLite or
owner-lock descriptor. Its fixed outputs are the same 12 little-endian
metadata words as the existing CWD namespace fixture, but the input ABIs
are separate and the existing CWD profile is unchanged.

The original Node stores its directory path and saved device/inode, not a
directory descriptor. The test first checks the actual `Node::namespace`,
then opens a new no-follow read-only directory descriptor and compares it
with the saved identity and current path. Ordinary safe Rust stdio remapping
moves only a duplicate of that descriptor to the child. The child's CWD is an
independent empty directory; it cannot supply the observed namespace. This is
test-side capability binding to the original saved identity, not transfer
of any existing original Node authority.

The relay uses non-mutating `fcntl(F_GETFL)` and `fstat` to reject missing,
non-directory, writable, or path-only descriptors. It resolves only the
four fixed Node leaves relative to the inherited descriptor. Mandatory
files are read-only held/current no-follow pairs; optional WAL/SHM are never
opened. It closes each acquired leaf and its inherited descriptor before
emitting a 96-byte receipt, and cannot return success after a managed
refusal. No lock call, content read, or namespace mutation is performed.
The observations are not atomic and do not verify production error ordering.

Both pinned stock HIA emitters yield the same native ELF. The fixture
validates warm and cold original Node against independent Rust and the
retained CWD profiles. It also verifies the test's original descriptor
and fdinfo remain unchanged, unchanged original flock, typed SQL tables
and active State, and no effect on the unrelated CWD. A working fixture CWD
with a pipe or ordinary file on stdin is rejected. Pinned opcode data is
not HIA Core syscall semantics or a production integration decision.

```sh
python3 -B -m unittest -v hia.tests.test_sqlite_node_metadata
```
