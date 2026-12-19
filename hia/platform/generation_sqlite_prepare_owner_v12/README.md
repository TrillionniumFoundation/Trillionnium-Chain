# Generation SQLite prepare physical owner v12

This additive component's boundary is the existing-journal public prepare operation. It composes the
unchanged v10 make core with actual HIA SQLite continuations and a HIA-emitted
Linux x86_64 SysV carrier. The original Node remains the external owner of clock,
funding observations and durable task claims.

## Actual responsibilities

The new HIA coordinator captures the typed statement, trusted journal/configuration
and path. It obtains the complete physical snapshot under the original configured
read/write connection and a real BEGIN IMMEDIATE. The exact v10 entry wrapper is
retained as a private renamed HIA function; every original helper body and its
explicit include closure is reused. Pending actions invoke the actual Node
clock, funding or claim interface. No host decision flag or snapshot is accepted
by the public native ABI.

For Prepare, HIA forms the original GPO3 envelope from the actual v10 result.
The original v3 owner still performs full history and proposal admission,
INSERT, changed-row checks, old-head CAS, exact transaction-local readback,
write COMMIT and complete postcommit-prefix replay. Its first actual snapshot
request must match the already executed request byte for byte before that real
held continuation is supplied. The held database is neither reopened nor
replaced during the make callbacks.

For Replay, the original mode-0 command rescans the same still-held write
transaction. HIA compares all raw historical bytes and reruns the full v8
history/readback core. A new private HIA continuation executes actual write
COMMIT prepare/step/finalize. Only after the real finalize response does it
retain the same live database instead of issuing CLOSE. The original mode-1
command then starts a separate read transaction, scans, commits that read
transaction and actually closes. HIA checks the entire committed prefix and
replays the full observed history, including any later valid suffix. There is
no mode-2 command. Replay emits no INSERT or metadata UPDATE.

The carrier completes actual provider reset and free before copying the
72-byte candidate to caller output. It then erases the full 4702880-byte arena
and frees it. Arena erasure follows public copying; provider cleanup precedes it. New buffer owners created by the coordinator are cleared
before drop. Existing internal allocation behavior inside frozen HIA helpers
is retained; this is not a global zeroization claim.

## Private ABI

See api.h for the sole intended public symbol. Its six machine arguments are
input, input length, output, output capacity, a borrowed live Node context and
its real callback. The callback has context/action/request/length/response/
capacity arguments and returns the full actual response length. The callback
is not represented by bytes in the wire request and is not a transferable
serialized authority.

The input is GP12, version u32 1, journal32, configuration100, reserved u32 0,
typed statement608, path length u32, and a NUL-free path of 1..512 bytes.
The prefix through the typed statement is the same field layout as GP10;
the path length is at 752 and path begins at 756. Success publishes ID32 plus
this invocation's sequence8/root32. Errors preserve all caller output.

layout.json records each private offset and bound. The make state remains
327680 bytes. Coordinator fields live above 300000, after the frozen make
result. The first 4096 bytes of the 1 MiB coordinator work span retain the
original make/hash role; the original full snapshot occupies the remaining
bounded span. Native comparisons check its retained bytes on the Replay path.
This does not alter the frozen Direct borrowed-buffer limit.

The Replay commit marker is 1 after preparing the commit command, 2 before
the actual COMMIT STEP is issued, and 3 only after actual successful finalize.
Commit uncertainty preserves status 106. Original make diagnostic codes and
original append-owner result handling remain separate private contracts.

## Native construction and normal evidence

The system ABI transport is hand-authored Linux x86_64 SysV ISA. The new HIA
emitter stores its complete independently assembled ELF object bytes and must
actually execute under each selected backend to produce the linked object.
A second assembly and complete linked text/relocation readback check every byte
and foreign target. This removes a runtime C or Rust SQL transport; it does not
claim that the hand-written ISA's lifetime semantics are high-level HIA SSA,
or that upstream HIA has acquired generic FFI or other target support.

The normal entrypoint is
`python3 -m unittest hia.tests.test_settlement_generation_sqlite_prepare_owner_v12`.
It uses one fresh frozen provider build, one fresh locked original Node build,
and four independent normal profiles: Direct/Selfhost, each plain/observed.
Every profile retains the original eight Prepare/Replay scenarios, actual Node
clock/funding/claim and cold-open behavior. The candidate physical ABI receives
only the trusted pins, typed statement, path and live Node capability; the Rust
candidate has no SQLite transaction, insert, CAS, or make dispatch loop.

The successful normal census is 32 complete physical owner invocations and
32 independent v8 readback ABI invocations, plus 32 original public prepare
comparisons across all nine readback fields. These 64 observable ABI calls do
not purport to count every internal HIA state-machine step. Observed builds
retain 16 full provider traces and 28 actual Node callback trace prefixes.
Those prefixes must end at the successful initial scan FINALIZE, after actual
BEGIN IMMEDIATE and before append/COMMIT/CLOSE. The complete later transcript
must close the same invocation's sole opened provider handle. Replay has no
append/CAS continuation, and both original and candidate raw journal records
must remain equal across Replay.

The driver keeps every raw command result, actual guard/result packet, trace,
Node observation, independent body comparison, image and build receipt. It
checks source/compiler/provider/Rust tool identity again in a finally block.
`result.json` records PASS or the original failure; earlier receipts are never
renamed into a successful run. Evidence goes to the explicit
`HIA_GENERATION_PREPARE_OWNER_V12_EVIDENCE` directory, otherwise to
`RUNNER_TEMP/hia-observations/generation-sqlite-prepare-owner-v12`, otherwise to
a retained fresh temporary directory. The normal gate makes no fault,
interruption, malicious-input, pressure or full error-domain claim.

This does not replace the Node owner, readback_current, recovery authority,
generic FFI, non-Linux targets, complete error-domain qualification, service
limits, Rust package retirement or production activation.
