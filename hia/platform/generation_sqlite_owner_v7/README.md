# Generation SQLite owner v7 — HIA-emitted existing-journal carrier

This component replaces the runtime C17 carrier of the frozen
[v4 existing-journal owner](../generation_sqlite_owner_v4/README.md) with a
hand-authored Linux x86-64 SysV object emitted by an actual native HIA program.
The three journal state machines, connection policy and SQLite provider retain
their original implementation. SQLite and libc remain dependencies.

This complements the [v6 initialized owner](../generation_sqlite_owner_v6/README.md):
v7 opens an existing original database and applies one raw Event. It performs no
database initialization.

## Interface and preserved operation

The only public symbol is declared in [api.h](api.h):

~~~c
uint64_t trnm_generation_sqlite_owner_v7(
    const unsigned char *input, uint64_t input_length,
    unsigned char *output, uint64_t output_capacity);
~~~

The input remains the exact v3/v4 GPO3 envelope: four magic bytes, the caller's
32-byte journal identity, the original 100-byte Borsh configuration, little-endian
u32 Event and path lengths, and then the Event and NUL-free path. Maximum input
is 17,040 bytes; Event and path limits remain 16,384 and 512 bytes. A successful
result publishes exactly 40 bytes: little-endian u64 sequence followed by the
32-byte root. Every nonzero return leaves the complete external output unchanged.

The unchanged native v4 snapshot opens without CREATE, sets the original
five-second busy timeout, applies and verifies the original trusted-schema,
synchronous FULL and exact existing-schema policy, selects WAL, and enters
BEGIN IMMEDIATE on the actual retained handle. The original v3 coordinator and
append unit then perform full prefix replay, admission, Event insertion and
metadata CAS, complete precommit readback, actual COMMIT and complete postcommit
prefix/suffix replay before the final CLOSE.

Successful connection configuration can persist even if the later Event is
refused, as in the original v4 contract. This profile supplies neither the
public make/Replay closures nor a standalone full GenerationReadback projection.
Original callback integration, recovery authorization, complete capacity and
persistent Node integration remain separate work. It does not retire Rust.

## Complete carrier translation

[carrier_linux_x64.S](carrier_linux_x64.S) is reviewed against the exact
[frozen v4 C reference](../generation_sqlite_owner_v4/carrier.c). No machine code
is obtained by compiling that C reference.

| Responsibility | Preserved contract |
| --- | --- |
| Admission | Original input, output-capacity and overflow-safe disjointness check order |
| Allocation | Eight byte arrays in one zeroed 2,280,116-byte allocation |
| Coordinator | Seven-call maximum, original action routing and terminal publication checks |
| Leaves | 196,736-call maximum, original state clear points and 1,328-byte work area |
| Requests | Original opcode roster, including busy timeout only in initial snapshot action 1 |
| Replies | Actual provider response, full 64-bit length checks and unchanged status slot 248 |
| Native status | Check the upper 32 bits before interpreting the lower status |
| Release | Reset then free every acquired provider exactly once |
| Publication | Copy exactly 40 bytes from owner offset 60000 after successful release |
| Erasure | Actually zero every private byte before freeing the allocation |

The buffers retain their exact C byte-array offsets, including unaligned
eight-byte fields. Every external call is SysV aligned; live state crossing a
call resides in callee-saved registers or stack slots.

Mechanical coordinator refusal depends on the current owner phase: phase at
least four maps to 106, earlier phases to 107. A mechanical leaf failure uses
the original action-at-least-four boundary. Only an otherwise successful result
is changed to 106 by a nonzero, full-width reset result. The v6 initialization
marker and outer stage are absent from this existing-journal carrier.

## Construction and machine readback

The ISA source expresses the carrier's runtime control flow. The standalone
HIA emitter serializes its exact relocatable ELF object; the lifecycle is not
claimed to be expressed directly as high-level HIA SSA. This uses no general
foreign-call feature or cross-target capability of upstream HIA. The journal
policy, replay and append state machines themselves remain real HIA execution.

