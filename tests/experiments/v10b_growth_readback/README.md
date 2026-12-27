# Replay every state of the signed growth run in both directions

The two [complete metered exports](../v10b_growth_metering/README.md) agreed on database bytes, manifest, active materialization, retained snapshots and per-height statistics. This adds a second check to the original GSC2 reader, which independently verified the current complete state root.

* [walk.py](walk.py) starts at the four-account genesis snapshot, checks each stored parent and packet length, then verifies each prior image before applying its update. The 257 transitions have 67,309 rows. The new accounts each have unit balance and zero nonce. The four original senders' total nonce grows to 65,533.
* At every height the traversal checks account and working-set counts, issuance, reward maturity and balances. It compares all 65 available snapshots at genesis and heights 194 through 257, covering 3,696,194 key comparisons in the forward pass. It also checks the terminal 65,562 active keys separately.
* It then reverses the changes, checking every subsequent image and comparing per-height totals to the forward record. There are 3,630,632 comparisons against retained snapshots on the return to genesis. The difference between the two snapshot totals is exactly the terminal state size.

The reader checks recorded transitions, without recreating the original signatures, network traffic, consensus decisions or a physical power interruption. The database and the retained snapshots come from the same implementation. Matching a snapshot is an internal consistency check, with no independent guarantee of the meaning of every state field.

## Why the first disk read stopped

The first strict walk on the disk directory stopped because it requires a database with no SQLite companion files. The preceding current-root check can leave SQLite shared-memory and zero-length WAL files. A separate copy preflight also stopped on a regular empty owner.lock, which was absent from its original file list. Both stops are preserved in [reader_inputs.json](reader_inputs.json).

[closed_copy.py](closed_copy.py) is for an already stopped test service with the exact export recorded by the current-root reader. Both source directories contained a 439,197,696-byte database, a 32,768-byte shared-memory index, a zero-byte WAL and an empty owner.lock. The script requires the recorded complete database and manifest digests, regular files, known names and no transaction bytes in the WAL. It copies only the byte-identical database and manifest to a temporary directory, invokes the unchanged strict reader there and rechecks the originals. The database matches the one already examined by the first-party reader. The procedure must not be used to snapshot active writers.

## Reproduction

Run `python3 -B test_walk.py` here to check the two portable records, current-root identities, complete per-height accounting and a small forward and reverse example. The large raw databases stay outside this package. With the original closed exports, rerun `python3 -B closed_copy.py disk /path/to/snapshot` and the corresponding tmpfs command. Compare the result field with [disk.json](disk.json) or [tmpfs.json](tmpfs.json). For an original clean snapshot with no SQLite companion files the stricter direct command is `python3 -B walk.py /path/to/snapshot`. Provide enough temporary space for an additional complete copy.
