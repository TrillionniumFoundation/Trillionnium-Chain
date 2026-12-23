# Dedicated checkout recovery

The final read-only verification passed on the dedicated desktop checkout `/home/qian-qi/chain-audit-0fcd639f67e3-20261223` at parent `8089632b9307882fdade69e20d951bcdcf6d3d15`.

Initial inventory found 8,611 tracked deletions, two expected modified source files, an empty staged diff, and 7,744 unique missing blobs. Every deleted index entry matched HEAD. With lazy fetch disabled, all 7,744 blobs were absent. The protected store and account-query test sources matched the previously tested candidate identities.

The existing canonical GitHub origin and active `ProfHepta` account were checked. Only this dedicated clone received `remote.origin.promisor=true` and `remote.origin.partialclonefilter=blob:none`. The exact missing object IDs were fetched without tags, ref destinations or FETCH_HEAD writes. Remote URLs and TLS settings were not changed. `git restore --source=HEAD --worktree` received only the recorded deleted paths through a literal, NUL-delimited pathspec.

Final verification independently checked the raw HEAD blob and executable/symlink mode of all 8,611 restored paths, totaling 239,870,311 bytes. No requested blob remained missing. The real worktree had only the original two modified sources; their complete identities were unchanged. HEAD, branch, index entries, index flags, and staged contents were unchanged. Project preflight passed. No native build, research test, cryptographic investigation, staging operation, commit or push was performed.

## Index metadata observations

Git restore and default Git diff may refresh cached filesystem stat metadata even when content entries do not change. Strict raw-index checks detected that normal refresh and preserved the refusal logs. Restoring the exact original index and disabling automatic refresh leaves stat-only names in name-status output, so that output alone cannot identify true content differences.

The final read-only check therefore copied the byte-identical real index into a private evidence file and ran the default Git diff against the actual current worktree with that private index. It separately confirmed that the private and real index content entries and flags were identical, and independently verified every restored file against HEAD. Only the private stat cache could refresh during this check. The real index remained byte-for-byte identical to the pre-recovery original: 8,653,952 bytes, SHA-256 `70d7485b05712814d32701052ced1c3d64c2a81885723ced4912f1cb4e95f45b`.

Ordinary later Git commands may refresh that stat cache again; that is separate from staging content. The receipt describes the state at the final verification, before the parent agent's subsequent source synchronization.

## Evidence

- `before.json`: initial inventory and protected source identities.
- `result.json`: final passing result and exact remaining diff.
- `runtime_receipt.json`: successful inventory/final runtime terminal states, intermediate strict-check refusals, and original stdout/stderr.
- The five Python files retain the actual scoped command scripts, including the intermediate checks, for review.

The full NUL-delimited deletion list, original and refreshed index copies, object inventories, complete restored-file verification manifest, preflight logs and exact command receipts are retained on desktop at `/home/qian-qi/chain-audit-0fcd639f67e3-worktree-recovery-20261223`. Final verification job: `1a2a2aafb72-d253-1299e`, succeeded with exit code 0 and complete, durable output.
