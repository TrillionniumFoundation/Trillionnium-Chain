# Canonical ELF reference-object file storage

The writer and next-task reference builders assemble source-owned GNU/Linux
x86-64 ET_REL objects. Their actual HIA constructors still emit the same
complete, source-pinned objects. This helper changes only how independently
assembled reference bytes store sections in a file.

The retained comparison of GNU as 2.42 in the admitted Ubuntu 24.04 image
and GNU as 2.46 on the authoring host found identical section payloads,
symbols, relocations, flags, links and address alignments. Version 2.42
inserted extra zero file-padding before the page-aligned embedded images.
Version 2.46 stored those sections with an eight-byte file alignment cap.
For the qualified writer this was 1,248 extra bytes; for the original
next-task object it was 3,960 bytes.

`canonicalize(raw, retained=None)` preserves all header and section fields
except the section table's file position and each section's file position.
It preserves section indices and physical payload order, copies every
file-backed payload unchanged, and leaves NOBITS sizes and all declared
address alignments unchanged. It removes only zero padding between declared
file-data regions. It refuses unsupported layouts, overlap, nonzero
unaccounted bytes and trailing data. It does not accept a linked image.

The caller still checks its unchanged complete emitted-object size/SHA256
and semantic profile. Payload, symbol, relocation or alignment changes
cannot become accepted merely by passing through this storage conversion.
This helper is a hosted reference-build operation; it is not part of the
native owner or an instruction-semantics verifier.

When `retained` names a new directory, the actual raw assembler output is
written as `assembled.o` before parsing. The successful canonical bytes and
a receipt are retained as `canonical.o` and `receipt.json`. Refused layouts
retain the raw input and a refusal receipt. Build readback uses
`verify_retained(directory)` to recompute and compare the complete byte
transformation. The build already retains its actual assembler binary.

The seven tests in `hia.tests.test_elf_object_storage` compare both actual
owner references with their unchanged emitted-object pins, check every
section field/payload, exercise storage-padding portability and verify
refusal of changed evidence. All modified ELF fixtures are inspected as
data; those tests never execute or dynamically load a modified image.
Historical loader/consumer holds keep their original status.
