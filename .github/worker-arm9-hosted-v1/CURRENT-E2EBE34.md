# Additional current-source ARM nine route

This route binds a new execution to source checkpoint
`e2ebe34db54ca9a545afcb2cd71c987d3854073d`, tree
`c1f3edfc1340c14316b16169c4f72215e1101122`. The workflow control commit is
recorded separately as `workflow_sha`; it is not the source checkpoint.

The existing `route-config.json`, `source-admission-bac9d.json.gz`, recovery
bundle and original hosted workflow retain their existing bac9d4b source
checkpoint. Historical runs against that checkpoint do not qualify e2ebe34.

## Source preparation

`route-current-e2ebe34.json` pins a distinct source admission and recovery
bundle. Its image, compiler, Rust archives and fixture fields must exactly
equal the original route. Only the six source/checkpoint/admission/recovery
fields may differ. The host accepts a bounded regular sibling configuration
and records the exact selected configuration identity.

The new admission preserves all 107,520 predecessor required Git objects,
with unchanged object identity, type and size, and adds 90 published objects
from the actual e2ebe34 ancestry. It keeps the same 16,234 physical source
paths. Their Git blobs and modes are taken from e2ebe34, including all 36
published Worker binding files and the two other modified materialized
files. Every one of the 1,794 ARM and 1,804 x64 bound input identities was
compared with its predecessor; both domains are unchanged.

The recovery bundle contains the same single reviewed 3,777-byte chain
documentation blob as the predecessor bundle. Its checkpoint, tree and
compressed admission identities are rebound to this admission. Whole-bundle
validation, frozen required-object membership, content identity, real Git
object writes and byte-for-byte readback remain mandatory.

`current-source-preparation-result-e2ebe34.json` records two actual fresh
preparations and an actual portable source capsule verification. The object
source was a retained local cache plus published current objects. The
successful attempt reused the current-object cache populated by its earlier
public fetch; its per-attempt fetched-object count is therefore zero. This
is source-preparation evidence, not public-only recovery or native execution
evidence. The resulting transport object database has no alternates.

The private 827,079,922-byte source capsule remains on the preparation host
and is not committed. Hosted execution prepares its own capsule from the
pinned admission and public origin, with only the explicitly reviewed blob
supplement.

## Native execution and evidence

`hia-worker-arm9-current-hosted-qualification-v1.yml` runs the shared helper
with `--route-config route-current-e2ebe34.json` on actual hosted
Linux/aarch64. It retains the same original extractor function bodies,
original ARM driver bytes, nine producers, 22 commands, command arguments,
inner timeouts, two workers, toolchain and fixtures.

The resource gates also remain unchanged: 6 GiB container memory, 6 GiB
container swap allowance, a 3 GiB source/output tmpfs, the original
840,548,352-byte complete-output reservation and the existing retained-view
and metadata reservations. The prepared current capsule leaves 802,783,232
bytes after those original tmpfs reservations; the original extractor
rechecks actual space on the native runner.

Success still requires all nine actual producers, exactly 30 installed
outputs, unchanged physical inputs outside those outputs, the original
current reader, complete evidence sealing and owned-scope cleanup. Source
preparation or passing helper tests cannot satisfy this requirement.
Until that workflow's native result and complete seal both pass, this route
remains pending native qualification.

For Node integration, the 30 outputs must come from that successful current
run and then pass the existing ARM current reader against the installed
source. Old ARM outputs with missing current-registry additions remain
rejected by the original reader.
