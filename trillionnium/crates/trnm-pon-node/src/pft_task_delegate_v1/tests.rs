//! Pure comparison data only. These tests create no Node, owner, grant, funded
//! Task, target database, receipt, meter or payment, and perform no I/O.
use super::*;
use trnm_service_settlement::native_budget::NativeBudgetResourcesV1;

fn comparisons() -> (
    NativeTaskOperationBindingV2,
    NativeTaskArtifactTargetConfigV1,
) {
    (
        NativeTaskOperationBindingV2 {
            claim: [1; 32],
            task: [2; 32],
            contract_digest: [3; 32],
            operation: [4; 32],
            beneficiary: [5; 32],
            target_scope: [6; 32],
            resource_cap: NativeBudgetResourcesV1::Evaluation {
                evaluation_cpu_ns: 100,
                evaluated_examples: 2,
            },
        },
        NativeTaskArtifactTargetConfigV1 {
            journal: NativeBudgetConfigV1 {
                network: [7; 32],
                parameters: [8; 32],
                genesis: [9; 32],
                max_records: 64,
            },
            target: [10; 32],
            max_artifacts: 128,
        },
    )
}

#[test]
fn pure_complete_comparison_scope_matches_without_creating_authority() {
    let (binding, target) = comparisons();
    assert!(check_invocation_comparisons(&binding, &target, &target, binding.target_scope).is_ok());
    assert!(
        check_original_owner_comparisons(&binding, &target.journal, &binding, &target.journal,)
            .is_ok()
    );
}

#[test]
fn pure_all_binding_fields_remain_part_of_original_owner_comparison() {
    let (binding, target) = comparisons();
    for field in 0..9 {
        let mut observed = binding.clone();
        match field {
            0 => observed.claim[0] ^= 1,
            1 => observed.task[0] ^= 1,
            2 => observed.contract_digest[0] ^= 1,
            3 => observed.operation[0] ^= 1,
            4 => observed.beneficiary[0] ^= 1,
            5 => observed.target_scope[0] ^= 1,
            6 => {
                observed.resource_cap = NativeBudgetResourcesV1::Contribution {
                    training_cpu_ns: 100,
                    parameter_bytes: 2,
                };
            }
            7 => {
                observed.resource_cap = NativeBudgetResourcesV1::Evaluation {
                    evaluation_cpu_ns: 101,
                    evaluated_examples: 2,
                };
            }
            8 => {
                observed.resource_cap = NativeBudgetResourcesV1::Evaluation {
                    evaluation_cpu_ns: 100,
                    evaluated_examples: 3,
                };
            }
            _ => unreachable!(),
        }
        assert!(
            matches!(
                check_original_owner_comparisons(
                    &binding,
                    &target.journal,
                    &observed,
                    &target.journal,
                ),
                Err(NativeTaskDelegatePreflightErrorV1::BindingChanged)
            ),
            "binding field {field} was not compared"
        );
    }
}

#[test]
fn pure_target_identity_and_every_configuration_field_are_compared() {
    let (binding, target) = comparisons();
    for field in 0..6 {
        let mut observed = target.clone();
        match field {
            0 => observed.target[0] ^= 1,
            1 => observed.max_artifacts = 127,
            2 => observed.journal.network[0] ^= 1,
            3 => observed.journal.parameters[0] ^= 1,
            4 => observed.journal.genesis[0] ^= 1,
            5 => observed.journal.max_records = 63,
            _ => unreachable!(),
        }
        assert!(
            matches!(
                check_invocation_comparisons(&binding, &target, &observed, binding.target_scope),
                Err(NativeTaskDelegatePreflightErrorV1::TargetChanged)
            ),
            "target configuration field {field} was not compared"
        );
    }
}

#[test]
fn pure_original_journal_configuration_is_not_inferred_from_target() {
    let (binding, target) = comparisons();
    for field in 0..4 {
        let mut observed = target.journal.clone();
        match field {
            0 => observed.network[0] ^= 1,
            1 => observed.parameters[0] ^= 1,
            2 => observed.genesis[0] ^= 1,
            3 => observed.max_records = 63,
            _ => unreachable!(),
        }
        assert!(
            matches!(
                check_original_owner_comparisons(&binding, &target.journal, &binding, &observed),
                Err(NativeTaskDelegatePreflightErrorV1::JournalTargetMismatch)
            ),
            "journal configuration field {field} was not compared"
        );
    }
}

#[test]
fn pure_request_commitment_must_match_the_declared_task_scope() {
    let (binding, target) = comparisons();
    let mut wrong_request = binding.target_scope;
    wrong_request[0] ^= 1;
    assert!(matches!(
        check_invocation_comparisons(&binding, &target, &target, wrong_request),
        Err(NativeTaskDelegatePreflightErrorV1::RequestScopeMismatch)
    ));
}

#[test]
fn pure_invalid_binding_shape_does_not_pass_equal_comparisons() {
    let (binding, target) = comparisons();
    for field in 0..8 {
        let mut invalid = binding.clone();
        match field {
            0 => invalid.claim = [0; 32],
            1 => invalid.task = [0; 32],
            2 => invalid.contract_digest = [0; 32],
            3 => invalid.operation = [0; 32],
            4 => invalid.beneficiary = [0; 32],
            5 => invalid.target_scope = [0; 32],
            6 => {
                invalid.resource_cap = NativeBudgetResourcesV1::Evaluation {
                    evaluation_cpu_ns: 0,
                    evaluated_examples: 0,
                };
            }
            7 => {
                invalid.resource_cap = NativeBudgetResourcesV1::Serving {
                    inference_cpu_ns: 100,
                    output_tokens: 2,
                };
            }
            _ => unreachable!(),
        }
        assert!(
            matches!(
                check_invocation_comparisons(&invalid, &target, &target, invalid.target_scope),
                Err(NativeTaskDelegatePreflightErrorV1::InvalidBinding(_))
            ),
            "invalid binding shape {field} passed"
        );
    }
}
