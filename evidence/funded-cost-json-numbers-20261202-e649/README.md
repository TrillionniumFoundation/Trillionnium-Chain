# Funded owned-cost JSON number regression

Parent: ad2732aac49280915bf4745cf0b392c1682d77a6. This repairs the bounded Rust reader used by the controlled development consumer before native cost recording. It does not change a signed domain, native monetary rule, evaluation permission or physical execution claim.

## Failure and repair

The original custom deserialize_any visitor treated serde_json's arbitrary_precision number transport as an ordinary map. A workspace dependency enables that feature. A retained reproduction using the original parser accepts a nested 1e999 as a private-number-marker object, and the exact original full-workspace CI failed the existing strict JSON test. This was not an invalid test expectation.

The reader now frames objects and arrays from original JSON bytes and parses numeric tokens directly as serde_json::Number. It checks finite binary64 representability while preserving integer versus floating-point spelling. A literal object using serde_json's private marker remains an object. The signed -0 token is explicitly kept non-unsigned under both feature configurations. Duplicate decoded keys, invalid grammar, JSON whitespace, nesting and collection limits remain bounded and fail closed. Original raw policy bytes still supply their existing digest; they are not reconstructed by floating-point formatting.

## Executed checks

The seven funded-cost controls pass with arbitrary_precision enabled and disabled. The complete native_task_operation_v2 target passes with 17 tests and 8 pre-existing live-input tests ignored. Those retained payment tests reopen the original native stores and exercise the development ledger; they do not run the eight live Hepta tests. Strict Clippy on the same target, workspace formatting, locked offline metadata for all 26 workspace packages and git diff --check pass. The Cargo lockfile is unchanged.

The logs preserve the original overflow failure, the added negative-zero regression failure and the missing-fixture first full-target attempt. RESULT.json records source hashes, toolchain, exact job identities and the remaining untested scope. The first sqlite build also encountered an operator /tmp quota; successful runs use a private TMPDIR with the unchanged Cargo test/dev profiles.

No result here authenticates teacher trajectories, original compute, usefulness, independent users, reward eligibility, consensus work or production activation. Full-workspace CI remains an external gate on the eventual integration commit.

The original current-source metadata suite passes 18 controls, the raw Git source-integrity suite passes all 43 controls, the generated native source inventory is unchanged and valid, and the newly added plan link resolves. The source-integrity suite initially lacked its original formal bounded-process helper in sparse checkout; both import failures are retained separately from the successful exact-source invocation.

Each raw log is preserved losslessly as a UTF-8 JSON record, including its original trailing newlines, byte count and SHA-256. This retains exact failed and successful output without treating raw log whitespace as source formatting.

## Hosted collector roster correction

The published JSON repair (4681cbe143f8d72b29246898c6928e3f3d1c115b, tree 7f854d32084fa92347cffac3fe2a43c17be9ace7) reached the original funded namespace and native evaluation workflow. Run 46798941163, job 143180241721, failed because run_original_native.py still required exactly four funded-cost controls after this repair added three. The hosted binary actually passed all seven controls. The paid native operation and all three original live-input refusal cases also passed, and the paid readback returned zero. The original result nevertheless remains a failed result with all_cases_passed=false.

The collector now requires exactly seven tests and seven passes with zero failures. The return-code gate, all four original live-input cases, native receipt checks, time budgets and qualification flags are unchanged. The retained hosted ZIP was downloaded and its SHA-256 verified before reading the original stdout and result. ci-native-roster-failure.json preserves those exact members and their digests. Evaluating the old and corrected source expressions against the hosted stdout demonstrates the count mismatch; nonzero exit, a failed test, four tests and eight tests still refuse under the corrected expression. This is a readback of the retained failed run, not a fresh native execution or a claim that its GitHub conclusion changed.

This follow-up changes no scientific acceptance threshold, consensus rule, reward eligibility or source-map pin. Full-workspace and newly published hosted checks remain separate gates.