[authoring/generate_carrier.py](authoring/generate_carrier.py) derives plain and
observed emitter sources from that ISA. [build.py](build.py) then:

1. Verifies the frozen v4 source and original-reference pins.
2. Compiles and executes the selected emitter with the stock Direct or pinned
   Selfhost backend, in an isolated host with no HIA compiler modules loaded.
3. Independently assembles the ISA and requires byte-identical ELF objects.
   Only the actual HIA-emitted carrier object is linked.
4. Compiles the unchanged v3 coordinator, v4 snapshot and v3 append unit.
   Private symbol renaming must preserve their complete machine text.
5. Links the exact provider. The observed profile alone includes the unchanged
   v3 observation hook.
6. Reads the entire final carrier text and resolves every admitted direct-call
   and RIP-relative leaf-address relocation. The original strict provider
   reader also validates the provider machine bodies and SQLite call targets.

The dynamic image exports only the v7 entry. The plain image has no observer
dependency. [link_readback.py](link_readback.py) admits exactly the expected
private targets and four libc functions, and rejects writable static carrier
state. Actual source/tool hashes and emitter streams are retained in build
receipts. Empty standalone includes need no central components registration.

The observed image also passes [observer_readback.py](observer_readback.py):
complete observer machine text, every foreign-call target and all six original
read-only option strings are checked after linking. The original observer source
and earlier import checker remain frozen. New v7 accepts the original import
roster or the exact reviewed GCC 15 Linux x86-64 stack-protected profile. The
latter pins its complete object text and verifies both actual FS:0x28 canary
load/save/check sequences, conditional branches and `__stack_chk_fail` targets.
Compiler hardening is retained. Another guarded compiler shape requires a new
explicit review; this is not a general foreign-import exception.

No historical v4 build receipt is invented or promoted. The preserved v4 source
and private-renaming checks establish their stated scope; they do not claim
byte equality with an unavailable old v4 binary. Plain and observed builds of
the same backend are additionally compared during the normal gate.

## Ordinary component verification

[qualify.py](qualify.py) runs Direct/plain, Direct/observed, Selfhost/plain and
Selfhost/observed. It uses the original eight-Event lifecycle fixtures through
the payment, failure and cancellation branches. Here failure means the normal
recorded generation-failure Event, not an injected transport failure.

The original Rust executable first creates two real journals. Disposable copies
retain their actual identities and exact schema while the existing fixture
helper selects each branch's starting history. Each branch begins in DELETE
mode and is opened and moved to WAL by the native operation.

For each successful Event, the gate checks exact physical metadata, complete
Event rows, output guards, sequence and root, then invokes the unchanged original
Rust owner to cold-reopen and check its checkpoint and record flags. The original
State::apply oracle also admits the complete histories. Separate executions of
the original public bind_job and cancel methods must produce the same raw Event
prefix and root as their native counterparts; actual original connection policy
values are retained.

Observed invocations preserve the original provider replies and record their
actual action, phase, opcode, response length and code. The gate checks the
native policy-response sequence, exactly one OPEN and final CLOSE, all five
transaction actions, and matching Direct/Selfhost observed streams. ENOENT is
allowed only under the frozen filesystem-inspection contract. No injection,
lock-wait campaign, interruption or capacity campaign is added.

The provider builds fresh by default. Explicit provider reuse is fully checked
by the unchanged reader and is recorded as reuse. A complete default run contains
four built images and 52 normal native Event operations. This bounded component
acceptance does not extend original full owner, failure, power-loss, capacity or
production qualification.

~~~bash
python3 -B -m hia.platform.generation_sqlite_owner_v7.qualify \
  --output /absolute/fresh/outside-checkout
~~~

Use the original pinned toolchain and Rust/Cargo environment. Keep every failed
receipt and its raw output; a later passing attempt does not erase an earlier
source or environment failure.
