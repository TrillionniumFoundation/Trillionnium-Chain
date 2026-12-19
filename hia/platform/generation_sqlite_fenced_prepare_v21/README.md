# Physical recovery fence for the prepare owner, V21

This additive Linux x86-64 component checks a complete recovery checkpoint while
the existing V12 owner's first real SQLite `BEGIN IMMEDIATE` transaction remains
held. It does so before re-entering the make core and before any external Node
clock, funding, durable claim, generation INSERT or head update. Its independent
HIA `frame` and `fence` units preserve all five frozen V12 native units, including
the 128-function physical prepare coordinator.

## Private request and result

`GP21-v1` is the existing GP12 packet with magic `GP21`, followed by the expected
checkpoint: an eight-byte big-endian positive sequence and a nonzero 64-byte
root. The sequence must fit a positive SQLite signed integer. The original path
length and path remain at offsets 752 and 756; the complete input is 829–1340
bytes. No signed domain, stored schema, generation record or event encoding is
changed. The result remains the V12 72-byte prepared ID and committed event head.

The HIA frame validates the whole envelope and captures the expected checkpoint,
original journal and complete configuration into a private 204-byte suffix. It
reconstructs a genuine GP12 packet for the unchanged coordinator. The 4,703,088
byte arena retains every V12 offset. Admission occurs before provider creation.

The HIA fence validates the exact held-snapshot state and compares its journal
and configuration with the captured request. It hashes the actual snapshot
configuration and journal with the original recovery-context function, then
hashes the original checkpoint domain, context, big-endian `event_count + 1`
and event root with the original SHA-512 implementation. It compares all 72
checkpoint bytes. Counts at or above `i64::MAX` and mismatched checkpoints are
refused with status 121. Invalid physical snapshot shape returns 100; capacity,
internal-hash and owned-buffer allocation errors retain 102, 103 and 104.
The temporary owned 132-byte context buffer is wiped and dropped on completion.

The hand-authored SysV carrier performs only pointer admission, private copies,
bounded dispatch and cleanup. Its ELF object must be emitted by an actually
executed Direct or pinned Selfhost HIA emitter, equal an independently assembled
reference, and retain every byte and checked relocation target after linking.
Both new units and all five old units are checked separately. Failure preserves
the public output. Provider reset/free releases the held writer before return;
the complete private arena is then wiped and freed.

## Boundary

The supplied checkpoint is a comparison target, not authenticated authority.
The external recovery/Witness owner must authenticate and supply it. This
component does not integrate durable Witness compare-and-swap or grant live
dispatch authority. The original Rust Node callback still owns funding and
durable claims; there is no atomic transaction spanning that separate store and
the generation journal. SQLite, libc and the source-bound provider remain.
Production activation, a complete public Rust ABI replacement, full allocation
and interruption qualification, non-Linux targets and Rust retirement remain
open. The test report records actual execution separately from build admission.
