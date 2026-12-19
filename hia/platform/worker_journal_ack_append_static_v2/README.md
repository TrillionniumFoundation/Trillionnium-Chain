# Complete Ack static capsule, version 2

This additive package archives the actual complete Ack-v2 objects. It does not
replace the frozen Ack-v1 manifest or relabel that archive. Native construction
retains the unchanged genuine HIA encoder, append policy and clock conversion;
each necessary private symbol rename checks every instruction, constant and
relocation. The two new ownership adapters are separately source-bound native
constructors. All archive members are read back and independently re-archived.

`build(output)` returns `(owner.a, manifest)`. The directory includes
`static-owner.json`, `owner_sections.ld`, `objects/<member>`,
`recovered/<member>` and the actual native build. Member and global counts are
derived from those actual objects. All public functions, including shared
append diagnostic accessors, must be retained together by a consumer.

`inspect_consumer(binary, directory, expected_needed=..., expected_runpaths=())`
checks every complete native text with its actual resolved relocations, the
entire unchanged v3 reader/File image and its single statx cache, complete
file-backed PT_LOAD extents, absence of storage overlap, non-executable stack,
RELRO/eager platform binding, dependencies and dynamic-symbol boundaries.
It does not rewrite the executable, archive, source or proof directory.

Every build actually partially links the new archive with the unchanged old
Ack archive, checking all strong globals and runtime imports. Qualification
can additionally include the private, ingress, replacement, flush and TaskLock
capsules. All six inspectors examine the same four ordinary C11/C++17 O0/O2
PIEs before those executables perform real-clock Ack appends and authentic
failure-loan lifetime tests. A second complete partial link also retains the
old Ack probe; no old kernel, symbol or test is silently dropped.

The complete original Ack comparison uses the real system clock. Each actual
timestamp is bounded by its own call interval and checked against the full
written record. All original failure status/diagnostic words and filesystem
effects are compared exactly. Same-read UTF-8/JSON bytes remain valid after the
failed path is replaced or unlinked. These gates do not claim fault-clock
unwind, allocator equivalence, a four-second service budget, complete Worker
selection, production activation or retirement.
