# M12 bounded retained two-event SQLite owner

This experimental offline owner admits the full hash-validated, identity-bound SQLite history
under the exact existing native v4 connection policy, retains its real SQLite
`BEGIN IMMEDIATE` writer handle, and applies both original Borsh events in
order using the same original HIA reducer and one private map. If either
proposal refuses, no append SQL is issued. There is no caller acceptance
ticket or projection input.

On that same handle the owner issues the first INSERT and old-to-first-head
CAS, verifies a full held scan matches the exact first candidate, then issues
the second INSERT and first-to-final-head CAS. It independently verifies a
full held scan matches the exact two candidate rows before its only COMMIT.
Neither CAS is an independently durable publish. The owner subsequently
reuses the frozen v3/v4 fresh read transaction, exact prefix comparison,
complete semantic replay (including any permissible suffix), and physical
close before output. Precommit failure closes the owner without publication;
the inherited post-COMMIT uncertainty status is 106. No retry is authorized.
The disposable qualification kills the process after the first and second
physical INSERT/CAS and held readback, before COMMIT; unchanged Rust cold
reopen observes the old head, not a partial pair. Independent readers see the
old head at both held readback barriers and a competing writer is still
`SQLITE_BUSY`. Separate runs lose their reply immediately after the actual
COMMIT step and after actual postcommit CLOSE. In both cases unchanged Rust
cold reopen observes the exact full pair. The native read-only historical
reconciler sees only the original current root before COMMIT, and classifies
both prior exact roots as historical and the final root as current after it.
This tests process interruption and lost replies, not raw power loss, and
does not authorize retry.

The only external symbol is `trnm_generation_sqlite_pair_owner_v2`, with
the immutable four-argument v4 ABI shape. The frame is two little-endian u32
lengths followed by an exact original GPO3 envelope (first event plus file
path) and the second event. The first event retains the protocol's
16,384-byte ceiling; this bounded profile limits the second event to 14,000
bytes to keep the privately retained buffer separate from all SQL request
and output fields. The total frame may not exceed 31,048 bytes. A successful
40-byte result contains the final sequence and root; failures do not publish.

The mechanical C carrier is generated from the checked v4 carrier by three
literal substitutions: the export symbol, the input cap and the continuation
hop cap. The existing provider, SQLite call routes and machine-code validation
are retained. The only changed dispatch is the native pair coordinator; the
v4 scan and v3 append leaf still run from their frozen sources. This artifact
is a bounded test/qualification profile, not production integration, a new
database initializer, or a replacement for arbitrary public make/replay
closures. It does not imply Rust retirement or Node cutover readiness.
