# Fixed SmolLM full-pilot result under the isolated dependency successor

The original twelve-phase pilot completed in one actual run with exit 0. Its ledger ended as `complete-unqualified`, with one spent attempt. The retained original 42 compatibility tests still have **41 PASS and 1 FAIL** after the reviewed default-RoPE adapter. The default production profile was not migrated.

The strongest-control gain was **0/1**. Candidate LoRA, the fresh LoRA control and full tuning each scored 1/2 on both partitions; the unchanged backbone and randomized LoRA scored 0. In all eight calibration/evaluation requests, each of the three trained participants produced the exact decoded byte string `yes`. Thus this fixture did not establish conditional task competence or improvement over the trained controls.

## Inputs and execution boundary

Application sources are pinned to commit `81ebfd0edda1668a5bf80860e650b15ac3c1f05f`. The forty-file projection has one reviewed application change: normalization of complete, unscaled default RoPE configuration representations in `architecture()`. Its runtime SHA256 is `1d8fdec7b917885f56bae8178789a7feeab24525f040951f47b13167b3b34794`; the source-manifest SHA256 is `a89c082c4cc0455c084efc16f2d17cb854d8dcb6819358985e2729a7dda65111`.

The actual isolated environment used Python 3.12.3, Torch 2.13.0+cpu, Transformers 5.17.0 and PEFT 0.19.1, from the retained hash closure. The installed lock SHA256 is `3075a2399629b935016c167d840cd2d68ebd6616375e58814a030723c8c93334`. The full fixed model was HuggingFaceTB/SmolLM2-135M-Instruct at revision `12fd25f77366fa6b3b4b768ec3050bf629380bac`, including all 269,060,552 bytes of the original safetensors. A randomly initialized model did not replace it.

The original CLI ran with CPU, four threads, ten training steps and `strict-v1`; the separate one-thread loader control remained present. The original per-phase limits remained 1,800 seconds / 16 GiB for training and 600 seconds / 8 GiB for the other phases. No failed-test expectation, model material, acceptance check, trial budget or supervisor limit was relaxed.

The original model-execution job ran from 2026-12-19T10:33:27.718042Z through 10:41:57.797752Z. The original full CLI took 505.275261077 seconds. Preparation, earlier component tests and archive collection are separate operations, not additional time attributed to this command.

## Actual stages, samples and controls

Two loader phases, five participant training phases and five participant evaluation phases all returned success. Forty source files were unchanged before, after and at each phase return. The original `legacy-first-two-v3` plan has twelve training rows, four calibration rows and four evaluation rows across two source groups. Each evaluation phase performed eight requests, each with eight generated tokens.

| Participant | Training steps | Input tokens | Supervised tokens | Calibration | Evaluation |
|---|---:|---:|---:|---:|---:|
| Candidate LoRA | 10 | 526 | 40 | 1/2 | 1/2 |
| Current backbone | 0 | 0 | 0 | 0 | 0 |
| Fresh matched LoRA | 10 | 526 | 40 | 1/2 | 1/2 |
| Matched full tuning | 10 | 526 | 40 | 1/2 | 1/2 |
| Randomized matched LoRA | 0 | 0 | 0 | 0 | 0 |

The LoRA runs retained the original backbone; full tuning changed it. Five different actual artifacts were frozen and reloaded by the original evaluation path. Equal step and reported-token counts do not establish identical per-step token schedules or equal physical resource cost. The original `actual_token_schedule_verified` remains false.

The aggregate observed sequential phase wall time was 502.181945339 seconds. Waited child CPU totaled 750.699581 seconds and observer CPU totaled 8.993377544 seconds. Maximum waited-child peak RSS was 6,229,327,872 bytes; maximum sampled RSS was 6,235,947,008 bytes. Peaks are maxima, not a sum. These process-return and partial stage-IO observations are not a full release-lifetime cost, network throughput result or monetary net-benefit measurement.

## Boundaries that remain open

