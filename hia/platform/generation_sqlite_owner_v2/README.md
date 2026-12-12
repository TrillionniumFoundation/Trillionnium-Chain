# Private generation journal replay and SQLite CAS owner

This component joins the exact raw SQLite journal, the eight original Event
variants, the native replay reducers, canonical append hashing and physical
compare-and-set in one opaque invocation. The invocation takes the original
journal identity, expected configuration, one original Borsh Event and a path.
It accepts no projected record, operation census, decoded tag, previous or new
head, supplied hash result or acceptance flag.

The HIA coordinator owns all business decisions. Its C carrier captures the
bounded input, retains separate private buffers, runs three actual stock HIA
images and forwards each real provider response unchanged. The three images
and the checked native TaskKernel SQLite provider are linked into one ELF with
one dynamic export. Neither the continuation arena nor a leaf's acceptance
result is exposed as a caller-writable interface.

## Two transactions and one private invocation

1. HIA constructs the fenced snapshot request from its retained identity and
   path. The existing native path policy examines the main file and journal,
   WAL and SHM sidecars. The native snapshot opens READONLY and NOFOLLOW, checks
   the exact original schema and typed metadata, and reads every ordered event
   in one transaction. It validates each actual BLOB's Borsh structure and
   original event-chain SHA-256 before retaining it. Its result becomes
   available only after statement finalization, COMMIT and physical CLOSE.
2. The coordinator checks the actual terminal state, journal identity, complete
   expected configuration and configuration-derived journal bound. Starting
   with empty private maps, it passes every retained raw Event to the same
   native decoder/dispatcher. It derives the selected record and complete
   Prepare and operation censuses from earlier native acceptance. The complete
   native journal fold must finish at the exact observed extent.
3. HIA applies the proposed raw Event to those same private maps. Only after
   real acceptance does it invoke the canonical append implementation using
   the physically observed old head and the exact retained proposal. It builds
   the physical append request internally from the resulting old/new pairs.
4. The fenced append image checks the same-loan Borsh/hash proof, performs its
   native path policy, opens READWRITE and NOFOLLOW, and takes BEGIN IMMEDIATE.
   Its fixed SQL requires the exact identity, configuration and old head. It
   inserts the bound raw Event, requires one changed row, compares-and-sets the
   metadata, requires one changed row, COMMITs, finalizes and closes. The
   coordinator requires that actual closed result to equal its retained new
   head before it permits an external output copy.

The read transaction closes before the write transaction opens. A real
concurrent successor between them makes the old-head check fail. This is not
the original owner's single held write transaction, precommit full-state
readback or postcommit full-state readback. No whole persistent-node gate or
original Rust owner retirement follows from this scoped boundary.

## Original state and temporary limits

The private record map stores the native-derived record ID, complete original
569-byte statement, funding obligation, retained settlement operation and all
eight presence/state bits. The task census contains every accepted record ID
and its task. One complete operation-key census contains every accepted Intent
and Settlement operation, including operations belonging to subsequently
cancelled or failed records. It has no deletion or replacement. Exact key
lookup uses full 32-byte comparisons. The native Prepare and transition rules
establish uniqueness; the carrier does not deduplicate or select records.

These are the fields read by the original `State::apply` transitions. Complete
job, verdict, failure, cancellation, settlement and payment values remain in
the exact durable raw journal. This component does not implement a general
public readback API or retain those unused payloads in its ephemeral index.
Every new invocation rebuilds its private state from the actual journal.

The original configuration range remains 1–4,096 records, with its original
12-events-per-record journal bound. The existing snapshot image has one MiB
of private storage. A larger physical journal produces explicit status 102
before any append. The frozen dispatcher supports at most 4,096 operation keys;
the coordinator refuses capacity rather than omitting an operation. Its
record arena allocates exactly 256 + 648 × configured records + 131,072 bytes.
These temporary capacities are not changes to the original on-disk schema or
claims of full original service capacity. Linear scans have no service-budget
qualification.

## Private ABI and publication

The sole export is:

```c
uint64_t trnm_generation_sqlite_owner_v2(
    const unsigned char *input, uint64_t input_length,
    unsigned char *output, uint64_t output_capacity);
```

The input must remain readable for its initial bounded capture, and output
must be disjoint. `GPO2` is a new private invocation namespace, not a stored
schema or signed domain. Integers in this frame are little endian.

| Offset | Bytes | Input |
| --- | ---: | --- |
| 0 | 4 | `GPO2` |
| 4 | 32 | Expected original journal identity |
| 36 | 100 | Complete original Borsh configuration |
| 136 | 4 | Raw Event length, 1–16,384 |
| 140 | 4 | NUL-free path length, 1–512 |
| 144 | Event length | Exact original Borsh Event |
| Following Event | Path length | Exact owned path bytes |

