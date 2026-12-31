//! Real local computation and durable target behavior with authored funding and
//! cost fixtures. No external consumer, authenticated remote target or payment.
use super::*;
use trnm_service_settlement::native_budget::task_artifact_target_v1::{
    NativeTaskArtifactTargetConfigV1, NativeTaskArtifactTargetV1,
};
use trnm_service_settlement::native_budget::{
    task_operation_v2::NativeTaskCostBreakdownV2, NativeResourceOutcomeV1,
};

fn compute(f: &mut NativeFixture, selection: &mut Selection) -> Box<NativePftTaskReadoutV1> {
    match f
        .node
        .execute_selected_pft_task_v1(
            &mut f.journal,
            f.bindings[0].claim,
            &selection.request(),
            selection.choice(),
            &candidate(),
            &features(),
            || true,
        )
        .unwrap()
    {
        NativePftTaskOutcomeV1::Computed(value) => value,
        NativePftTaskOutcomeV1::NoDispatch(_) => panic!("first Begin must compute"),
    }
}

#[test]
fn computed_output_enters_actual_target_and_cold_completion_uses_its_receipt() {
    let mut selection = Selection::new();
    let request = selection.request();
    let mut f = NativeFixture::one(&request);
    let output = compute(&mut f, &mut selection);
    let target_path = f._directory.path().join("actual-target.sqlite");
    let cfg = NativeTaskArtifactTargetConfigV1 {
        journal: configuration(&f.node),
        target: [91; 32],
        max_artifacts: 32,
    };
    let mut target = NativeTaskArtifactTargetV1::open(&target_path, cfg.clone()).unwrap();
    let received = f
        .node
        .deliver_computed_pft_task_v1(&f.journal, &mut target, &output, || true)
        .unwrap();
    assert_eq!(received.binding(), output.binding());
    assert_eq!(received.artifact(), output.measurement_preimage());
    assert_eq!(received.target(), cfg.target);
    assert!(f
        .node
        .query_native_pft_task_result_v1(&f.journal, received.binding().claim)
        .unwrap()
        .result()
        .is_some());
    no_accounting(&f.journal.snapshot(received.binding().claim).unwrap());
    assert!(target
        .complete_received(&mut f.journal, received.binding().claim)
        .is_err());
    // This existing cost owner API receives declared test values. The new target
    // must not manufacture them, validate physical costs, or settle money.
    f.journal
        .record_costs(
            received.binding().claim,
            NativeResourceOutcomeV1::NoGain,
            NativeBudgetResourcesV1::Evaluation {
                evaluation_cpu_ns: 3,
                evaluated_examples: 2,
            },
            NativeTaskCostBreakdownV2 {
                training_units: 0,
                evaluation_units: 3,
                storage_units: 0,
                serving_units: 0,
                unit: [50; 32],
                measurement_receipt: [51; 32],
            },
        )
        .unwrap();
    let before = f.journal.checkpoint().unwrap();
    drop(output);
    drop(target);
    let reopened = NativeTaskArtifactTargetV1::open(&target_path, cfg).unwrap();
    let recovered = reopened.query(received.binding().claim).unwrap().unwrap();
    assert_eq!(recovered, received);
    assert_eq!(
        reopened
            .complete_received(&mut f.journal, received.binding().claim)
            .unwrap(),
        NativeBudgetReplayV1::New
    );
    let after = f.journal.checkpoint().unwrap();
    assert_eq!(after.sequence, before.sequence + 1);
    assert_eq!(
        reopened
            .complete_received(&mut f.journal, received.binding().claim)
            .unwrap(),
        NativeBudgetReplayV1::Done
    );
    assert_eq!(f.journal.checkpoint().unwrap(), after);
    let snapshot = f.journal.snapshot(received.binding().claim).unwrap();
    let completion = snapshot.completion.unwrap();
    assert_eq!(
        (completion.output, completion.target_receipt),
        (received.output(), received.receipt())
    );
    assert!(snapshot.delivery.is_none() && snapshot.payment.is_none());
    f.node
        .reconcile_native_task_operation_v2(&f.journal, received.binding().claim, 1)
        .unwrap();
    let retried = f
        .node
        .execute_selected_pft_task_v1(
            &mut f.journal,
            received.binding().claim,
            &request,
            selection.choice(),
            &candidate(),
            &features(),
            || panic!("completed cannot recompute"),
        )
        .unwrap();
    assert!(matches!(
        retried,
        NativePftTaskOutcomeV1::NoDispatch(NativeBudgetReplayV1::Done)
    ));
}

