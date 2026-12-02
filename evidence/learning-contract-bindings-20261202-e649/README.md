# Bind learning readback to the original funded contract terms

This candidate follows local commit 442a28945daca2083a9a2b39185906192c4505ee, whose content continues the #1054 integration head ad2732aac49280915bf4745cf0b392c1682d77a6. It fixes an application relation in the existing read-only business reader. Native payment rules, signed domains, stored schemas, model scoring and reward economics are unchanged.

## Concrete counterexample

The original reader checked the opaque funded request and result digests but did not compare the contract's model, input and evaluation_protocol against the original learning request. A contract can be internally valid while those separate application fields identify unrelated inputs.

The before run creates three actual, separately signed development contracts, changing one of those fields per case. Each executes the native reserve, delivery and arbitrator-payment path, closes its original journal and node, and reopens the authenticated backend. Each reports settled with 2,000 development units credited. The original business reader then returns success for every mismatched contract. Consequently the three new Rust regression tests fail, as intended. This is distinct from the separately retained synthetic JSON counterexample.

The original signed reservation, delivery and arbitration bytes and the reopened native report are retained in each before/after case JSON. The lossless log record preserves the original run output. The test-only patch applies to the parent reader so the before failure can be reproduced before applying the production fix.

## Repair and executed checks

The production reader now compares the funded model with the original incumbent bundle, the funded input with the completed source-task receipt, and the funded evaluation protocol with that request's original protocol. The funded model names the incumbent reserved before training; a post-training selected candidate cannot be substituted for it. Output binding continues to cover the actual selection or retained NoUpdate bundle.

After the repair the same three Rust methods cover Selection and NoUpdate, producing six genuinely signed mismatched contracts. All six are refused with BUSINESS_FUNDED_CONTRACT_TERMS after the native payment has independently reopened. The two ordinary archived-learning development payments also join successfully with their correct original terms. Every accepted review still exports DENY_ALL, no authenticated mapping and no FinalUse or settlement authority.

Observed checks: 28 business tests, 29 standalone economics tests, 17 legacy/HEPLCP03 interoperability tests and all 21 original merged CI-contract tests pass. The complete native_task_operation_v2 target passes 20 tests with the eight original live-input tests ignored. Strict target Clippy and workspace formatting pass. The CI business collector retains its exact method-count check and now expects the two added methods, 28 total.

The first interoperability attempt lacked an original archived next-use report because the checkout was sparse; its failed log is retained. Exact parent evidence was hydrated and the unchanged original suite passed.

## Limits

The original Hepta learning artifacts are replayed; no fresh teacher or Cell training is claimed by these tests. These are local development-ledger fees signed by controlled test keys, not independent external customer revenue. The generic native contract remains payable according to its own original signed terms. This reader only refuses to associate a mismatched payment with the learning operation. Neither the fix nor its tests authenticate teacher ownership, independent users, physical compute, complete costs, useful improvement, Cold/Adopt/FinalUse or proof-of-useful-work consensus.

RESULT.json records all source and log hashes, job identities and remaining scope. Raw logs are stored losslessly as UTF-8 JSON records, preserving their exact bytes and trailing newlines.

The unchanged current-source metadata suite passes all 18 negative controls, the embedded native source inventory remains valid, and the appended plan link resolves to this evidence.