Success publishes exactly 40 bytes: the little-endian new event sequence and
its 32-byte SHA-256 journal head. This is distinct from the original public
V3 recovery checkpoint, which has sequence `events + 1` and a 64-byte SHA-512
root. Neither value grants recovery authority. An output suffix is untouched;
every nonzero return preserves the entire external output.

| Return | Meaning |
| ---: | --- |
| 0 | Actual closed SQLite append result published |
| 100 | Private framing, expected pin, physical snapshot or precommit CAS refusal |
| 101 | Original Event replay or canonical append refusal |
| 102 | Explicit output, snapshot or private-map capacity refusal |
| 104 | Actual private allocation failure |
| 106 | Failure at COMMIT or later; no publication and cold recovery is required |
| 107 | Mechanical ABI, request extent, routing or cleanup inconsistency |

The carrier always destroys its private provider and buffers. A successful
native close must leave no retained provider capability. For a failed physical
continuation it resets the real provider before returning. A process killed
after COMMIT has durable uncertainty even though no successful result was
published. Repeating the same raw Event is not the original public method's
`Update::Replay` operation; it is checked again against a fresh journal fold.

The internal coordinator state is 65,536 bytes and its hash work is 1,328 bytes.
An actual terminal leaf return is transported at state 248..255 after the leaf
has finished. The remainder of that leaf state stays unchanged. The snapshot
loan therefore remains exactly 1,048,576 bytes, within the existing Direct
export bound. The carrier checks the entire 64-bit foreign return, including
Direct's upper 32-bit ABI status. It never truncates an ABI refusal into a
successful HIA status.

## Source and machine binding

The two delegate sources differ from the canonical dispatcher and append
`f0` bodies only in their function declarations. `bindings.json` fixes those
reviewed bodies; the builder compares the complete body bytes before and after
building. All named helper sources still pass the repository's independent
Core admission and explicit composition rules. No backend limit is changed.

The builder checks each stock object's import/export inventory and exact text
before and after private symbol binding. It independently reads back the
current real provider build through the unchanged canonical provider reader.
The final link uses that build's exact SQLite, native provider and native ABI
witness objects. `link_readback.py` then verifies the actual linked provider
and witness instructions. A provider call resolved privately inside the ELF
must target the unique same-name function in that captured SQLite object;
the actual callee's instructions must match its compiled body, apart from its
ordinary recorded relocations. Other foreign calls retain exact PLT target
checks. The version script hides every internal HIA and provider entry.

The optional observer artifact adds test-only tracing and process termination
after actual provider calls. It changes neither requests nor replies. The
plain artifact has no observer hook or observer environment inputs. The
qualification carrier accepts only named private disposable fixture paths.

## Verification and remaining scope

The scoped suite builds the exact locked original Rust crate, has it commit
and cold reopen two independent journals, and compares all eight native
transitions against the verbatim original `State::apply`. Every successful
native append is checked against the full physical rows and an actual new
original-owner process, including its V3 recovery checkpoint and retained
record flags. Multi-record cases exercise task uniqueness and the shared
Intent/Settlement operation census. Rehashed invalid histories, malformed
Events, wrong configuration/identity and real snapshot capacity must refuse
without writing or publishing.

Physical controls use actual SIGKILL after INSERT, CAS and COMMIT. Separate
tests hold an independent SQLite reader in DELETE journal mode so the actual
COMMIT returns SQLITE_BUSY. Another writer commits after the native snapshot
has physically closed and before CAS, establishing a real stale-head refusal.
The final-link tests mutate actual provider/witness/callee instructions and
retarget an actual SQLite call to another real SQLite function; the new reader
must reject those artifacts before any load or invocation.

The original filesystem policy remains a pre-open inspection without a
path-to-descriptor race guarantee. Recovery/witness authorization, rollback
floors, external owner claims, actual proof and payment observations, public
operation replay semantics, full original capacity, power-loss behavior,
same-transaction readbacks and live Node integration remain separate work.
Typed synthetic verdict and payment Events in this suite are test values.

Initial development observations included an environment-fence refusal when a
Rust loader path was passed into the native provider build. A clean subprocess
rebuild passed the unchanged provider gate. Independent native execution also
found an eight-byte snapshot transport overrun of Direct's bound and mistaken
candidate field offsets. Those failed observations were retained; the current
transport and candidate mappings were corrected and independently replayed.
Source admission or a linked artifact alone is not execution qualification.

```sh
python3 -B -m unittest hia.tests.test_settlement_generation_sqlite_owner_v2 -v
```
