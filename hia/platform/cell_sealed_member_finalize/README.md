# Same held original copy: readonly mode and seals

This disposable private regression substitutes only the original
`fchmod(0400)`, followed by `F_ADD_SEALS`, after the unchanged original
pre-seal checkpoint. That exact original anonymous NOEXEC file is still
held by the Rust owner. The fixed child receives its duplicate on fd 1
and one 32-byte input on fd 0: `CSF1` plus four zero bytes and the
little-endian device, inode and 1–1,048,576-byte extent. There is no mode,
flags, pathname or descriptor selector in the input.

The child requires true EOF, the same device/inode, exact extent and
shared cursor, regular anonymous 0666 file state, O_RDWR non-append
description and initial EXEC-only seal. It applies 0400 then exactly the
original five seals, checking the same held state before, between and
after. No payload, writing, seeking to a new offset, new file or authority
exists in the child. Guard errors fail closed; errno from the two actual
operations is reported separately and restored to a Rust I/O error.
When active, nothing falls back to the original operations.

Both pinned HIA compilers emit the same fixed 636-byte native ELF, checked
against independent reconstruction of the reviewed assembly. Each runs
alone and with its stock-matched preceding native writer inside the
actual old complete, deliberate corruption and cancellation fixtures.
Those original tests remain unchanged and keep their independent old
runs. Original Rust retains policy, checkpoints, digest, rewind, rollback,
and publication. A real EBUSY variant verifies mode-before-seal ordering
and preserved partial metadata; malformed, wrong or already finalized
descriptors receive no mutation. No production route is enabled.