#[test]
fn target_revocation_leaves_history_and_pending_without_target_effect() {
    let mut selection = Selection::new();
    let mut f = NativeFixture::one(&selection.request());
    let output = compute(&mut f, &mut selection);
    let mut target = NativeTaskArtifactTargetV1::open(
        &f._directory.path().join("target.sqlite"),
        NativeTaskArtifactTargetConfigV1 {
            journal: configuration(&f.node),
            target: [91; 32],
            max_artifacts: 32,
        },
    )
    .unwrap();
    let mut calls = 0;
    let error = f
        .node
        .deliver_computed_pft_task_v1(&f.journal, &mut target, &output, || {
            calls += 1;
            calls < 3
        })
        .unwrap_err();
    assert!(error.to_string().contains("TASK_ARTIFACT_CURRENT_V1"));
    assert_eq!(calls, 3);
    assert!(target.query(output.binding().claim).unwrap().is_none());
    assert!(f
        .node
        .query_native_pft_task_result_v1(&f.journal, output.binding().claim)
        .unwrap()
        .result()
        .is_some());
    no_accounting(&f.journal.snapshot(output.binding().claim).unwrap());
}

#[test]
fn mismatched_target_network_or_mutated_live_output_cannot_deliver() {
    let mut selection = Selection::new();
    let mut f = NativeFixture::one(&selection.request());
    let mut output = compute(&mut f, &mut selection);
    let mut cfg = NativeTaskArtifactTargetConfigV1 {
        journal: configuration(&f.node),
        target: [91; 32],
        max_artifacts: 32,
    };
    cfg.journal.network[0] ^= 1;
    let mut target =
        NativeTaskArtifactTargetV1::open(&f._directory.path().join("other-network.sqlite"), cfg)
            .unwrap();
    assert!(f
        .node
        .deliver_computed_pft_task_v1(&f.journal, &mut target, &output, || panic!(
            "network rejects first"
        ))
        .is_err());
    let mut target = NativeTaskArtifactTargetV1::open(
        &f._directory.path().join("correct.sqlite"),
        NativeTaskArtifactTargetConfigV1 {
            journal: configuration(&f.node),
            target: [91; 32],
            max_artifacts: 32,
        },
    )
    .unwrap();
    output.preimage.push(0);
    assert!(f
        .node
        .deliver_computed_pft_task_v1(&f.journal, &mut target, &output, || true)
        .is_err());
    assert!(target.query(output.binding().claim).unwrap().is_none());
}

#[test]
fn target_regression_original_node_prevents_cross_target_redelivery() {
    let mut selection = Selection::new();
    let mut f = NativeFixture::one(&selection.request());
    let output = compute(&mut f, &mut selection);
    let mut first = NativeTaskArtifactTargetV1::open(
        &f._directory.path().join("first.sqlite"),
        NativeTaskArtifactTargetConfigV1 {
            journal: configuration(&f.node),
            target: [91; 32],
            max_artifacts: 32,
        },
    )
    .unwrap();
    f.node
        .deliver_computed_pft_task_v1(&f.journal, &mut first, &output, || true)
        .unwrap();
    let mut second = NativeTaskArtifactTargetV1::open(
        &f._directory.path().join("second.sqlite"),
        NativeTaskArtifactTargetConfigV1 {
            journal: configuration(&f.node),
            target: [92; 32],
            max_artifacts: 32,
        },
    )
    .unwrap();
    let error = f
        .node
        .deliver_computed_pft_task_v1(&f.journal, &mut second, &output, || true)
        .unwrap_err();
    assert!(error.to_string().contains("PFT_TARGET_INTENT_REBOUND"));
    assert!(second.query(output.binding().claim).unwrap().is_none());
    assert!(first.query(output.binding().claim).unwrap().is_some());
}

