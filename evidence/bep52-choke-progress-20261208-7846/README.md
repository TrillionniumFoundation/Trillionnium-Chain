# Native BEP52 choke service candidate

Base: a1ec973d8be0927f2ad3ee877074f67cc8e27770 (#1082).
Candidate branch: fix/chain-choke-progress-20261208-7846.
This evidence is a local native TCP/control-flow qualification, not a complete
WAN, source-availability, useful-work or consensus qualification.

The final identical 19-test group gives 17 pass / 2 fail on original production
bytes and 19 pass on the fixed bytes. The failures are an initial choked peer
blocking an already-ready peer, and a choke observed during the last outstanding
piece being assigned an obsolete initial wait after that chunk completes.

Retain the earlier attempted fix: its existing 17 parallel and 7 window tests
passed, but the added metadata-refusal test then exposed an unserviced timer
bug. The final version starts the initial data-phase timer once on first service,
records each actual unchoked-to-choked episode, and changes neither pending
request deadlines nor the caller's global deadline.

Read `../../formal/pon-nakamoto-v1/BEP52_CHOKE_SERVICE_SUBOBLIGATION_V1.md`
for the explicit deterministic local lemma and the remaining delivery premises.

## Original observations retained

- `baseline-native.log`: initial missing sparse fixture compilation failure.
- `baseline-native-v2.log`: original initial-choke counterexample, 0 healthy requests.
- `fixed-parallel-native.log`, `fixed-window-native.log`, `fixed-clippy.log`:
  first candidate's limited passing controls.
- `fixed-fmt-check.log`: missing sparse fuzz support failure.
- `metadata-timer-before-fix.log`: real first-candidate timer regression.
- `choke-episode-before-fix.log`: real late-choke failure.
- `original-production-final-controls.log`: final same-test original comparison.
- `final-parallel-native.log`: final 19 passing controls.
- `final-window-native.log`: 7 passes, one overlaps the parallel group.
- `final-clippy.log`, `final-fmt-check.log`, `final-metadata.log`: final gates.
- Every command has its own `*-receipt.json`; no failed command is relabelled.
- `source-snapshots/` and `final-source-snapshots.json`: exact production/test bytes.

The 19 and 7 counts are overlapping focused groups. This run does not claim the
complete 977-test library suite. Metadata uses the exact locked, offline
26-package workspace; it is not proof of complete build/runtime closure.

The workspace was recovered from an independent filtered clone with read-only
Git object alternates to prior local caches. The initial checkout timed out;
its own stale lock was preserved after the original durable job terminated.
No source in those previous caches was edited. Current-source integrity controls
are recorded separately; frozen V1 inputs and all 13 consensus HOLD fields remain
unchanged.


## Final source gates

The recovered original durable job 1a25399472c-e37d-1a1de completed with exit
code 0. final-current-source.log checks 2668 declared paths, remains HOLD,
and explicitly does not prove complete dependency coverage or transfer any
old native/security qualification. final-source-negative-controls.log
contains 18 passing corruption, stale-pin, scope and false-qualification
controls. Preflight, whitespace and the two new document link sets pass.
All 13 joint-consensus obligations remain open, HOLD_NO_GO, with no lifetime
security bound or production activation asserted.

The exact candidate sources and all failed/intermediate observations are
committed together; the later commit identifier and push/PR receipts are kept
outside this self-referencing evidence tree and in the draft pull request.

Raw process logs retain their exact trailing spaces and final newlines. The
local .gitattributes disables whitespace normalization checks only for these
raw .log evidence files; production source checks remain unchanged.
