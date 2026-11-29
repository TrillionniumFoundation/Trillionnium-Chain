# Root dependency inventory after the existing PFT exports

This continues the separate hash-use source-binding repair on the exact
selected-readout tree `27cd5cac1c2757d99fe2dbe3358d02d836e36419`.
The original hosted repository-truth job `140963870759` and the local baseline
both failed the same root source check. The library had already added the four
PFT module declarations, while the root inventory still named its predecessor.

Removing exactly that 447-byte declaration block recovers the old library
byte-for-byte. The other 45 declared root sources match, and the entire root
manifest is deeply equal after excluding that one source hash. The six roles,
18 hash uses, operational limits, unknown bounds and qualification flags are
unchanged. The composition changes only its root-manifest input identity. Its
66-source union and original historical manifests retain their meanings.

## Original controls and results

| Control | Before this root repair | After |
| --- | --- | --- |
| Root dependency reader | 51 methods; 4 failures, 1 error | 51 passed |
| Lifetime composition | 60 methods; 1 failure, 2 errors | 60 passed |
| Hash-use contract, with preceding repair | 33 methods | 33 passed |
| Current corpus map | 18 methods | 18 passed |
| CPQ current gate | 8 methods | 8 passed |

The 51 root methods retain every historical snapshot digest and original
refusal assertion. A first repair run exposed two stale fixture expectations;
that failed run is retained. The current expected snapshot was updated, the
historical reconstruction now explicitly restores the pre-PFT library pin,
and the immediately preceding library pin was added to the rejected inputs.
No test method, threshold or assertion was removed or relaxed. The other four
suites were unchanged. Together these are 170 distinct test methods, not a
count of repeated executions.

The complete original current-corpus reader checked 2,642 declared paths and
returned HOLD with the original false/null qualification fields. The original
root and composition CLI readers also returned HOLD. Project preflight,
native inventory, Python parsing and the diff whitespace check passed.
No Rust code, Cargo graph, workflow, service window or activation changed.

## Retained observations

`RAW_OBSERVATIONS.json.zlib.b64` is a base64-encoded zlib stream containing a
JSON object. Every record contains a name, byte length, SHA-256 and original
base64 bytes. `OBSERVATION_INDEX.json` independently lists those identities
and both the compressed-envelope and decoded-JSON hashes. It preserves the
baseline failures, intermediate failure, final commands and the complete
original hosted failure log. The sparse checkout restoration copied 1,179
missing original files only after comparing each to its declared Git blob;
it changed no fixture or source identity.

`SOURCE_REVIEW.json` records the exact source and manifest identities.
`INDEPENDENT_REVIEW.json` records a second reader's independent byte and
semantic checks, including reconstruction of the original historical digest.

The separate four-second pressure confirmation target still fails in the
original hosted run. This repair provides no whole-chain PQ proof, original
Hepta FinalUse, useful-learning reward, real-user transfer or model efficacy
claim. All prior failure observations remain available.
