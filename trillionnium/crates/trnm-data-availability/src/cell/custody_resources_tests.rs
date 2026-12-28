//! Normal examples on the existing real SQLite custody fixture. No fabricated
//! report, changed payload, pressure loop or network service is involved.

use super::*;
use crate::cell::{
    assess_version_custody_repair_resources, CellCustodyRepairChargeV1,
    CellCustodyRepairComponentProfileV1, CellCustodyRepairComponentV1,
    CellCustodyRepairResourceLimitV1, CellCustodyRepairResourcePolicyV1,
};

fn declared_policy(
    continuation: &CellVersionCustodyContinuationV1<'_>,
) -> CellCustodyRepairResourcePolicyV1 {
    let mut components = Vec::new();
    for replica in continuation.replicas() {
        for (component, item, observation) in [
            (
                CellCustodyRepairComponentV1::Model,
                replica.model(),
                replica.model_observation(),
            ),
            (
                CellCustodyRepairComponentV1::Environment,
                replica.environment(),
                replica.environment_observation(),
            ),
        ] {
            let (payload_multiplier, fixed_byte_units) = match component {
                CellCustodyRepairComponentV1::Model => (2, 3),
                CellCustodyRepairComponentV1::Environment => (1, 1),
            };
            components.push(CellCustodyRepairComponentProfileV1 {
                replica_index: replica.replica_index(),
                component,
                store_id: item.store_id,
                operation: item.operation,
                contract_commitment: observation.pin.contract_commitment,
                repair_owner: item.repair_owner,
                charges: vec![
                    CellCustodyRepairChargeV1 {
                        resource: [1; 32],
                        payload_multiplier,
                        fixed_byte_units,
                    },
                    CellCustodyRepairChargeV1 {
                        resource: [2 + replica.replica_index() as u8; 32],
                        payload_multiplier: 1,
                        fixed_byte_units: 0,
                    },
                ],
            });
        }
    }
    CellCustodyRepairResourcePolicyV1 {
        version: continuation.version(),
        model_policy: continuation.model_policy(),
        environment_policy: continuation.environment_policy(),
        observed_height: continuation.observation().observed_height(),
        resources: vec![
            CellCustodyRepairResourceLimitV1 {
                resource: [1; 32],
                capacity_byte_units: 3000,
            },
            CellCustodyRepairResourceLimitV1 {
                resource: [2; 32],
                capacity_byte_units: 900,
            },
            CellCustodyRepairResourceLimitV1 {
                resource: [3; 32],
                capacity_byte_units: 900,
            },
        ],
        components,
    }
}

struct Expected {
    demand: [u64; 3],
    conditional_copies: usize,
    conditional_payload: u64,
    other_unresolved_recovery: usize,
    actions: [CellCustodyRecoveryActionV1; 4],
    renewal_actions: [CellCustodyRenewalActionV1; 4],
}

