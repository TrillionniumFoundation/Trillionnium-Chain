#!/usr/bin/env python3
"""Read existing immutable CI evidence only; never execute a native test."""
import hashlib
import io
import json
from pathlib import Path
import re
import zipfile

BASE = Path("/Users/qianqi/chain-cell-task-computation-20261201-fadf-native-attempt2")
OLD = Path("/Users/qianqi/chain-cell-task-computation-20261201-fadf-native-attempt1")
OUT = Path("/Users/qianqi/chain-cell-task-computation-20261201-fadf-native-independent-readback-v1")
HEAD = "28a76e469272ee091aae31efdaae87f9e83fcad6"
TREE = "3388467378df7223188491891ebd55c6ca716971"
EXPECTED = json.loads(r'''{"bridge":["store::task_operation_v2::reconciliation::cell_task_computation::tests::prior_commitments_and_native_context_match_independent_golden_vectors","store::task_operation_v2::reconciliation::cell_task_computation::tests::computed_task_observation_is_read_only_on_both_backends","store::task_operation_v2::reconciliation::cell_task_computation::tests::same_input_other_task_and_unbound_claim_do_not_cross_namespaces","store::task_operation_v2::reconciliation::cell_task_computation::tests::every_frozen_commitment_and_foreign_owner_are_checked_before_computation","store::task_operation_v2::reconciliation::cell_task_computation::tests::canonical_inputs_and_actual_cell_relation_cannot_be_replaced_by_flags","store::task_operation_v2::reconciliation::cell_task_computation::tests::expired_live_window_does_not_rewrite_historical_computation","store::task_operation_v2::reconciliation::cell_task_computation::tests::changed_parent_or_generation_never_rebinds_original_begin","store::task_operation_v2::reconciliation::cell_task_computation::tests::recovered_pending_cannot_supply_a_later_parent","store::task_operation_v2::reconciliation::cell_task_computation::tests::foreign_m12_append_after_full_replay_refuses_the_exact_postcheck","store::task_operation_v2::reconciliation::cell_task_computation::tests::native_epoch_change_after_full_replay_refuses_the_exact_postcheck"],"funding":["store::funding::tests::native_budget_bridge_signed_escrow_anchor_reorg_and_unknown_effect_replay","store::funding::tests::native_funding_legacy_rejects_late_generation_commit","store::funding::tests::native_funding_authenticated_rejects_late_generation_commit","store::funding::tests::native_payment_legacy_rejects_late_generation_commit","store::funding::tests::native_payment_authenticated_rejects_late_generation_commit","store::funding::tests::native_funding_rejects_late_context_replacement","store::funding::tests::native_payment_rejects_late_context_replacement","store::funding::tests::native_payment_bridge_task_exact_signed_transition_net_balance_and_reorg","store::funding::tests::native_payment_bridge_quota_exact_consumer_authorized_operations_and_native_fees","store::funding::tests::native_payment_bridge_evaluated_release_claim_and_individual_reward_maturity","store::funding::tests::native_payment_bridge_reference_task_requires_confirmed_gsc2_transition","store::funding::tests::native_no_gain_research_fee_preserves_escrow_source_and_chainwork"],"cell":["seven_python_v2_controls_match_native_complete_values_and_all_five_w1_tiles","owner_pin_and_foreign_task_never_come_from_the_claim","rehashed_intermediate_tensor_and_checkpoint_substitution_fail_after_valid_w1","every_w1_tile_requires_full_material_product_transcript_and_challenge","historical_is_repeatable_after_expiry_but_live_checks_both_clock_cuts","two_real_node_stores_and_cold_recovery_agree_on_history_after_active_tip_changes","malformed_owner_schema_numbers_masks_and_utf8_fail_before_any_proof","state_counter_weight_and_action_rules_refuse_instead_of_saturation_or_fallback","maximum_batch_and_raw_source_token_cap_replay_all_columns_and_reject_one_more","a_following_native_task_really_consumes_the_verified_successor_model_and_state","ordinary_native_cli_uses_separate_owner_input_and_real_node_parent_for_cold_historical_replay","native_cli_refuses_writable_symlinked_missing_owner_inputs_and_new_store_creation"],"task":["unknown_output_uses_native_once_fence_and_real_delivery_on_both_backends","ordinary_task_cannot_claim_full_contract_v2_admission","real_old_funding_rows_cannot_backfill_a_later_native_begin_or_reservation","current_paid_observation_rechecks_original_receipts_and_settlement_on_both_backends"]}''')

