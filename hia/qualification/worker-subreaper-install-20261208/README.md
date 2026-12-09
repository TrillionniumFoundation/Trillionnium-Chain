# Worker subreaper installation: exact-source retained evidence

The qualified source is commit
`af2379f68f93e49c8c85f35133678b37391078bb`. This directory retains its
complete component qualification and the failed development observations
that led to the implementation. It is an evidence-only successor; it does
not certify whole-workspace CI for either commit.

## Actual qualification

The exact, clean source checkout passed the three installation tests and
the workflow evidence-retention guard. The qualification ran the actual
original installation body and the persistent native ELF: **44 histories,
232 matching installation records, and 15 protocol controls**. Before/after
source checks and migration registration passed. The qualified original
dependency objects, compiler identities, source inputs, native image,
original executable, raw streams, reports, and command logs are retained.

The normal native entry accepts only an installation request. It performs
its own subreaper calls, PID acquisition, proc identity read, task-directory
open/stat/close, pidfd acquisition, and nonreaping wait probe. Its private
mapping and cached first installation result persist across requests.
Qualification controls use a separately identified entry point; the normal
entry rejects those controls. Neither entry accepts a caller-supplied PID,
path, descriptor, identity, or claimed successful system call.

The qualification preserves three actual divergences found during
development: directory-close fatal behavior, the error returned after
failed directory acquisition and cleanup, and the original owned-descriptor
abort on `F_GETFD` returning `EBADF`. The corrected native code matches the
original outcomes, including fatal calls with no response bytes. It does
not reproduce the original Rust diagnostic wording on stderr. A denied
close remains an open descriptor until process exit and is not reported
as a successful close.

The embedded process reader has two explicitly bound instruction patches:
the publication continuation returns to the installation owner, and its
descriptor close uses the owner's original-compatible guard. The reader's
actual acquisition, read, parse, and close syscall remain native. The
earlier standalone reader artifact remains unchanged.

## Archive and verification

- [Complete evidence archive](worker-install-af2379f-evidence.tar.xz):
  4,386,028 bytes; SHA256
  `3f051a6079c6d142cf3d6331ddf10754686b02da5a6d38909aa9ec95272324e2`.
- [Member manifest](manifest.json): sizes and SHA256 values for all 1,202
  payload members, plus the exact qualification scope and source binding.
- [Archive receipt](archive-receipt.json): independent readback of all
  1,203 archive members, including the internal manifest, and successful
  binding of captured build sources to the qualified Git commit.

The archive contains 40,231,855 uncompressed payload bytes. External Rust
and Hepta installations are identified by the retained receipts; their
complete installations are not duplicated in this archive.

Child snapshots, descendant ownership, command deadlines, reaping,
persistent Node integration, package retirement, and whole-chain native
replacement remain separate work. No hosted CI success or production
activation is inferred from this component qualification.
