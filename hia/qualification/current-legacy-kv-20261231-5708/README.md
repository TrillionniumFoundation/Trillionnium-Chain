# Current original legacy KV comparison

The current successor preserves the complete original SQLite read and apply
regions and the original differential method, seeds, controls, native call
counts and deadlines. The 796-byte read region and 1,476-byte apply region
produce the same complete 3,737-byte reference as original commit
`738781c06b435f19267409b39bbda6eefcc90ca3`. The relation verifies both historical
and current complete source inputs.

## Executed result

ROG job `1a2cb7525ba-13a23-30f8` passed 12 tests in 53.484 seconds. Direct and
Selfhost each passed 274 native framing controls and eight real SQLite WAL
transactions, making 30 linked HIA row projections in all. Forward/inverse
commit, staged refusal, rollback and cold reopen retain the common trace
`13c0b4b91b7a99e03970479ce27fe0909eb33c224a1c86d930b2c25998b331c7`.

After the formal runner and partition mapping were integrated, all thirteen
source/route controls passed in 0.335 seconds, including both final integration
checks. Original and current receipts retain their real IDs; missing, duplicate
or unreviewed tests and linked/unknown locks refuse selection.

- [Exact source and execution identities](validation.json)
- [Native run stdout](kv.stdout.raw) and [stderr](kv.stderr.raw)
- [Final source/route stderr](route.stderr.raw)

Full original Node ownership and reorganization lifecycle qualification remain
separate gates. This comparison does not retire a package or activate a chain.
