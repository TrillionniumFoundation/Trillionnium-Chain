# Callable File foundation on Linux AArch64

This publication contains the ten worker_journal_file_aarch64_v1 source files
and retains the actual native qualification of their callable File image.
The original parent is 57c29b66ab14d73fd86d348751b66be158fc6e8b.

The actual HIA constructor produced a 12,288-byte image with seven callable
entries. Seven constructor cases and the original C11 and C++17 callers passed.
The four original Rust File operation bodies remained unchanged. All 63
original/native scenarios passed in 126 observer processes, including eight
independent owners, kernel metadata and flock refusals, raw Unix paths,
open/error ordering, release behavior, delayed release, and the original
0.5-second deadline. The complete reports are in
[callable-qualification-original.json](callable-qualification-original.json),
[paired-file-semantics-original.json](paired-file-semantics-original.json), and
[original-rust-oracle-report.json](original-rust-oracle-report.json).

The callable qualification used 10,777 source files. The retained observer
projection then added two verification files and one exact contract constant;
the actual paired semantics used the frozen 10,779-file source set in
[qualified-source-map.json](qualified-source-map.json). Every original
HIA, Rust, C, C++, and assembly body from the callable run remained unchanged.
Nine measured File source files remain byte-identical in this publication.
The original commit whitespace gate rejected one trailing blank line in
verification.py. Publication removes exactly one final LF byte from that file.
Adding that byte recovers the complete original; the full Python AST, including
all source locations, is identical. The original qualification and all executed
HIA/native artifacts are retained unchanged. The 63 scenarios were not rerun
for this whitespace-only correction. The full original, corrected file, prior
failed publication, and exact inverse are retained in
[postqualification-whitespace-inverse.json](postqualification-whitespace-inverse.json).
The frozen qualification source root remains unchanged.

The original complete migration checker initially rejected the unregistered
new emitter. Publication adds one callable File ownership row through the
existing config/hia-migration-additions-v2.json contract. The entire old
metadata byte sequence is retained, and removing one exact inserted fragment
recovers it. [ownership-metadata-inverse.json](ownership-metadata-inverse.json)
and [publication-source-map.json](publication-source-map.json) bind this sole
postqualification metadata change. The original checker, frozen v1 inventory,
development plan, and all qualification assertions remain intact.

The original staged source gate then required the existing corpus binding for
that ownership file to match its new Git blob. Publication changes exactly this
one pinned_blobs value out of 3,819. The other 3,818 pins, all historical records,
and every other corpus byte remain unchanged. The complete byte inverse is in
[current-source-corpus-inverse.json](current-source-corpus-inverse.json).
The original staged gate passed after this source-identity registration.
The product delta consists of ten new File files, the ownership metadata, and
this one existing source-binding file; no research content or parameters changed.

[artifact-manifest.json](artifact-manifest.json) binds the complete original
files through deduplicated objects and contiguous chunks of at most eight MiB.
Each original was reconstructed and compared byte for byte. Actual ELF images,
native objects, Rust oracle binaries, dependency manifests, lockfiles and rlibs,
compiler inputs, original test bodies, controllers, commands, raw streams, and
failed attempts are retained. Build caches and external toolchain trees are
excluded; referenced binaries and exact original dependency inputs are retained
explicitly. Two historical intermediate Rust source views remain identified by
the original source-reader chain, whose complete readers, current input and
recovered original are retained; they are not mislabeled as current physical
files.

The manifest records the physical host mode of each retained file. Original
Linux modes, Docker ownership metadata, and the actual Mac library mode are
preserved separately in the original reports and
[artifact-references.json](artifact-references.json). These distinct views have
not been normalized into a false single filesystem observation.

Verify all complete original byte sequences from this directory:

    python3 -B reconstruct_originals.py

Restore regular originals below a new directory:

    python3 -B reconstruct_originals.py --output /absolute/new/originals

Use --select with an exact manifest label to verify or restore one original.
[reconstruction-verification.json](reconstruction-verification.json) records
the actual complete reconstruction check. Restoration does not rerun native
qualification.

This result covers a callable File foundation. It does not qualify ordinary
stdin transport, TaskLock composition, a complete Worker, Node or chain, a
self-hosted AArch64 compiler, activation, or retirement. Literal ISA bytes in
the platform constructor are not counted as rewritten business HIA. All nine
global gates remain open, 26 legacy packages remain accounted for, and zero
packages are retired. No hosted CI result is claimed.
