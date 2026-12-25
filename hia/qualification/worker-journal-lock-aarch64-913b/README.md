# Callable JournalLock foundation on Linux AArch64

This publication contains the callable JournalLock foundation and its original qualification records. It extends the verified File publication at commit `21995f4b9dcc7da5b337e28fc4dfec5b392515e1`. The complete 59,717-entry parent tree is preserved, including the File evidence and its recorded publication projections.

## Actual qualification

The native Linux AArch64 execution used the original C11 and C++17 callers and all 66 original Rust/native JournalLock scenarios. All 132 observer processes completed successfully. The scenarios include raw Unix paths, nested and repeated separators, parent and leaf error ordering, existing directories, symlink and hardlink refusals, NUL paths, directory modes and umask, snapshot sidecars, contention and two independent-owner cases. The original lock deadline remains 0.5 seconds.

Nine real calls exercised the HIA constructor: exact output, extra capacity, empty, short, long and incorrect requests, empty and short output buffers, and invalid input before capacity handling. Input, scratch space, redzones and exact output/refusal behavior were checked. The complete 129,020-byte constructor text, all 690 CALL26 bindings and the actual C/C++ executable policies were retained.

The constructor emitted the actual 20,480-byte callable image with four public entries. The embedded 12,288-byte File image remained unchanged. The native report binds the image, full constructor object, linked executable, original caller source and both actual caller binaries.

The original Rust comparison retains all seven operation bodies: `check_named_file`, `lock_for_io`, `lock_snapshot`, `open_regular`, `parent`, `try_lock` and `try_lock_path`. The exact manifest, lockfile and five compiled dependency libraries are retained. Five original standard-library source files were supplied through a read-only mount; the standard library was not recompiled.

The eight original runtime groups include their real requests, launches, natural terminal results and complete original streams. The original Rust oracle's build-only record retains its original status. The later semantics report records its actual execution in the 66 paired scenarios.

## Source identities and publication projections

The measured JournalLock tree contains 10,789 source files. Its qualification parent is `57c29b66ab14d73fd86d348751b66be158fc6e8b`, plus the ten qualified File sources and ten qualified JournalLock sources. The qualification source root stays frozen.

The publication starts from the actual later File commit. Before this publication's new evidence, it contains 12,980 physical files: the 10,789 current core files and 2,191 inherited File evidence files. Complete qualified, published core and full publication maps are supplied.

The product delta from the actual File parent is exactly twelve paths: ten new JournalLock files, one new row in the existing v2 ownership inventory, and the corresponding already-existing source pin in the corpus. The original inventory checker, v1 metadata, development plan, unrelated ownership rows and every other corpus field remain unchanged.

Nine JournalLock product files are byte-identical to the frozen qualification. `verification.py` loses exactly one final LF byte. Its complete original and published bytes, the inverse operation and a Python AST including every source location are retained. There is no logic change and the native qualification was not rerun for this whitespace projection.

The inherited File verifier has its separately recorded one-LF projection. The existing corrected File ownership row remains unchanged. The source mapping explicitly records the original qualification metadata, actual File parent metadata and the newly appended JournalLock row; it does not rewrite the earlier qualification history.

## Records

- [Qualification report](report.json)
- [Actual native constructor and original C/C++ callers](callable-qualification-original.json)
- [All 66 original/native scenario pairs](paired-journal-semantics-original.json)
- [Original Rust oracle build report](original-rust-oracle-report.json)
- [Frozen qualification source map](qualified-source-map.json)
- [Published core source map](publication-core-source-map.json)
- [Full publication source map before new Journal evidence](publication-source-map.json)
- [Qualified Git source identities](qualified-source-git-identities.json)
- [Published Git source identities](publication-source-git-identities.json)
- [Exact new ownership row](added-foundation.json)
- [Complete ownership insertion inverse](ownership-metadata-inverse.json)
- [Exact Journal verifier EOF projection](postqualification-whitespace-inverse.json)
- [Existing corpus source-pin inverse](current-source-corpus-inverse.json)
- [Inherited File source projections](inherited-file-source-projection.json)
- [Actual artifacts, original execution views and raw-stream verification](artifact-references.json)
- [Complete original-artifact manifest](artifact-manifest.json)
- [Independent reconstruction result](reconstruction-verification.json)
- [Source documentation](../../platform/worker_journal_lock_aarch64_v1/README.md)
- [Preceding File publication records](../worker-file-aarch64-913b/README.md)

## Original-artifact reconstruction

The manifest binds complete original files to deduplicated objects. Each object is stored as identity bytes or lossless gzip, split into contiguous chunks of at most 8 MiB. Every new Git file is at most 16 MiB. All originals, including duplicated payloads, are compared byte for byte during assembly and independently reconstructed before publication.

Retained materials include the failed native authoring and Rust oracle attempts, original controllers and inputs, exact test bodies, actual ELF and Rust library bytes, compiler and observer streams, source inverses, five standard-library inputs and the original dependency graph. Build caches are listed as excluded; the actual referenced executable and library artifacts are explicitly retained.

Run the verifier from any working directory:

```sh
python3 hia/qualification/worker-journal-lock-aarch64-913b/reconstruct_originals.py
```

An optional `--output` argument requires a new destination directory and reconstructs the regular originals. Malformed test topology, where present, stays inside its separate archive. Native Docker permission records and the physical Mac retention view remain distinct. The actual two-name Cargo hardlink is recorded with both views.

## Scope

This is a callable JournalLock foundation qualification. It does not qualify the ordinary stdin protocol, TaskExecutionLock composition, the complete Worker, Node or chain, a self-hosted ARM compiler, production activation or retirement. Literal platform ISA bytes are not counted as rewritten business HIA. Nine global migration gates remain open, 26 legacy packages remain accounted for and zero packages are retired. GitHub-hosted CI success is not claimed.

Publication uses the original source, staged-boundary, Git hook, complete-tree and exact-commit link gates, followed by an ordinary non-forced push and actual Git/GitHub readback.
