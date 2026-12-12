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

## Observed transaction custody (disposable qualification only)

An opt-in observed build samples B63 main-file identity on the actual
write-capable pair-owner connection. The disposable host acquires an
independent no-follow O_PATH anchor before the native invocation and retains
it until return or process exit. The observer captures the actual SQLite
handle returned by the existing provider OPEN. It samples after each INSERT
prepare (before that INSERT executes), after the writer COMMIT prepare
(before the COMMIT step), and after the actual COMMIT step. Each sample is
the anchor, actual Unix descriptor, and fresh named entry device/inode
pair. The existing HIA custody leaf judges the raw samples separately.

The opt-in observer does not edit any provider request/reply or act on a
sample. The stock linked provider and HIA owner remain unchanged. The
qualification build makes SQLite's private Unix POSIX methods symbol
link-visible only to this additional observer; it verifies all allocated
section bytes and normalized relocations are unchanged and still verifies
the exact linked provider/SQLite instruction routes. The methods symbol
and VFS pointer must match before the stock pinned ABI witness offsets are
used. No additional export is admitted.

Cutting after the actual COMMIT **prepare**, after both INSERT/CAS operations,
preserves the old journal on unchanged Rust cold reopen. Cutting after the
actual COMMIT **step** preserves the complete pair. An uninterrupted run
also must close and publish the exact Rust final head. The observations
identify the sampled main file and are not atomic pathname fencing, not
sidecar or mount custody, not an authorization gate or a claim about
replacement during write or power loss. The observer and its environment
inputs are absent from the non-observed artifact.