def require(ok, why):
    if not ok:
        raise ValueError(why)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def read_json(path):
    return json.loads(path.read_bytes())

def save(name, value):
    raw = (json.dumps(value, indent=2, sort_keys=True) + "\n").encode()
    with (OUT / name).open("xb") as f:
        f.write(raw)
    return {"bytes": len(raw), "sha256": sha(raw)}

def checked_zip(path, size, digest, expected_entries=None):
    raw = path.read_bytes()
    require(len(raw) == size and sha(raw) == digest, "original ZIP identity: " + str(path))
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        infos = z.infolist()
        require(len(infos) <= 256 and len({x.filename for x in infos}) == len(infos), "ZIP roster")
        require(all(not x.is_dir() and not x.filename.startswith("/") and
                    ".." not in Path(x.filename).parts and x.file_size <= 16 * 1024 * 1024
                    for x in infos), "ZIP member path/size")
        require(sum(x.file_size for x in infos) <= 64 * 1024 * 1024, "ZIP total")
        files = {x.filename: z.read(x) for x in infos}
    rows = [{"path": x.filename, "bytes": len(files[x.filename]),
             "sha256": sha(files[x.filename]), "crc32": x.CRC} for x in infos]
    if expected_entries is not None:
        require(sorted(rows, key=lambda x: x["path"]) ==
                sorted(expected_entries, key=lambda x: x["path"]), "all original member identities")
    return files, rows

def test_list(raw):
    text = raw.decode("utf-8")
    names = re.findall(r"(?m)^(.+): test$", text)
    summary = re.findall(r"(?m)^(\d+) tests, (\d+) benchmarks$", text)
    require(len(names) == len(set(names)) and summary == [(str(len(names)), "0")], "exact Rust list")
    return names

def scope_result(raw, names, filtered):
    text = raw.decode("utf-8")
    passed = re.findall(r"(?m)^test (.+) \.\.\. ok$", text)
    summary = re.findall(r"(?m)^test result: ok\. (\d+) passed; (\d+) failed; (\d+) ignored; "
                         r"(\d+) measured; (\d+) filtered out;", text)
    require(len(passed) == len(names) and sorted(passed) == sorted(names), "exact actual case lines")
    require(summary == [(str(len(names)), "0", "0", "0", str(filtered))], "exact actual summary")
    return {"passed": len(names), "failed": 0, "ignored": 0, "measured": 0,
            "filtered_out": filtered, "cases": sorted(names), "original_log_sha256": sha(raw)}