The five-role comparison produced no positive gain over the strongest trained control. All original qualification flags remain false, including adoption, reward, accepted no-update, public-network readiness, authenticated inference, independent/prospective acceptance and public reward eligibility. Complete economic cost and complete release evaluation remain false; the net-benefit lower bound remains null.

The prior 35 PASS / 7 setUp ERROR run and subsequent 41 PASS / 1 FAIL run remain in the [dependency-successor snapshot](../transformers5-successor-r1/README.md). The remaining tokenizer fixture failure involves a GPT2 declaration with a WordLevel/WhitespaceSplit backend: official Transformers 5.17 path loading reconstructs a different backend, while the closed-byte loader preserves the captured one. This full SmolLM pilot does not overwrite that failure or grant 42/42 compatibility.

The dependency advisory limitations also remain: a known-range exclusion is not proof of an upstream fix; CVE-2026-4538's verified-upstream-fix flag remains false, the custom-generation advisory's first-patched metadata remains null, and global advisory API coverage is incomplete. Neither successful execution nor an empty provider list proves absence of all vulnerabilities.

This is one local, operator-controlled public-fixture experiment. It establishes no distributed Hepta consumer closure, current Rust admission, PoN work hardness, quantum security or independent prospective model-quality guarantee. The overall thirteen open obligations and eighteen unknown measurement parameters remain open/unknown.

## Records and public representation

`original-records.tar.xz` retains a representation of all 101 members of the original small-record archive, plus its public representation manifest. Every original non-weight output, including all cost-event JSONL, merged per-phase process logs, prediction records, assessments and receipts, is accounted for. The original binary trial ledger remains privately retained. Its public replacement is a complete logical representation of both tables and the original schema: 27 event rows and one policy row, with exactly one hostname field replaced by a public placeholder. The representation manifest maps the original database member to this logical-record member. The four generated safetensors files remain outside the archive with exact sizes and SHA256 hashes recorded; the actual files remain retained privately. Downloaded model weights and wheels are not included.

Necessary private directory prefixes are replaced in text members. The ledger's one hostname substitution is separately recorded with original and public payload hashes. Original event roots and previous links are preserved as native-record references; they are not recomputed for the redacted payload. The logical representation is neither the original database bytes nor a replayable replacement ledger, and it cannot revalidate the redacted reservation payload against the original event hash. The representation manifest records each member's original path, public path, original size/SHA256, public size/SHA256 and transformation description. This changes the affected bytes, including the local-URI requirements lock and affected controller bodies. The public lock was not installed and the rewritten controllers were not executed. Original hash bindings inside the records deliberately continue to identify the actual executed inputs. The reader uses the representation manifest for public bytes; it does not reinterpret the rewritten files as a newly executed source profile.

The original 101-member archive is 74,840 bytes with SHA256 `db20dfcc889383f847e366e3d36fc7f6184174bd88d184446edd86662113c89f`. Original result SHA256: `30ec1f3943d70db259188c845f725bd402e86a270b75ec1a219c4ee21e152fb9`; original assessment SHA256: `922bec9b58912e05fc58c237dff76700367429dcc2cd5e3ab5059361def97298`. The public archive identity and dual-member bindings appear in `provenance.json` and `REPRESENTATION_MANIFEST.json`.

Both actual source-preparation failures and the first archive collector's explicit rejection of an unlisted `cost-events.jsonl` are retained. The first public builder also refused the hostname remaining inside the binary ledger before creating its output; that packaging failure remains retained privately. Correcting the collector added those original JSONL files and checked all original output-inventory bindings; it did not rerun the model. The historical source-preparation launch-unknown remains unknown and is not silently converted to a successful or absent execution.

`verify_records.py` only reads the bounded evidence archive, checks member bindings and recalculates recorded-score arithmetic from the retained prediction bytes. It does not import a model, execute archived code, replay the ledger, access a network, or generate replacement predictions or scores.

```sh
python3 verify_records.py .
```

See the [system audit index](../README.md) and [development plan](../../../../TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md). This evidence does not claim all blockers closed or twenty hours of execution.