#[test]
fn target_regression_final_callback_cannot_change_original_journal_before_commit() {
    let mut selection = Selection::new();
    let mut f = NativeFixture::one(&selection.request());
    let output = compute(&mut f, &mut selection);
    let mut probe = f.probe();
    let mut target = NativeTaskArtifactTargetV1::open(
        &f._directory.path().join("target.sqlite"),
        NativeTaskArtifactTargetConfigV1 {
            journal: configuration(&f.node),
            target: [91; 32],
            max_artifacts: 32,
        },
    )
    .unwrap();
    let mut calls = 0;
    let error = f
        .node
        .deliver_computed_pft_task_v1(&f.journal, &mut target, &output, || {
            calls += 1;
            if calls == 3 {
                probe
                    .record_costs(
                        output.binding().claim,
                        NativeResourceOutcomeV1::NoGain,
                        NativeBudgetResourcesV1::Evaluation {
                            evaluation_cpu_ns: 3,
                            evaluated_examples: 2,
                        },
                        NativeTaskCostBreakdownV2 {
                            training_units: 0,
                            evaluation_units: 3,
                            storage_units: 0,
                            serving_units: 0,
                            unit: [50; 32],
                            measurement_receipt: [51; 32],
                        },
                    )
                    .unwrap();
            }
            true
        })
        .unwrap_err();
    assert!(error.to_string().contains("TASK_ARTIFACT_CURRENT_V1"));
    assert_eq!(calls, 3);
    assert!(target.query(output.binding().claim).unwrap().is_none());
    let snapshot = f.journal.snapshot(output.binding().claim).unwrap();
    assert!(snapshot.costs.is_some());
    assert!(snapshot.completion.is_none());
}

#[test]
fn target_intent_deletion_is_detected_by_original_node_cold_open() {
    let mut selection = Selection::new();
    let mut f = NativeFixture::one(&selection.request());
    let output = compute(&mut f, &mut selection);
    let mut target = NativeTaskArtifactTargetV1::open(
        &f._directory.path().join("target.sqlite"),
        NativeTaskArtifactTargetConfigV1 {
            journal: configuration(&f.node),
            target: [91; 32],
            max_artifacts: 32,
        },
    )
    .unwrap();
    f.node
        .deliver_computed_pft_task_v1(&f.journal, &mut target, &output, || true)
        .unwrap();
    f.node
        .db
        .execute(
            "DELETE FROM metadata WHERE key GLOB 'pon-native-pft-task-target-intent-v1:claim:*'",
            [],
        )
        .unwrap();
    drop(f.node);
    assert!(Node::open(&f.node_path, f.settings, 1).is_err());
    assert!(target.query(output.binding().claim).unwrap().is_some());
}

#[cfg(unix)]
#[test]
#[ignore = "subprocess crash worker, called by the parent test"]
fn pft_target_handoff_crash_worker() {
    let mut selection = Selection::new();
    let mut f = NativeFixture::one(&selection.request());
    let output = compute(&mut f, &mut selection);
    let target_path = f._directory.path().join("target.sqlite");
    let cfg = NativeTaskArtifactTargetConfigV1 {
        journal: configuration(&f.node),
        target: [91; 32],
        max_artifacts: 32,
    };
    let mut target = NativeTaskArtifactTargetV1::open(&target_path, cfg.clone()).unwrap();
    let received = f
        .node
        .deliver_computed_pft_task_v1(&f.journal, &mut target, &output, || true)
        .unwrap();
    if std::env::var("TRNM_PFT_TARGET_HANDOFF_PHASE").unwrap() == "after-costs" {
        f.journal
            .record_costs(
                received.binding().claim,
                NativeResourceOutcomeV1::NoGain,
                NativeBudgetResourcesV1::Evaluation {
                    evaluation_cpu_ns: 3,
                    evaluated_examples: 2,
                },
                NativeTaskCostBreakdownV2 {
                    training_units: 0,
                    evaluation_units: 3,
                    storage_units: 0,
                    serving_units: 0,
                    unit: [50; 32],
                    measurement_receipt: [51; 32],
                },
            )
            .unwrap();
    }
    let manifest = json!({"directory": f._directory.path(), "node": f.node_path,
        "journal": f.journal_path, "target": target_path, "claim": hex::encode(received.binding().claim),
        "configuration": {"network": hex::encode(cfg.journal.network),
            "parameters": hex::encode(cfg.journal.parameters), "genesis": hex::encode(cfg.journal.genesis),
            "max_records": cfg.journal.max_records, "max_artifacts": cfg.max_artifacts, "target": hex::encode(cfg.target)},
        "receipt": hex::encode(received.receipt())});
    std::fs::write(
        std::env::var_os("TRNM_PFT_TARGET_HANDOFF_MANIFEST").unwrap(),
        serde_json::to_vec(&manifest).unwrap(),
    )
    .unwrap();
    let _ = std::process::Command::new("/bin/kill")
        .args(["-KILL", &std::process::id().to_string()])
        .status();
    panic!("SIGKILL did not stop handoff worker");
}