fn normal_case(
    name: &str,
    available_stores: usize,
    observed_height: u64,
    environment_terms: (u64, u64, u64),
    expected: Expected,
) {
    let (mut fixture, version, environment) =
        version_fixture_with_terms(true, 2, environment_terms);
    let mut budget = CellCustodyProbeBudgetV1::new(deadline(), 4, 2 * (651 + 217));
    let mut stores: Vec<_> = fixture.stores.iter_mut().take(available_stores).collect();
    let report = observe_version_custody(
        &version,
        version.commitment(),
        policy_pin(&fixture.policy),
        policy_pin(&environment),
        &mut stores,
        observed_height,
        &mut budget,
    )
    .unwrap();
    let original_report = report.clone();
    let original_usage = budget.usage();
    let continuation = report.plan_continuation(&[]).unwrap();
    let policy = declared_policy(&continuation);
    let original_policy = policy.clone();
    let expected_policy = policy.id().unwrap();
    let envelope =
        assess_version_custody_repair_resources(&continuation, &policy, expected_policy).unwrap();
    assert_eq!(envelope.policy_id(), expected_policy);
    assert_eq!(envelope.policy(), &original_policy);
    assert_eq!(
        envelope.conditional_copy_components(),
        expected.conditional_copies
    );
    assert_eq!(
        envelope.conditional_component_payload_bytes(),
        expected.conditional_payload
    );
    assert_eq!(
        envelope.other_unresolved_recovery_components(),
        expected.other_unresolved_recovery
    );
    assert_eq!(continuation.unique_complete_version_payload_bytes(), 868);
    let actions: Vec<_> = envelope
        .continuation()
        .replicas()
        .iter()
        .flat_map(|replica| [replica.model().recovery, replica.environment().recovery])
        .collect();
    assert_eq!(actions, expected.actions);
    let renewals: Vec<_> = envelope
        .continuation()
        .replicas()
        .iter()
        .flat_map(|replica| [replica.model().renewal, replica.environment().renewal])
        .collect();
    assert_eq!(renewals, expected.renewal_actions);
    for (index, resource) in envelope.resources().iter().enumerate() {
        assert_eq!(resource.declared_demand_byte_units, expected.demand[index]);
        let demand = u128::from(resource.declared_demand_byte_units);
        let capacity = u128::from(resource.capacity_byte_units);
        assert_eq!(
            demand + u128::from(resource.headroom_byte_units),
            capacity + u128::from(resource.deficit_byte_units)
        );
        assert_eq!(
            resource
                .headroom_byte_units
                .min(resource.deficit_byte_units),
            0
        );
    }
    for replica in envelope.continuation().replicas() {
        assert_eq!(replica.model().last_new_repair_height, 40);
        assert_eq!(replica.model().successor_required_before_height, 50);
        assert_eq!(
            replica.environment().last_new_repair_height,
            environment_terms.2
        );
        assert_eq!(
            replica.environment().successor_required_before_height,
            environment_terms.1
        );
    }
    assert_eq!(report, original_report);
    assert_eq!(budget.usage(), original_usage);
    println!(
        "CUSTODY_RESOURCE_NORMAL {{\"case\":\"{}\",\"conditional_components\":{},\"conditional_payload_bytes\":{},\"other_unresolved_recovery\":{},\"shared_demand\":{},\"shared_deficit\":{}}}",
        name,
        envelope.conditional_copy_components(),
        envelope.conditional_component_payload_bytes(),
        envelope.other_unresolved_recovery_components(),
        envelope.resources()[0].declared_demand_byte_units,
        envelope.resources()[0].deficit_byte_units,
    );
}

#[test]
fn healthy_actual_custody_has_no_conditional_copy_demand() {
    normal_case(
        "all_present",
        2,
        20,
        (10, 50, 40),
        Expected {
            demand: [0, 0, 0],
            conditional_copies: 0,
            conditional_payload: 0,
            other_unresolved_recovery: 0,
            actions: [CellCustodyRecoveryActionV1::None; 4],
            renewal_actions: [CellCustodyRenewalActionV1::NotDue; 4],
        },
    );
}

#[test]
fn one_absent_store_accounts_model_and_environment_together() {
    normal_case(
        "one_absent",
        1,
        20,
        (10, 50, 40),
        Expected {
            demand: [1523, 0, 868],
            conditional_copies: 2,
            conditional_payload: 868,
            other_unresolved_recovery: 0,
            actions: [
                CellCustodyRecoveryActionV1::None,
                CellCustodyRecoveryActionV1::None,
                CellCustodyRecoveryActionV1::ReconcileThenRestore,
                CellCustodyRecoveryActionV1::ReconcileThenRestore,
            ],
            renewal_actions: [CellCustodyRenewalActionV1::NotDue; 4],
        },
    );
}

#[test]
fn shared_pool_exposes_joint_debt_while_each_store_pool_fits() {
    normal_case(
        "both_absent",
        0,
        20,
        (10, 50, 40),
        Expected {
            demand: [3046, 868, 868],
            conditional_copies: 4,
            conditional_payload: 1736,
            other_unresolved_recovery: 0,
            actions: [CellCustodyRecoveryActionV1::ReconcileThenRestore; 4],
            renewal_actions: [CellCustodyRenewalActionV1::NotDue; 4],
        },
    );
}

