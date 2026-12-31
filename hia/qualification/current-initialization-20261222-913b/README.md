# Current ordinary initialization and journal admission

This increment integrates the ordinary HIA initialization, cleanup, marker, path, guard and schema owners with directory synchronization and the current Worker profiles. The retained journal repair synchronizes temporary state outside the snapshot lock, then reacquires the same lock inode and compares complete observed bytes and file identity before publishing. Its cumulative 500 ms contention budget and per-call directory synchronization remain in force. The journal repair is an explicit functional change.

## Current source and actual verification

The [EOF source transition](eof-source-transition.json) starts from the [previous qualified capture](pre-eof-qualified-capture.json). It records four fixture or test files whose extra final LF bytes were removed, the necessary exact source-reference updates, complete byte inverses and the unchanged remainder of the source domain. This source admission does not itself qualify a product. The [previous publication refusal](pre-eof-failed-publication.json) preserves the original staged whitespace failure; its successful product reports are retained without relabeling.

- Native: all six original steps execute in this generation with their complete source and artifact checks.
- Node: 44 original commands, 6 actual Cargo executables, 8 CLI invocations and 5 original tests per profile.
- Worker: 9 configurations, 27 complete suites, 36 actual executables and 3989 passed Rust tests.
- Qualified source files: 3923.

The [Node report](node-qualification.json), [Worker report](worker-qualification.json), [source manifest](source-manifest.json), [native sequence](native-sequence.json) and [current capture](qualified-capture.json) bind the actual new generation and its original launch, runtime, source and artifact records. The [journal transition](journal-source-transition.json), [parent-admission transition](parent-admission-source-transition.json), [earlier partial native observation](native-partial-write-observation.json) and [historical validation](pre-journal-historical-live-validation.json) retain their original identities and actual success, failure, cancellation or diagnostic scope.

## Archive representation and publication

The [historical ingress stdout](history-worker-ingress-original-stdout.json) is an explicitly marked lossless JSON archive. Its pinned raw reference, complete lowercase hex and strict UTF-8 text must recover every original byte. The retained history document and original raw log are unchanged. The capture records the original-to-archive mapping and complete inverse proof. Other archived documents retain their exact recorded bytes.

The [original formatting stderr](history-worker-format-original-stderr.raw) preserves all 1,296 bytes of the failed Rust formatting command (SHA-256 `2cba2a1c53e08ff46c56760e02b59c52a20fa7681a4261fa831ab99d2c56ea29`). Its original archive path was `history-worker-format-original-stderr.json`, although the recorded content is raw compiler diagnostics. The current archive uses the `.raw` suffix to represent that content accurately. The [original command record](history-worker-format-original-command.json), its failure status and every diagnostic byte remain unchanged. This filename correction is not a new formatting or native qualification.

Publication uses a fresh private checkout and index. Qualified source bytes, physical modes and Git blobs must match the current capture; each archived document must match its captured document reference. Original project preflight, staged whitespace checks, original hooks, exact committed Markdown links and bundle verification remain enabled. The ProfHepta identity and normal fast-forward parent relationship remain unchanged.

Nine global completion gates remain open and no package is retired. Whole Node, whole Worker and whole-chain HIA completion, production activation and full SQLite I/O qualification remain separate milestones.
