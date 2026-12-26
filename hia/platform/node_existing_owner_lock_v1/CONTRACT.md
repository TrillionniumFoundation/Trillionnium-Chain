# Existing owner lock: Linux x86-64 HIA boundary

This leaf implements the existing-only branch of Node initialization owner-lock acquisition. The original production contract is `OpenOptions::new().create(false).truncate(false).read(true).write(true).mode(0o600).custom_flags(O_NOFOLLOW | O_CLOEXEC).open(path)`, followed by the single nonblocking exclusive `flock` used by fs2 0.4.3. A missing file or parent remains missing.

## Native behavior

The independent NEL1 request tag is `0x314c454e` (827082062). Its 24-byte header carries the phase, raw syscall result, and descriptor ownership. The first phase carries the complete pathname and terminal NUL. HIA checks the entire request before writing its 64-byte action. Output-capacity failure and malformed requests leave output and scratch unchanged.

HIA requests `openat(AT_FDCWD, pathname, O_RDWR | O_NOFOLLOW | O_CLOEXEC, 0600)`. The flags are 655362 and exclude O_CREAT; the mode argument has no effect without creation. Open EINTR alone requests another open. A successful open requests exactly one `flock(fd, LOCK_EX | LOCK_NB)`; every flock error, including EINTR, maps to WRITER_BUSY. The transport owns the descriptor until successful completion. On failure it closes only the descriptor it actually opened, once, and ignores close errors. A successful result transfers one owned File to the Rust boundary.

Existing contents and permissions are unchanged by acquisition. Symlinks are refused with O_NOFOLLOW. Open error categories, errno and NUL diagnostics match the original call. O_CLOEXEC is verified by a separate executable child checking device and inode, allowing numeric descriptor reuse.

The public symbol is `trnm_node_existing_owner_lock_hia_v1`; its private decision symbol is `trnm_node_existing_owner_lock_step_hia_v1`. The creating owner-lock ABI remains separate. No Rust open or flock fallback is in the new boundary.

## Implementation and verification scope

The HIA source is compiled by the repository's fixed native self-hosted compiler. The assembly file carries raw Linux syscalls and descriptor ownership; it delegates decisions to the HIA object. Tool identities, source bytes, emitted objects, syscall action fields, ELF relocation target and test subprocess stdout/stderr are retained by the isolated leaf validation.

Tests cover all 4095 open and flock errno values, descriptor and phase boundaries, guard preservation, the wrong creating-ABI tag, real missing paths, existing mode/content preservation, lock contention and cloned handles, non-UTF-8 and stack/heap path boundaries, descriptor ownership on malformed transport responses, and actual exec inheritance.

These sources are an isolated candidate until source inventory, Cargo archive selection, production caller routing and the complete Node/Worker gates bind them to the actual published parent. The test fixture's empty component manifest applies only to this self-contained leaf; it is not a replacement for the production manifest.
