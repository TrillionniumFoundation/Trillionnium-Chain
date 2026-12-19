# V18 owned Witness and SQLite readback

Fresh attempt03 passed the complete normal-domain gate: actual job
1a27b5c8876-10ced-1e755, unittest 122.380s, directory
/var/tmp/c010-v18-remote03-attempt03. Its verbatim runtime report is 6, 521, 525B,
SHA256 f12cb48942bb335ced6cd89d731e6cd5cf5cb569ad247a855e112179461274e9.

The tested producer was genuine 44741f8fbd3315f1a2abdc567d715149cbdac898,
tree a09c067f232d65725f62540f9a27dfdb67ad3504, plus an explicit V17/V18 overlay.
The separate original source was clean genuine 447. The later publication parent
is e352c90fd737a5655da617579fa1f68e58d583cb/tree 44fe9135f31cfe8afdb74c36bdd30b7a5443fa93.
The 23 revision05 production files are preserved exactly. All 2,055 captured runtime
inputs are compared during integration; only two shared registrations may differ.
The runtime is not relabelled as an exact execution of the publication parent.

## Actual observations

Both fresh images executed 14 readbacks, 20 Current, 6 matching CAS retries,
56 readback HIA calls, 228 Witness HIA calls, 52 same-image native crypto effects,
150 physical callbacks (98 clock), 4 owner/context closes, and 78 real service
exchanges. The comparison ran 7 original public readbacks, 12 original Current and
6 original advance calls. There were 3 actual cold reopens. Selfhost image:
3,763,576B/SHA256 6bcf74e1982ab106a677814040bfd763d1152bf2784c398fa7b0598254a748a3;
direct: 3,804, 632B/SHA256 d92bc81ab0698a9868d29b2742a2a5ddb71a145989387f9bd5b8a7a978f234f6.

All seven original cases (prepared, repeat, append, cancel, cold, unknown,
known_after_unknown) and fourteen explicit V14 backend/case identities are mapped
individually. Matching pairs append / cancel / prestop occur before service stop;
cold calls are Current. Each native pair precedes its own original comparison;
both native readback scenarios precede the unchanged original readback oracle.
All four physical destructors reentered read, request, both getters, and close:
each returned busy 107 with caller guards unchanged. Native PQ owns sign,
selfverify, and reply verification; only time, entropy, transport are callbacks.
All 15 HIA objects and 3 SQLite objects were read back from the actual linked images.

## Preserved failures

Attempt01 (job 1a27b49eeee-10ced-1e690) failed the new observer's invalid cold
historical-CAS assumption. Original open_existing clears retry_from and refuses
that retry. Native audit 114 and physical PQ_WITNESS_EOF are retained; the old
observer did not save its public return before asserting, so no independent public
code 114 is claimed. The successful third pair moved to the still-live warm owner,
and public outcomes are now saved before assertions. Original/native code,
deadlines, and seven readback identities did not change.

Attempt02 (job 1a27b568738-10ced-1e71e) completed the corrected selfhost scenario but
failed the new checker that conflated GRB8 publication and WitnessPoint. The fix
uses unchanged wire.publication on actual closed SQLite snapshots, while native
audits/signed frames independently verify Witness continuity. An offline retained
replay made zero fresh calls and was not a fullgate. Attempt03 then rebuilt and
executed both new images in full. The earlier busy-order carrier correction is
also retained: read/request test outer busy before cleared child pointers.

## Evidence

retained-runs.tar.xz contains every file of all three attempt trees, source and
correction receipts, and all 23 source files, with ordinary regular members and no
omitted duplicate payloads or links. Every member has byte/SHA256/mode metadata,
full readback verification, and complete input-interval recheck. Runtime-result,
authoritative runtime-status,attempt-history,exact production-source manifest and
archive,integration-source-binding,and post-gate-plan-update are separately
indexed by files.json. Retention runs no native calls. All prior plan bytes remain
an exact suffix; only its current corpus pin changes.

## Remaining scope

Complete constructor/error reclamation,inherited/late-receipt/error parity,new
successor creation,V12 owned SQLite prepare/mutation,original Node mutation and
database creation retirement,current default activation,and independent production
authority administration remain separate. Original cold-reopen protocol refuses
historical CAS retry; acceptance is not a future goal. Production authority pins,
whole-chain completion,and full retirement remain false.
