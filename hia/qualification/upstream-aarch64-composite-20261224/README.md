# Upstream HIA finite cross-target observation (2026-12-24)

Hepta commit f33d8da316de8fdf27b504371f1a5310997ff548 (tree 378bc0dc613befc7006f1514bd2229357ae0d07c) matches the Chain lock at context commit 4e6de45cde63be5df266388683c2470d046eb5bd. Tracked upstream source was unchanged before and after the run.

The existing upstream qualifier tools/qualify_hia_composite_bulk.py passed using Clang 20.1.2, LLD 18, and the exact reviewed QEMU 8.2.2 executable (SHA-256 e4f8d99e9ff69c3cefffab71cee358ce2af1ecba1282d04c3eeb44ef76f5a71e). A first attempt legitimately rejected Clang 18; verified Ubuntu packages were extracted into an isolated directory without host installation. The second attempt passed the unchanged qualifier and its source/artifact/observer replay.

Four actual positive ELF executions (x86-64 and AArch64-under-QEMU, composite and normalized) executed 72 scalar ABI calls, 18 per executable. Each had 31 allocations and releases, two refusals, zero live after each call, and peak two. Two wrong-result controls exited 41, two removed-free controls exited 91 with two outstanding allocations, and six bounds controls trapped (three x86-64 returns -6, three QEMU exits 134).

[observation.json](observation.json) preserves all 188 source hashes, tool and package hashes, original success/failure full-report and internal-record hashes, fixed expected cases, actual execution stdout/stderr and per-binary identity. Raw private filesystem paths, command metadata, and tracebacks are deliberately not published. The exact original raw reports remain separately retained; this projection is not a substitute for replaying original artifacts.

Reproduce in a clean checkout of the pinned upstream commit with the existing qualifier, a new output directory, actual Clang 20+, LLVM linker and the exact reviewed QEMU executable:
```sh
python3 -B tools/qualify_hia_composite_bulk.py --output-directory new-output --clang /path/to/clang-20 --linker /path/to/lld --qemu-aarch64 /path/to/reviewed-qemu-aarch64-static
```

**Scope:** the finite two-owner memory-operation and scalar ABI corpus uses Linux user-mode QEMU and eight separate 4096-byte runtime slots. No general allocator, backend-refinement, whole-language, physical-board, native AArch64 host, or Chain AArch64 artifact qualification is claimed. No Chain source, stock compiler pin, native ABI admission, production setting, or migration gate was changed. The Chain native route remains Linux x86-64/ELF machine 62; complete Chain Node/Worker ABI, system I/O, cryptography, and original architecture/OS coverage remain unqualified. The whole-chain cross-target gate remains OPEN.
