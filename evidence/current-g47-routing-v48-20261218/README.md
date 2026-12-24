# Current V48 routing and G47 component observations

The three active current workflow entrances now admit the implemented G47
recovery digests through the same V48 execution scope. The original V45 route
rejected five changed production source identities. Updating the existing
G47 workflow also required preserving its original frozen bytes. V48 keeps all
ten replaced routing files under an exact manifest tied to published commit
`5be21c02d969765a145caaab166ee73652d455fa`.

The 69 production source identities, eight Cargo authorities, four feature axes,
31 complete consumer contexts, 29 historical workflows, 31 original jobs,
27 current native jobs and 25 profile drivers remain unchanged. Both complete
consumer workflows use one coherent `gc48` artifact and join naming scheme.
The G47 producer ABI, signed domains and stored values remain in their original
namespace. See the [current execution contract](../../scripts/ci/README-hia-current-execution-v48.md).

## Source controls

| Actual control group | Passing tests |
| --- | ---: |
| Current/historical routing and original Cargo graph | 264 |
| V48 scope, complete consumers, join and observation | 118 |
| Common profile helper and refusal controls | 22 |
| Total | 404 |

The complete command records and raw stdout/stderr are included. The initial
routing failures from missing shallow-clone history objects are retained under
`v48-routing-01`; exact historical commits and blobs were then materialized and
checked without changing repository source. The initial whitespace observation
incorrectly interpreted `git diff --no-index` status 1 as a whitespace failure;
its corrected observation is retained separately without a source change.

## Actual component execution and artifact readback

The new helper freshly executes Direct and pinned Selfhost components. Each
backend performs 17,340 readback calls, 11,575 checkpoint calls and 1,961 G47
digest calls, totaling 61,752 actual native calls. The complete G47 case streams
are checked against the independent hashlib reference. The full qualifier
records have their exact identities in `native-component-summary.json`.

It then reads four common archive roles in two actual Cargo output directories
per backend: 16 archive rows, including eight G47 rows with 64 data-refusal
controls. All 364 preexisting Cargo artifact identities remain unchanged. The
producer/archive smoke captures 5,698 materialized sources and verifies the
112 required source inputs; the five new helper/runner/scope identities also
have a separately recorded control interval. This is a component and archive
observation, not the complete current-CI source capture or a new Rust build.

A separate readback checks the exact previously executed Direct/Selfhost M12
and provider ELFs, verifies their original build and desktop execution hashes,
and exercises 24 additional linked-image refusal controls. The 18 actual reader
sources remain identical. No Node ELF is substituted or inferred.

The first component smoke omitted `.hepta.inc` and the required M12 source from
its local input snapshot; the original source gate refused it. That failure is
preserved in `initial-smoke-source-refusal.json`. The next fresh observation
supplies the real missing inputs and passes without changing the gate.

These records do not qualify fresh complete Node, retained-profile or all
31-context execution. No Rust package is retired and no production activation
is granted. Complete original native consumer evidence from the preceding
increment remains in the [V47 observations](../generation-recovery-digests-v47-20261218/README.md).