#[test]
fn expired_original_terms_remain_unresolved_with_zero_copy_envelope() {
    normal_case(
        "expired",
        2,
        50,
        (10, 50, 40),
        Expected {
            demand: [0, 0, 0],
            conditional_copies: 0,
            conditional_payload: 0,
            other_unresolved_recovery: 4,
            actions: [CellCustodyRecoveryActionV1::PromiseExpired; 4],
            renewal_actions: [CellCustodyRenewalActionV1::PromiseExpired; 4],
        },
    );
}

#[test]
fn future_environment_keeps_its_original_unresolved_action() {
    normal_case(
        "environment_not_started_models_absent",
        0,
        20,
        (30, 60, 50),
        Expected {
            demand: [2610, 651, 651],
            conditional_copies: 2,
            conditional_payload: 1302,
            other_unresolved_recovery: 2,
            actions: [
                CellCustodyRecoveryActionV1::ReconcileThenRestore,
                CellCustodyRecoveryActionV1::AwaitServiceStart,
                CellCustodyRecoveryActionV1::ReconcileThenRestore,
                CellCustodyRecoveryActionV1::AwaitServiceStart,
            ],
            renewal_actions: [CellCustodyRenewalActionV1::NotDue; 4],
        },
    );
}

#[test]
fn zero_recovery_counts_preserve_all_original_renewal_duties() {
    normal_case(
        "renewal_due_healthy",
        2,
        43,
        (10, 50, 40),
        Expected {
            demand: [0, 0, 0],
            conditional_copies: 0,
            conditional_payload: 0,
            other_unresolved_recovery: 0,
            actions: [CellCustodyRecoveryActionV1::None; 4],
            renewal_actions: [CellCustodyRenewalActionV1::SponsorUnconfirmed; 4],
        },
    );
}

#[test]
fn resource_policy_v1_matches_independent_fixed_width_commitment() {
    let components = [
        (CellCustodyRepairComponentV1::Model, [21, 22, 23, 24], 2, 3),
        (
            CellCustodyRepairComponentV1::Environment,
            [21, 25, 26, 24],
            1,
            1,
        ),
    ]
    .into_iter()
    .map(
        |(component, identities, payload_multiplier, fixed_byte_units)| {
            CellCustodyRepairComponentProfileV1 {
                replica_index: 0,
                component,
                store_id: [identities[0]; 32],
                operation: [identities[1]; 32],
                contract_commitment: [identities[2]; 32],
                repair_owner: [identities[3]; 32],
                charges: vec![
                    CellCustodyRepairChargeV1 {
                        resource: [1; 32],
                        payload_multiplier,
                        fixed_byte_units,
                    },
                    CellCustodyRepairChargeV1 {
                        resource: [2; 32],
                        payload_multiplier: 1,
                        fixed_byte_units: 0,
                    },
                ],
            }
        },
    )
    .collect();
    let policy = CellCustodyRepairResourcePolicyV1 {
        version: [11; 64],
        model_policy: [12; 32],
        environment_policy: [13; 32],
        observed_height: 20,
        resources: vec![
            CellCustodyRepairResourceLimitV1 {
                resource: [1; 32],
                capacity_byte_units: 100,
            },
            CellCustodyRepairResourceLimitV1 {
                resource: [2; 32],
                capacity_byte_units: 50,
            },
        ],
        components,
    };
    // Independent Python encoding is exactly 692 bytes in the new v1 domain.
    assert_eq!(
        policy.id().unwrap(),
        [
            0x0a, 0xde, 0xdc, 0x54, 0xaa, 0xd3, 0x96, 0x13, 0x45, 0x1c, 0x81, 0x8b, 0x71, 0x08,
            0x07, 0x59, 0x50, 0x32, 0xf0, 0x68, 0xd9, 0xa7, 0xa6, 0xec, 0x2e, 0xfd, 0x64, 0x7a,
            0x45, 0x96, 0x9d, 0xc0,
        ]
    );
}
