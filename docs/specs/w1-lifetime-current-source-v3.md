# W1 lifetime current-source observation V3

V3 observes twenty exact8339 inputs: eighteen unchanged and two explicit Cargo changes. V1/V2 readers, V2 contract and original fourteen-test source remain frozen. The historical survey also pins ml-dsa 0.1.1; V3 explicitly changes only that AST comparison to 0.1.3, verifies the reverse AST equals the original, and leaves historical functions/globals untouched. Other source anchors, arithmetic, counterexamples and unknowns survive.

The new contract fixes Git OIDs, lengths and SHA256 values. Regular bounded reads reject aliases/symlinks; selected source and metadata are checked before/after. The CLI requires actual --expected-source, verifies HEAD, Git root, regular committed leaves, worktree bytes and its execution path, then repeats checks. This observes an interval, not an atomic lock. Pure reports explicitly lack Git verification.

All fourteen original case names map to V3 semantics; five added controls cover V2 refusal, sole AST transition, wrong HEAD, orchestration drift and external execution. Temporary Git fixtures are metadata controls, not project CI evidence. All PoN/QROM/native/PQ/production qualifications remain false or unknown.

## Integration decisions

An independent current V3 lifetime owner must execute the complete nineteen controls plus CLI at both actual PR head and prospective merge, with full-source before/after recorder and raw failures. Alternatively, a new current closure collector must preserve and execute the other six original suites and review all old roster consumers. This candidate does not alter the old workflow or claim its failure is fixed.

Bind new reader/test/profile paths into the final source map, inventory, triggers and fresh receipts. Historical assertions and paths stay intact. Later selected-source changes require another explicit transition. No native result or old provider qualification transfers.

Commands for the final committed owner:

    python3 -m unittest discover -s scripts/ci -p test_w1_lifetime_current_observation_v3.py -v
    python3 scripts/w1_lifetime_current_observation_v3.py --root "$PWD" --expected-source "$SOURCE_COMMIT"

SOURCE_COMMIT means actual checked-out source, including merge identity. Current project Git gate and Hosted execution remain pending; candidate finite results have narrower scope.
