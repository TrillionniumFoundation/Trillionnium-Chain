# Worker TaskDirectory on native Linux AArch64

## Candidate boundary and retained sources

This namespace is an external AArch64 implementation of the independent
TaskDirectory transport delivered by genuine J commit
196c6d24f0e1ff1520eb36b8b65d4f0fb9a37e6a (tree
33a22a002571b5fe72554c18e383d6ae03aabcf0). Its source admission reads that real
Git checkout, the complete original 65-source contract, the exact original
directory HIA leaf, and every file of this namespace. External candidate
files are recorded separately from committed repository files.

The original x86-64 sources, 18-file caller batch, guards, archive and ordinary
qualification remain their original artifacts. The independent directory
leaf is a source input; Node's eighteen products are not inputs. Current
ordinary Worker selection is a later source integration step and has no
PASS claim from this candidate.

## HIA and the complete frame

The original logical protocol has a 64-byte header and directory capacity
from 32,768 through 1,048,576 bytes. Its largest directory frame therefore
contains 1,048,640 bytes. Phase-zero paths have no additional 1 MiB bound.

The pinned Hepta 62649 compiler allows at most 1,048,576 bytes in each
borrowed range. The new explicit entry uses four loans: immutable metadata,
immutable payload window, mutable action output, and zero-length scratch.
The compiler limit and the original three-loan direct helper are unchanged.

The first 64 metadata bytes are the original header. Four following words
carry the logical frame length, stream stage, cursor and absolute payload
offset. Directory payloads fit in one complete window. Every original HIA
function is preserved through a finite header/payload parameter expansion;
source-transition.json records all changed lines and reconstructs every
original byte.

A phase-zero path exceeding one window is validated by new HIA:
its exact original header is checked, its final byte is examined first, and
its complete interior is then scanned in consecutive windows. This retains
the original missing-terminator precedence, interior-NUL result, empty-path
result and canonical open action. No path bytes are truncated. The assembly
glue only validates numeric loans and explicit HIA continuation requests.

The six-argument public step ABI verifies all original pointer ranges,
overflow and mutable aliases. A private packed return's high 32 bits are
checked before its HIA u32 result is used. Action data stays private until a
successful final decision and sufficient caller output capacity.

## Actual Linux transport and descriptor ownership

The AArch64 transport uses openat 56, fstat 80, getdents64 61 and close 57.
The actual open flags are O_DIRECTORY | O_CLOEXEC | O_NONBLOCK (542720).
The original canonical action vocabulary remains 257/5/217/3 and 591872;
the transport admits those exact actions before issuing the target syscall.

Actual AArch64 struct stat occupies 128 bytes. st_mode is a four-byte value
at offset 16 and st_blksize a signed four-byte value at offset 56. The
transport maps just those two fields into the original 144-byte canonical
stat message, preserving the signed extension. abi_probe.c checks the real
headers and native platform before qualification.

An invocation closes only the descriptor it opened and still owns.
Descriptors supplied for iteration or explicit close follow the original
ownership state machine. Entry keeps the original Rc-held iterator lifetime,
path spelling and arbitrary Unix filename bytes. UTF-8, u32 parsing,
deadlines, NotFound priority and complete task unions remain at the original
Worker caller layer.

## Build and proof

static_build.py requires actual Linux AArch64 and a fresh external output.
It binds the exact clean Hepta commit/tree and all its materialized compiler
sources. compiler_entry.py uses the public build_core API for an explicitly
admitted four-loan f0. An audit context rejects external execution during HIA
machine emission. The producer receipt must identify direct machine code
without a C/Rust/LLVM fallback and without a native-execution claim.

The complete archive has three members: direct HIA, segmented ABI glue and
syscall transport. Only the public symbol is renamed on the original emitted
object. Both assembly adapters have exactly one owned CALL26 relocation.

Loaded-code checks bind the complete allocated .text of every member to the
actual executable, including each function's exact address, size, binding,
visibility and section. Only the exact owned CALL26 instructions may differ
from relocatable object bytes. Executable LOADs are RX, GNU_STACK is
nonexecutable, and writable executable mappings are refused. Linker-specific
private-symbol identities are taken from actual target observations.

Fifteen explicit mutations exercise binding, visibility, type, extent,
section, address, duplicate names, full text, owned call target, writable
code/load and relocation type/symbol/addend. These mutate external copies;
the original object and executable remain unchanged.

## Qualification obligations

The retained functional suite remains complete:

- 3 original wrapper methods;
- 11 original native directory methods;
- 6 original Worker path/FD/error/lifetime comparisons;
- 993 original canonical HIA cases;
- 7 original transport ownership cases;
- the actual 16 original scan methods and 2 typed conversions, retained by
  exact name for the subsequent ordinary Worker entry.

The 159-case capacity/path probe has already run against J's actual retained
x86-64 archive. Its entire 38,844-byte observation stream is fixed by SHA256
f466ce2071cd2e13c552b170b568a0acb7854bff49f6309771fe55b47490629e.
A separate exact-text readback reran the same held x86-64 ELF and preserved
its source and physical interval. The ARM execution must reproduce every
byte of that stream. These cases cover the maximum directory frame, adjacent
lengths/capacities, a record at the end of the full payload, multiwindow
paths and terminator/error precedence.

Twenty-eight ABI controls use an explicit fixture borrowed entry to isolate
range and protocol refusals. That fixture result is recorded as ABI evidence
and is kept distinct from execution of the emitted HIA.

Use the actual fresh source root, fixed HEAD and original external reference:

    python3 -I -B -S static_build.py --root GENUINE_J --head 196c6d24f0e1ff1520eb36b8b65d4f0fb9a37e6a --compiler GENUINE_HEPTA_62649 --output FRESH_NATIVE
    python3 -I -B -S qualify.py --root GENUINE_J --head 196c6d24f0e1ff1520eb36b8b65d4f0fb9a37e6a --native FRESH_NATIVE --rust-bin NATIVE_RUST_1_95_BIN --reference-root RETAINED_REFERENCE --output FRESH_QUALIFICATION

The finite command budget remains 120 seconds per original native command.
The retained ordinary command and artifact budgets remain 2400 and 900
seconds. This candidate does not assign a new ordinary result to J's old
HEAD, another host, or an unexecuted Cargo configuration.
