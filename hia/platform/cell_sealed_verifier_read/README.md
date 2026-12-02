# Physical exact read for the original post-seal verifier

This private archived test delegates only one original `read_exact_at`
inside the existing native-digest verifier sibling. The old independent
Rust verifier remains byte-for-byte unchanged and all frozen original
deadlines, real seals, full digest comparison and rollback remain in
place. No parser ABI, ownership, route or production fallback changes.

A fixed static child borrows a duplicate of the same immutable file on
fd 0 and a preclosed anonymous control pipe on fd 2. One 56-byte CSV1
record gives device, inode, exact 1–196,608 byte extent, current shared
cursor, aligned old verifier block offset and exactly its original
count (up to 65,536, capped at remaining extent). A readonly regular
anonymous file with all five required seals and original held flags is
checked before and after. It only uses positional pread64, retrying
Interrupted and processing positive partials until original exact count;
an early zero means UnexpectedEof. Actual kernel errors are preserved.
Only a fully collected block is emitted to fd 1, no extra file read,
offset change, path, fd selector or socket.

Both pinned HIA compilers emit the same 737-byte ELF reviewed against
independent assembly reconstruction. Original and native-digest lanes
verify the same actual larger held memfd with physical blocks
65,536/65,536/1, unchanged ownership/OS cursor, and actual original
cancellation after one block. Original complete, corruption refusal,
and cancel cleanup run in the same locked build, exercising the actual
old write-cursor extent and native read before each hash update.
