# Callable Ingress static qualification on Linux AArch64

This batch adds a static archive and strict ELF binding for the twelve already published callable Ingress Snapshot entries. It contains four new source files. The original source tree has 10,870 files; publication changes only the ownership, development plan and current corpus identity metadata after qualification. Their complete before and after bytes are recorded in [postqualification-metadata-inverse.json](postqualification-metadata-inverse.json).

## Actual qualification

The fresh build contains six objects with seventeen public globals. All five ordinary ELF consumers bind the full code, relocations, Reader payload and actual file-backed executable mappings. The original seven Rust methods, 3,133 serde comparisons, 816 UTF-8 comparisons, sixteen ownership refusals and four C11/C++17 consumers passed with the original 60-second budgets, strict Clippy and formatting checks. The 318 original success cases and 64 parallel reads are retained.

Fifty actual malformed ELF images were checked: forty-two LOAD mapping mutations, six instruction changes and two Reader payload changes. The exact old pure helpers accepted the forty-two mapping mutations, while the current helpers and public inspector rejected them. This comparison does not claim that the complete old inspector accepted all mutations.

The ten original real HIA constructor calls remain bound through the published native parent. This static batch did not rerun those constructors. It freshly rebuilt and checked the native objects and archive, and ran the original static consumers.

## Complete original records

[report.json](report.json) records scope and actual results. [artifact-manifest.json](artifact-manifest.json) binds every retained original. Original source, tools, objects, ELF images, archives, Rust dependencies, controls, streams and failed attempts are preserved. The inventory admitted 62,101 file records and 42,188 distinct objects, including the complete native parent evidence. The final manifest also includes the inventory, assembler and runtime records.

Every original is encoded losslessly and split into bounded chunks; no new Git file exceeds 16 MiB. The unchanged [reconstruct_originals.py](reconstruct_originals.py) independently verifies or restores exact bytes and original modes. Run it without arguments to verify everything. With a new output directory, use `--output DIRECTORY`; `--select LABEL` selects an exact logical file label.

[artifact-reference-resolution.json](artifact-reference-resolution.json) and [original-execution-mode-views.json](original-execution-mode-views.json) index ordered JSON shards. Each index declares whole-array identity, order, count and every shard identity. Native and host permission views are recorded separately. Original inode recreation is not claimed.

## Scope

This is the callable static foundation. Cargo integration, ordinary Worker transport and whole Worker/Node/chain qualification remain open. The actual 64 MiB raw UTF-8 history is covered; the full 64 MiB JSON corpus is not claimed. Nine global gates remain open, twenty-six legacy packages remain and zero are retired.
