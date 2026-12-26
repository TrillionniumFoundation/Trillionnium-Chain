# AArch64 static Ingress Snapshot v3

This additive package binds the six original AArch64 objects to ordinary C,
C++ and Rust link inputs. The twelve public entries and all original HIA
programs remain unchanged. Five internal symbols use the existing `wis3_`
namespace, and the embedded reader uses `.wis3_read_rx` and `.wis3_read_rw`.
Every other symbol property, instruction, constant and relocation must remain
identical. Fifteen original packaging operations retain all six archive members
and reproduce the complete deterministic archive.

`build.build(output, *, owner_image, reader_image, operation_manifest)` requires
actual previously emitted HIA constructor artifacts and complete actual-slice
operation receipts. It invokes the unchanged AArch64 native builder afresh,
including all five complete Core, bounded-reference and relocation checks. It
does not claim to reexecute those HIA constructors. Each supplied input and the
entire declared source set must remain unchanged through the build.

`inspect_consumer(binary, directory, *, expected_needed, expected_runpaths)`
requires an ordinary executable. It compares all six complete relocated text
sections, all seventeen strong globals, all twelve public entries and the exact
61,440-byte reader image. It requires a single 57,344-byte RX region followed by
the original 4,096-byte RW cache, exact runtime dependencies, no private dynamic
symbols, no runtime search paths unless explicitly declared, a non-executable
stack, GNU RELRO and eager binding. GNU AArch64 linkers use the existing 4 KiB
maximum page size and separate-code options when consuming the source script.

The original static qualification supplies the unchanged seven Rust methods,
sixteen ownership refusals and four C11/C++17 consumers at O0 and O2. Their
complete bodies, exact errors and original 60-second command budgets remain
required. An archive or source inspection alone does not certify those runs.

This package is a static callable foundation. It does not select an ordinary
Worker, implement the separate ingress-flush mutation, replace the save/CAS
owner, qualify Cargo, retire a Rust package, or close a whole-chain gate. The
original panic, allocation, cleanup-failure and full 64 MiB JSON limitations
remain explicit. Genuine HIA business operations and literal platform ISA are
reported separately.