#[cfg(unix)]
#[test]
fn actual_process_loss_between_target_and_complete_never_synthesizes_costs_or_recomputes() {
    use std::os::unix::process::ExitStatusExt;
    for phase in ["before-costs", "after-costs"] {
        let dir = tempfile::tempdir().unwrap();
        let manifest_path = dir.path().join("handoff.json");
        let status = std::process::Command::new(std::env::current_exe().unwrap())
            .args(["--exact", "store::task_operation_v2::reconciliation::pft_task_execution_v1::tests::task_delivery::pft_target_handoff_crash_worker", "--ignored", "--nocapture"])
            .env("TRNM_PFT_TARGET_HANDOFF_PHASE", phase)
            .env("TRNM_PFT_TARGET_HANDOFF_MANIFEST", &manifest_path).status().unwrap();
        assert_eq!(status.signal(), Some(9));
        let manifest: Value =
            serde_json::from_slice(&std::fs::read(&manifest_path).unwrap()).unwrap();
        let path = |name: &str| PathBuf::from(manifest[name].as_str().unwrap());
        let c = &manifest["configuration"];
        let cfg = NativeTaskArtifactTargetConfigV1 {
            journal: trnm_service_settlement::native_budget::NativeBudgetConfigV1 {
                network: pin::<32>(&c["network"]),
                parameters: pin::<32>(&c["parameters"]),
                genesis: pin::<32>(&c["genesis"]),
                max_records: c["max_records"].as_u64().unwrap() as u32,
            },
            target: pin::<32>(&c["target"]),
            max_artifacts: c["max_artifacts"].as_u64().unwrap() as u32,
        };
        let claim = pin::<32>(&manifest["claim"]);
        let target = NativeTaskArtifactTargetV1::open(&path("target"), cfg.clone()).unwrap();
        let mut journal = NativeTaskOperationStoreV2::open(&path("journal"), cfg.journal).unwrap();
        let received = target.query(claim).unwrap().unwrap();
        assert_eq!(received.receipt(), pin::<32>(&manifest["receipt"]));
        let before = journal.checkpoint().unwrap();
        if phase == "before-costs" {
            assert!(target.complete_received(&mut journal, claim).is_err());
            assert_eq!(journal.checkpoint().unwrap(), before);
            no_accounting(&journal.snapshot(claim).unwrap());
        } else {
            assert_eq!(
                target.complete_received(&mut journal, claim).unwrap(),
                NativeBudgetReplayV1::New
            );
            assert_eq!(
                target.complete_received(&mut journal, claim).unwrap(),
                NativeBudgetReplayV1::Done
            );
            assert_eq!(journal.checkpoint().unwrap().sequence, before.sequence + 1);
        }
        // Open the actual original Node after the process loss; the result is
        // retained history, and no new selected-use token is reconstructed.
        let settings = Settings::development_with_funded_service_contract_v1(
            Some(1),
            "native-public-evaluation-dev-v1",
            continuity_v1::PROFILE,
        )
        .unwrap();
        let node = Node::open(&path("node"), settings, 1).unwrap();
        let history = node
            .query_native_pft_task_result_v1(&journal, claim)
            .unwrap();
        assert_eq!(
            history.result().unwrap().measurement_preimage(),
            received.artifact()
        );
        drop(node);
        drop(journal);
        drop(target);
        std::fs::remove_dir_all(path("directory")).unwrap();
    }
}
