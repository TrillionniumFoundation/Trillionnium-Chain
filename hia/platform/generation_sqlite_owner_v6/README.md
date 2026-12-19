# Generation SQLite owner v6 — HIA-emitted system ABI carrier

This component replaces the complete repository-authored C17 carrier around the
[v5 initialized owner](../generation_sqlite_owner_v5/README.md) with an actual
HIA-emitted native object. The five journal state machines and pinned SQLite
provider remain unchanged. SQLite and libc remain required dependencies.

## Interface and scope

The only public symbol, declared in [api.h](api.h), is:

~~~c
uint64_t trnm_generation_sqlite_owner_v6(
    const unsigned char *input, uint64_t input_length,
    unsigned char *output, uint64_t output_capacity);
~~~

The input is the unchanged v5 GPO5 envelope: four magic bytes, original 100-byte
Borsh configuration, little-endian u32 Event length and path length, then exact
Event and NUL-free path. Event length remains 1–16,384; path length remains 1–512;
the maximum input is 17,008 bytes.

The operation accepts the same bounded fresh absent or physically empty
database path in an existing parent. No handle, journal identity, continuation,
State, provider reply or acceptance decision comes from the caller.

Success publishes the actual stored identity (32 bytes), committed sequence
(little-endian u64), and root (32 bytes). Input and output suffix are unchanged.
Any nonzero result preserves the entire output. Status meanings remain v5's.

This is a raw first-Event operation. It does not implement public make/Replay,
external owner callbacks, recursive parent creation, recovery authorization,
full capacity, production Node integration or Rust owner retirement. Normal
component acceptance does not replace an earlier complete qualification.

## Complete native ownership

[carrier_linux_x64.S](carrier_linux_x64.S) is the independently reviewable ISA
source, translated from the exact [v5 carrier](../generation_sqlite_owner_v5/carrier.c).
It retains all of the carrier's responsibilities:

| Responsibility | Preserved contract |
| --- | --- |
| Arguments | Original check order and overflow-safe input/output disjointness |
| Ownership | One zeroed 2,380,372-byte allocation, exact thirteen-buffer layout |
| Outer stage | Three-call bound and actual initializer/owner/final-stage routing |
| Initialization | 100-call bound, exact request/response and opcode roster |
| Held owner | Seven-call bound, same five actions and actual return slot 248 |
| Leaves | 196,736-call bound, exact opcodes and state reset points |
| HIA returns | Check all upper 32 bits before interpreting the low status |
| Release | Reset/free the same provider on every acquired-provider path |
| Publication | Copy exactly 72 bytes after successful reset and provider free |
| Erasure | Actually zero all 2,380,372 bytes, then free the private allocation |

A nonzero initializer COMMIT marker at offset 3072, or outer phase at least two,
selects status 106 on mechanical refusal. The original initializer sets the
marker before the real COMMIT STEP. An inner owner result is delivered back to
the unchanged outer HIA stage, preserving its post-initialization uncertainty
classification. No successful rollback is inferred from a later failure.

The initializer-to-snapshot transfer copies the complete actual private state
plus original identity/path request. The HIA state machines continue to decide
SQL, identity/root checks, replay and acceptance. Ordinary unaligned little-endian
word operations preserve the original byte-array layout. Every call has a
16-byte-aligned SysV stack, and values crossing calls live in callee-saved
registers or stack slots. The carrier has no writable static state.

## Actual HIA construction and machine readback

The locked Core language has no generic syscall/foreign-call opcode. This uses
the established repository technique of HIA emitting a relocatable system ABI
object. [authoring/generate_carrier.py](authoring/generate_carrier.py) authors
plain and observed HIA emitters from the assembly; it never compiles the old C.

Each build performs the following work:

1. Check authoring and frozen v5 source/evidence pins.
2. Compile the selected HIA emitter using stock Direct or pinned Selfhost.
3. Execute that native emitter in an isolated host with no host compiler loaded.
4. Assemble the ISA source independently and require identical object bytes.
   Only the HIA-emitted object is linked.
5. Compile the five unchanged HIA units. Their text hashes must equal the
   corresponding retained v5 normal-build hashes; private renaming preserves
   machine instructions.
6. Link the emitted carrier, five units and exact provider. The observed profile
   additionally links the unchanged v3 observer.
7. Read the final carrier's complete instruction region and every relocation
   target. Private calls and leaf addresses must resolve to their exact functions;
   libc calls must resolve to the expected PLT/GOT names. The unchanged strict
   provider reader also checks its final machine bodies and SQLite call targets.

[link_readback.py](link_readback.py) admits only the two RIP-relative leaf
addresses and direct-call relocations. The final image exports only the new
entry. Plain builds have no observer dependency. Receipts retain actual emitter
input/streams, compiler evidence, independent object identity, disassembly,
relocations, machine readbacks, and source/tool identities. The frozen C file is
a semantic source reference, never a runtime object.

## Ordinary verification

[qualify.py](qualify.py) runs Direct/plain, Direct/observed, Selfhost/plain and
Selfhost/observed fresh invocations. Plain cases start absent; observed cases
start physically empty. The default provider build is fresh. Explicit provider
reuse is checked by the unchanged strict reader and recorded as reuse.

Every case checks actual WAL/configuration, generated identity, first Event,
root, guards and closed sidecars. The unchanged original Rust owner cold-reopens
the native journal. Its public Prepare replay preserves the first Event, and
original Begin/Bind continue the same journal to three Events under the same ID.

Both real observed provider streams must equal the exact retained v5 ordinary
traces. Each trace also independently checks the actual action, phase, opcode,
reply width and code, exactly one initialization OPEN and one final CLOSE, and
all held transaction/readback actions. The old baseline is reused as recorded
evidence; it is not claimed as a fresh v5 execution.

~~~bash
python3 -B -m hia.platform.generation_sqlite_owner_v6.qualify \
  --output /absolute/fresh/outside-checkout
~~~

Use the existing pinned HIA compiler/toolchain and original Rust/Cargo
environment. The normal gate makes no claim about full failure, interruption,
power-loss or service-capacity qualification.
