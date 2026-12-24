# Ordinary Node actual-successor dual publication rebind

This version does not replace or edit the frozen incoming808 projection or the
existing publication installer. It uses their exact validators, checks the
historical projection on a separate complete checkout at the actual successor
parent `4e6de45cde63be5df266388683c2470d046eb5bd`, and runs both retained static
builders against the **actual changed candidate checkout**, never the
historical bytes.

Both checkouts must be distinct, canonical and at that parent. Before any
builder runs, the producer validates the six prior publication hashes and Git
blobs, the complete 2,466-entry historical source binding and the frozen
projection. Candidate changes require an external, independently reviewed JSON
file and its explicit SHA256. It contains exactly:

```json
{
  "schema": "trnm.node-initialization.successor-review.v1",
  "base_commit": "4e6de45cde63be5df266388683c2470d046eb5bd",
  "modified": {
    "config/hia-migration-additions-v2.json": {
      "before": {"bytes": 242416, "sha256": "9dffbd6b121b78090e9c71010ca1877f82c796ade8c24d0ec8efc7d583c57ef7"},
      "after": {"bytes": 0, "sha256": "REPLACE_WITH_REVIEWED_ACTUAL_SHA256"}
    }
  },
  "added": {
    "hia/platform/node_initialization_successor_v1/rebind.py": {
      "bytes": 0, "sha256": "REPLACE_WITH_REVIEWED_ACTUAL_SHA256"
    }
  }
}
```

The after/added identities are placeholders in this example, not approval.
Specify actual measured lengths and SHA256 and explicitly include any new
standalone HIA files to bind in the full caller map. Existing bound files may
only be modified within the reviewed non-machine config, HIA tooling/tests and CI script/workflow
namespaces, plus the explicit development plan; frozen base registry and toolchain are excluded. The migration additions registry must preserve every previous entry and
non-foundation field and append independent unqualified foundations. Added
caller paths must be new Git paths under `hia/` or the reviewed non-machine tooling/config namespaces. A reviewed modification outside the old caller map is explicitly newly bound, only after its exact before bytes and Git mode are independently read from the actual parent. It cannot be represented as part of the earlier publication. Any other drift in the actual full bound source census or its physical modes causes failure. This is not an
authority to change unrelated files outside that census.

Use the verified pinned toolchain and Linux x86-64 Selfhost compiler; the
compiler size and SHA256 are enforced. Binutils `ar`, `as`, `nm`, `objcopy` and
Python 3 must be available. For actual candidate preparation:

```sh
export PYTHONDONTWRITEBYTECODE=1
export HIA_TOOLCHAIN_ROOT=/absolute/pinned/Hepta
export HIA_NATIVE_COMPILER=/absolute/native-compiler.elf
export HIA_NATIVE_COMPILER_SHA256=87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54
python3 -B -m hia.platform.node_initialization_successor_v1.rebind \
  --root /absolute/current-candidate \
  --history-root /absolute/immutable-actual-parent \
  --output-dir /absolute/fresh-external-output \
  --compiler "$HIA_NATIVE_COMPILER" \
  --reviewed-delta /absolute/reviewed-delta.json \
  --reviewed-delta-sha256 REVIEWED_DELTA_SHA256
```

Use a new output directory for every attempt, preserving failure receipts.
After reviewing the source-only prepared result, an identical invocation with
a new output directory and `--install` performs a fresh actual build and stages
all six outputs before replacing each file. The original nine-member
initialization archive and independent two-member directory archive must remain
byte-identical. Actual emitted objects, original objects and receipts are
validated, including semantic receipt fields; only the output pathname may
legitimately differ. Both new manifests contain the same complete actual source
map. No archive or receipt is merely assigned a new hash.

Installation is distinct from runtime qualification. No native entry, Node,
Cargo or production behavior is exercised by this producer. It does not make
a current Node qualification receipt or close any whole-chain, retirement or
production gate.
