# Bootstrap dependency admission continuation

Base: `56eb81595334cead1980e5efc7a1370cd2175728`, 2026-12-28 America/New_York.

The committed serde157 helpers had replaced the original inline dependency checks. The repair inverses only that finite change, checks the original byte counts and SHA-256, and binds both the current physical helper and its dependency gate. The original expected hashes and all 30 test methods remain present.

The [complete suite](bootstrap-30-tests.stderr.txt) passed 30/30 in 110.532 seconds after hydrating the exact missing historical Git baseline. The [repaired method under optimized Python](bootstrap-optimized.stderr.txt) also passed. Negative controls reject deleted/duplicated imports and calls, removed locked admission, unrelated bytes, absent bindings and a modified gate paired with a self-consistent fake source map.

Earlier sparse-checkout failures remain recorded in the working evidence. No production helper, original oracle or native implementation changed. Whole-chain qualification and package retirement remain open.
