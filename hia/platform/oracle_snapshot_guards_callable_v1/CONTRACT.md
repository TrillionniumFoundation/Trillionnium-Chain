# Oracle snapshot scalar guards, v1

The Linux x86-64 System V entry `trnm_oracle_snapshot_guards_v1` accepts four unsigned 64-bit words: operation, a, b and c. It returns one unsigned 64-bit status. The entry has no pointers, imports, allocation, callbacks or retained state.

| Operation | a | b | c | Ordered result |
| --- | --- | --- | --- | --- |
| 0: window | window start, u64 | window end, u64 | snapshot timestamp, u64 | 1 if end precedes start; otherwise 2 if timestamp precedes end; otherwise 0 |
| 1: freshness | snapshot timestamp, u64 | current timestamp, u64 | maximum staleness, u64 | 3 for a future timestamp; otherwise 4 if age exceeds maximum staleness; otherwise 0 |
| 2: sample count | sample count, u32 | source count, u32 | reserved zero | 5 for zero samples; otherwise 6 if samples are fewer than sources; otherwise 0 |
| 3: quorum | minimum sources, u32 | actual source count, full u64 | sample count, u32 | 7 if sources or samples are below the minimum; otherwise 0 |
| 4: update rate | sample count, u32 | maximum update rate, u32 | reserved zero | 8 if samples exceed the maximum; otherwise 0 |

Unknown operations, nonzero reserved words and words outside a declared u32 field return 100 before the corresponding business checks. Every bit of each u64 field participates in its comparison. Freshness subtracts only after rejecting a future timestamp, so its unsigned subtraction cannot wrap. Equality at window, freshness, sample, quorum and update-rate boundaries preserves the original Rust behavior.

The quorum source-count word preserves the original usize comparison on the selected 64-bit target. Its error payload retains the original conversion to u32. Sample-count validation separately preserves the original caller's u32 source-count argument. These are distinct contracts.

Ordinary selection must retain the complete original Oracle validation method and helpers, including their error order, as the unselected reference. The selected method calls these scalar guards at the original window, freshness, sample-count, quorum and update-rate positions. Canonical IDs, source ordering, hash computation and validation, deviation arithmetic, serialization and settlement authority retain their existing owners.

A successful native object build qualifies emission only. Ordinary Cargo qualification must independently verify all existing Oracle tests, typed errors, explicit feature/profile selection, source-bound archive loading, complete native code in the actual executables, and unchanged source intervals.
