# Current Cargo metadata V65

V65 records the complete Cargo metadata transition for the M05 typed metadata
candidate and the Worker subreaper candidate. The V63 and V64 authorities,
readers and historical tests retain their original source epochs and refusal
behavior. V65 replays those authorities before admitting its own finite current
source relation; a matching historical digest alone is not an authority replay.

## Source and graph scope

The genuine historical source is commit
`2565b636c352783d9f23e90856375e1dc4bb6e56`, tree
`4f88f122302772f7401f05f9ded3e34c984dfe53`. The 688 retained inputs have
exactly eight explicitly bound changes: the additions registry, four M05
Cargo/build/source files, and three Worker Cargo/build/source files. The complete
current roster contains 841 inputs: 34 manifest/lock documents, 484 target source
paths, 24 crate README files and 299 auxiliary inputs.

The 153 additional bindings cover the complete M05 current publication (96
paths), Worker current source contract (102 paths), and both Worker publication
outputs, with overlap removed. Genuine historical Git objects establish that
92 of those additional paths already existed and 61 were absent. Current inputs
must all exist as canonical regular files with their recorded complete physical
modes. Absence, symlinks, hard links, source changes, mode changes and interval
changes are refusals.

Only two manifest feature declarations are added:

- `trnm-mempool/hia-mempool-typed-metadata-native = ["dep:sha2"]`.
- `trnm-worker-agent/worker-subreaper-candidate = []`.

The complete normalized graphs must equal the historical graphs after only the
explicit feature declarations and workspace all-feature resolution changes.
Locks, package dependencies, target declarations, workspace membership and
default feature definitions remain equal in this finite relation.

| Actual graph, in each source period | Members | Packages and nodes | Registry packages | Local targets |
| --- | ---: | ---: | ---: | ---: |
| Workspace default | 30 | 187 | 157 | 481 |
| Workspace all features | 30 | 192 | 162 | 481 |
| Fuzz default | 1 | 155 | 142 | 417 |
| Fuzz all features | 1 | 155 | 142 | 417 |

Each observation executes eight real locked, offline Cargo metadata commands:
these four graphs on both independent actual source roots. Full Cargo JSON is
normalized only for recorded checkout and Cargo home paths. The retained four
historical graphs must also equal the complete frozen V63 current graphs.

## Current entry and evidence

`run_current_cargo_metadata_v65.py` executes the 26 real source, graph, physical
input and authority control methods, with exact unique test IDs and no skipped
methods. It then runs two independent complete eight-command observations. Raw
stdout and stderr, exit status, tool identities, registry archive identities,
source identities and physical before/after intervals are retained. Both
observations must belong to the same complete source, reader, tool and graph
interval. Sixteen caller and preparation controls check role, head, event, workflow,
interval, physical inputs and qualification-scope refusals. The actual current
entry rejects an invalid hosted context before controls or metadata can start.

Generation and replay modes are preparation evidence. They explicitly do not
qualify a committed current head. Local and hosted modes bind the literal
candidate Git HEAD, its current input bytes and modes, complete reader sources,
publication readback, clean tracked source and the actual target source counts.
The current V48/V65 producer reader consumes the first observation's actual raw
default metadata and repeats the exact committed source admission.

The dedicated `.github/workflows/hia-current-cargo-graph-v65.yml` calls this
current entry for the candidate branch. Push and workflow-dispatch roles bind
the actual repository, branch, workflow source, triggering SHA and run identity.
Historical PR roles cannot be relabelled as a current V65 hosted run. The
workflow pins Rust 1.95.0 and the HIA compiler source from `hia/toolchain.lock.json`,
prepares the genuine historical checkout and locked registry archives, and
retains failures as well as successful observations.

The checkout keeps complete commit ancestry with the blob:none filter. Its
bootstrap checks out only the preparer and the reviewed V65 authority. Before
the metadata gate, the preparer materializes exact positive sparse paths for
the 841 current inputs and 119 declared reader/preflight support paths, the 780
genuinely present historical inputs, all 69 retained historical Git bindings,
and the two V64 predecessor blobs. The Worker current guard also reads two
exact historical commits: BASE `010f1261d7afa6de31965a71b9ad878f9a0c4060`
(60 blob paths and 25 path trees), and nonancestor DONOR
`41bc9f68e072c5fd1ecb4b5a31c00e1caf5dff23` (21 blob paths and 10 path trees).
The preparer fetches missing reviewed objects in three separate bounded phases:
commit ancestry with `tree:0`, explicit path trees with `tree:0`, and explicit
blob wants with `blob:none`. Mixing those object classes under `tree:0` can
omit requested objects; the control covers this real Git boundary. Unrelated
donor trees and leaves are not requested. Commit ancestry
is preserved, and donor ancestry is never assumed. The exact commit bodies,
path trees, Git modes, blob bytes and all historical object hashes are read back
with lazy fetching disabled. Missing commits, trees and blobs are direct
refusals. A real local partial-clone control exercises a divergent donor,
checks those three missing-object refusals before preparation, and confirms
unselected donor objects remain absent afterward. Git commands clear credential
helpers and HTTP authentication headers and disable prompting.

The support roster includes all three V63 readers frozen by the V64 source
relation and all six retained V48/V62 readers checked by the unchanged V64
reader. A minimal physical-tree control invokes that original reader guard,
then independently removes and mutates each of these nine inputs. This covers
the fresh sparse-checkout failure that a populated working tree can conceal;
the frozen identities and refusal behavior remain unchanged.

It verifies all required blobs locally, including genuine Git modes and the
61 historical absences. A separate step
disables lazy Git fetching and runs the complete 81-input frozen physical
replay and current committed-source admission. The subsequent gate also sets
GIT_NO_LAZY_FETCH=1; missing objects remain failures. The workflow keeps its
45-minute budget, and preparation has a 15-minute bound with bounded source
files and raw command logs. These steps do not execute metadata or transfer a
historical result into current qualification.

For a local committed check, set `HIA_TOOLCHAIN_ROOT` to the pinned compiler
source checkout, make the actual Rust 1.95.0 `cargo` and `rustc` binaries available
on `PATH`, and use independent current and historical checkouts and a populated
Cargo archive cache. The output directory must be fresh and outside both roots:

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -B scripts/ci/run_current_cargo_metadata_v65.py \
  --mode local --head "$V65_HEAD" \
  --root "$V65_ROOT" --historical-root "$V65_HISTORICAL_ROOT" \
  --cargo-home "$V65_CARGO_HOME" --output "$V65_OUTPUT"
```

V65 qualifies this metadata relation. It does not execute native consumers or
fuzz targets, transfer earlier native results, qualify a physical ARM64 runner,
activate production, or claim completion of the whole-chain HIA rewrite. Those
qualification fields remain false in generated and verified records. The
historical V48/V64 consumer and profile namespaces remain separately scoped.