def main():
    OUT.mkdir(mode=0o700)
    complete = read_json(BASE / "COMPLETE.json")
    require(complete["status"] == "COMPLETE_ORIGINAL_CUSTODY", "custody completion")
    require(complete["head"] == HEAD and complete["run"] == 46677431698 and
            complete["job"] == 142749079024 and complete["attempt"] == 1, "run binding")
    require(sha((BASE / "ENTRIES.json").read_bytes()) == complete["entries_sha256"], "entries file")
    files, rows = checked_zip(BASE / "ORIGINAL_ARTIFACT.zip", 153280,
                             "2e855c8b2e590aaa3ee8caac4db777e59d3164f785884b14aa01e49af8614a39",
                             read_json(BASE / "ENTRIES.json"))
    require(len(files) == 75 and sum(len(raw) for raw in files.values()) == 1267933, "complete new archive")
    for name, raw in files.items():
        require((BASE / "extracted" / name).read_bytes() == raw, "extracted byte identity: " + name)
    job = (BASE / "ORIGINAL_JOB.log").read_bytes()
    require(len(job) == 68207 and sha(job) ==
            "1b6e93f98a8c80de447532f9265304f2c66178191084f77c503417b89f07377d", "whole job log")

    reports = {phase: json.loads(files[phase + "/REPORT.json"]) for phase in ("native", "clippy")}
    for phase, report in reports.items():
        require(report["expected_commit"] == HEAD and report["source_epoch"] ==
                "dad8dd0f3c000ef935cd30368dee5400478b3a57", "report source/runner epoch")
        for flag in ("elf_bytes_archived", "payment_authority", "physical_costs_verified",
                     "pressure_execution", "production_activation", "useful_work_qualified",
                     "whole_workspace_tests_executed", "worker_execution_verified"):
            require(report[flag] is False, "scope false flag: " + flag)
        logs = []
        for row in report["commands"]:
            require(row["expected_source"] == HEAD and row["executed"] is True and
                    row["exit_code"] == row["process_exit_code"] == 0 and
                    row["timed_out"] is False and row["source_verified"] is True and
                    row["source_before_verified"] is True and row["source_after_verified"] is True,
                    "actual source-fenced command: " + row["log"])
            path = phase + "/" + row["log"]
            require(sha(files[path]) == row["log_sha256"], "whole original command log: " + path)
            require(json.loads(files[path[:-4] + ".result.json"]) == row,
                    "report row differs from original result: " + path)
            logs.append(path)
        require(len(logs) == len(set(logs)), "one actual command per original log")
    sources = {}
    for name, raw in files.items():
        if name.endswith("source-before.json") or name.endswith("source-after.json"):
            value = json.loads(raw)
            require(value["tested_commit"] == value["candidate"] == HEAD and
                    value["tested_tree"] == TREE and value["tracked_entries"] == 41843 and
                    value["tracked_bytes"] == 3999651803 and value["tracked_worktree_verified"] is True and
                    value["tests_executed_by_identity_check"] is False, "full source identity: " + name)
            sources[name] = {"bytes": len(raw), "sha256": sha(raw), **value}
    require(len(sources) == 6, "all six source before/after records")
    lists = {name: test_list(files["native/" + name + "-list.log"])
             for name in ("trnm_pon_node", "cell_native_v1", "native_task_operation_v2")}
    require(len(lists["trnm_pon_node"]) == 1585, "original unit inventory count")
    for scope, prefix in (("bridge", "store::task_operation_v2::reconciliation::cell_task_computation::tests::"),
                          ("funding", "store::funding::tests::")):
        require(sorted(x for x in lists["trnm_pon_node"] if x.startswith(prefix)) == sorted(EXPECTED[scope]),
                "frozen exact unit selection: " + scope)
    require(sorted(lists["cell_native_v1"]) == sorted(EXPECTED["cell"]), "complete Cell inventory")
    require(sorted(lists["native_task_operation_v2"]) == sorted(EXPECTED["task"]), "complete Task inventory")
    scopes = {scope: scope_result(files["native/" + scope + ".log"], names,
                                  len(lists["trnm_pon_node"]) - len(names) if scope in ("bridge", "funding") else 0)
              for scope, names in EXPECTED.items()}
    require(sum(x["passed"] for x in scopes.values()) == reports["native"]["native_cases_passed"] == 38,
            "native group total")
    doc = files["native/private-type-rustdoc.log"].decode("utf-8")
    doc_cases = re.findall(r"(?m)^test (.+) - compile fail \.\.\. ok$", doc)
    require(len(doc_cases) == 1 and "NativeCellTaskComputationObservationV1" in doc_cases[0] and
            re.findall(r"(?m)^test result: ok\. (\d+) passed; (\d+) failed; (\d+) ignored; "
                       r"(\d+) measured; (\d+) filtered out;", doc) == [("1", "0", "0", "0", "5")],
            "private observation compile-fail actual case")
    require(reports["native"]["private_type_compile_fail_passed"] is True and
            reports["native"]["status"] == "PASSED_SCOPED_NATIVE_CONTROLS", "native status")
    require(reports["clippy"]["status"] == "PASSED_CLIPPY_ONLY", "clippy status")
    clippy = reports["clippy"]["commands"][-1]
    require(clippy["command"] == ["cargo", "clippy", "--locked", "--manifest-path", "trillionnium/Cargo.toml",
                                  "--workspace", "--all-targets", "--all-features", "--target-dir",
                                  "/home/runner/work/_temp/cell-task-target-clippy", "--", "-D", "warnings"],
            "full original strict Clippy scope")
    artifacts = json.loads(files["native/native-artifacts.json"])
    require(set(artifacts) == set(lists), "exact three native artifacts")
    build_lines = []
    for line in files["native/build.log"].decode("utf-8").splitlines():
        if line.startswith("{"):
            build_lines.append(json.loads(line))
    for name, row in artifacts.items():
        item = row["compiler_artifact"]
        require(item in build_lines and item["fresh"] is False and item["features"] == ["default"] and
                item["target"]["name"] == name and item["executable"] == row["path"] and
                re.fullmatch(r"[0-9a-f]{64}", row["sha256"]) is not None, "actual original compiler artifact")
        suffix = "src/lib.rs" if name == "trnm_pon_node" else "tests/" + name + ".rs"
        require(item["target"]["src_path"] ==
                "/home/runner/work/Trillionnium-Chain/Trillionnium-Chain/trillionnium/crates/trnm-pon-node/" + suffix,
                "actual native source path")
    auxiliary = {}
    for name, totals in (("source-negative", [43]), ("runner-negative", [3]), ("sole-plan", [58, 29])):
        raw = files["native/" + name + ".log"]
        text = raw.decode("utf-8")
        require([int(x) for x in re.findall(r"(?m)^Ran (\d+) tests in ", text)] == totals and
                len(re.findall(r"(?m)^OK$", text)) == len(totals), "actual auxiliary controls")
        auxiliary[name] = {"original_test_groups": totals, "sha256": sha(raw)}
    old_files, old_rows = checked_zip(OLD / "artifact-archive.stdout", 141895,
                                     "87fdbcc96733e10ffd04069c057da1cfdf5e5ed42ebd90752ade3c84f5297a5d")
    require(len(old_files) == 51, "complete original failed archive")
    old_bridge_names = [x for x in old_files if x.endswith("/bridge.log")]
    old_report_names = [x for x in old_files if x.endswith("/REPORT.json")]
    require(len(old_bridge_names) == len(old_report_names) == 1, "old failure group identity")
    old_log = old_files[old_bridge_names[0]].decode("utf-8")
    require(re.findall(r"(?m)^test result: FAILED\. (\d+) passed; (\d+) failed; (\d+) ignored; "
                       r"(\d+) measured; (\d+) filtered out;", old_log) == [("9", "1", "0", "0", "1575")],
            "original failed raw counts")
    old_report = json.loads(old_files[old_report_names[0]])
    require(old_report["expected_commit"] == "43353489487166866e3fd9cdcaf46c104f33c865" and
            old_report["native_cases_passed"] == 0, "preserve original failed bookkeeping")
    require(not any(x["log"] in ("funding.log", "cell.log", "task.log", "private-type-rustdoc.log")
                    for x in old_report["commands"]), "later groups were not executed in original failure")
    old_job = Path("/Users/qianqi/chain-cell-task-computation-20261201-fadf-native-attempt1-job.log").read_bytes()
    require(len(old_job) == 60940 and sha(old_job) ==
            "d32f745760a1481b644a1ec5607ec86bd7006eccb87d2d80b156ca093291cd3a", "original failed whole job log")
    report = dict(
        status="PASS_INDEPENDENT_ORIGINAL_READBACK", executed_new_native_tests=False,
        run=46677431698, job=142749079024, run_attempt=1, tested_commit=HEAD, tested_tree=TREE,
        source_epoch=reports["native"]["source_epoch"], cases=scopes, native_passed=38,
        native_failed=0, native_ignored=0, private_type_rustdoc=dict(passed=1, failed=0, ignored=0, filtered_out=5),
        full_workspace_all_targets_all_features_clippy_exit=0,
        source_records=sources, auxiliary=auxiliary,
        complete_success_zip=dict(bytes=153280, sha256=sha((BASE / "ORIGINAL_ARTIFACT.zip").read_bytes()),
                                  files=75, uncompressed_bytes=1267933),
        complete_failed_zip=dict(bytes=141895, sha256=sha((OLD / "artifact-archive.stdout").read_bytes()), files=51),
        original_failed_run=dict(run=46647326863, job=142641923285,
                                 head="43353489487166866e3fd9cdcaf46c104f33c865",
                                 raw_bridge_passed=9, raw_bridge_failed=1, raw_bridge_ignored=0,
                                 original_report_native_cases_passed=0,
                                 remaining_28_native_rustdoc_and_clippy="NOT_RUN"),
        native_artifacts=artifacts, elf_bytes_archived=False, whole_workspace_tests_executed=False,
        new_m12_existing_only_tests="NOT_RUN", worker_execution_verified=False, physical_costs_verified=False,
        useful_work_qualified=False, payment_authority=False, production_activation=False,
        pressure_execution=False, automatic_retry=False, private_account_fields_published=False)
    receipt = save("QUALIFICATION_READBACK.json", report)
    save("EXPECTED_CASES.json", EXPECTED)
    print(json.dumps({"status": report["status"], "output": str(OUT), "report": receipt,
                      "native_passed": 38, "private_type_rustdoc_passed": 1,
                      "strict_clippy_exit": 0, "prior_failure_preserved": True}, sort_keys=True))

if __name__ == "__main__":
    main()
