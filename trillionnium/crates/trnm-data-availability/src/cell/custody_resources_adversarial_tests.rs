//! Additional negative controls on the real two-replica SQLite custody fixture.
//! Only a read-only conditional envelope is tested; no physical resource
//! availability, funding, reservation, dispatch or production authority.

use super::*;
use crate::cell::{
    assess_version_custody_repair_resources, CellCustodyRepairChargeV1,
    CellCustodyRepairComponentProfileV1, CellCustodyRepairComponentV1,
    CellCustodyRepairResourceLimitV1, CellCustodyRepairResourcePolicyV1,
};

fn with_partial(
    exercise: impl FnOnce(&CellVersionCustodyContinuationV1<'_>, &CellCustodyRepairResourcePolicyV1),
) {
    let (mut fixture, version, environment) = version_fixture_with_terms(true, 2, (10, 50, 40));
    let mut budget = CellCustodyProbeBudgetV1::new(deadline(), 4, 2 * (651 + 217));
    let mut stores: Vec<_> = fixture.stores.iter_mut().take(1).collect();
    let report = observe_version_custody(
        &version,
        version.commitment(),
        policy_pin(&fixture.policy),
        policy_pin(&environment),
        &mut stores,
        20,
        &mut budget,
    )
    .unwrap();
    let before = report.clone();
    let usage = budget.usage();
    let continuation = report.plan_continuation(&[]).unwrap();
    assert_eq!(
        continuation.replicas()[1].model().recovery,
        CellCustodyRecoveryActionV1::ReconcileThenRestore
    );
    assert_eq!(
        continuation.replicas()[1].environment().recovery,
        CellCustodyRecoveryActionV1::ReconcileThenRestore
    );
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
                        payload_multiplier: 1,
                        fixed_byte_units: 0,
                    },
                    CellCustodyRepairChargeV1 {
                        resource: [2; 32],
                        payload_multiplier: 1,
                        fixed_byte_units: 0,
                    },
                ],
            });
        }
    }
    let policy = CellCustodyRepairResourcePolicyV1 {
        version: continuation.version(),
        model_policy: continuation.model_policy(),
        environment_policy: continuation.environment_policy(),
        observed_height: continuation.observation().observed_height(),
        resources: vec![
            CellCustodyRepairResourceLimitV1 {
                resource: [1; 32],
                capacity_byte_units: 1000,
            },
            CellCustodyRepairResourceLimitV1 {
                resource: [2; 32],
                capacity_byte_units: 900,
            },
        ],
        components,
    };
    let policy_before = policy.clone();
    exercise(&continuation, &policy);
    assert_eq!(policy, policy_before);
    assert_eq!(report, before);
    assert_eq!(budget.usage(), usage);
}

#[test]
fn canonical_policy_refuses_ambiguous_order_duplicate_unknown_and_unused_pools() {
    with_partial(|_, policy| {
        assert!(policy.id().is_ok());
        let mut invalid = Vec::new();
        let mut p = policy.clone();
        p.resources.swap(0, 1);
        invalid.push(p);
        let mut p = policy.clone();
        p.resources[1] = p.resources[0].clone();
        invalid.push(p);
        let mut p = policy.clone();
        p.resources.push(CellCustodyRepairResourceLimitV1 {
            resource: [3; 32],
            capacity_byte_units: 0,
        });
        invalid.push(p);
        let mut p = policy.clone();
        p.components.swap(0, 1);
        invalid.push(p);
        let mut p = policy.clone();
        p.components[0].charges.swap(0, 1);
        invalid.push(p);
        let mut p = policy.clone();
        p.components[0].charges[1] = p.components[0].charges[0].clone();
        invalid.push(p);
        let mut p = policy.clone();
        p.components[0].charges[1].resource = [3; 32];
        invalid.push(p);
        for multiplier in [0, 1025] {
            let mut p = policy.clone();
            p.components[0].charges[0].payload_multiplier = multiplier;
            invalid.push(p);
        }
        let mut p = policy.clone();
        p.version = [0; 64];
        invalid.push(p);
        assert_eq!(invalid.len(), 10);
        for (index, p) in invalid.into_iter().enumerate() {
            assert!(p.id().is_err(), "invalid canonical policy {index}");
        }
    });
}

#[test]
fn rehashed_false_observation_and_component_pins_do_not_acquire_authority() {
    with_partial(|continuation, policy| {
        let expected = policy.id().unwrap();
        assert!(
            assess_version_custody_repair_resources(continuation, policy, [0; 32])
                .unwrap_err()
                .to_string()
                .contains("policy pin")
        );
        let mut scopes = Vec::new();
        let mut p = policy.clone();
        p.observed_height += 1;
        scopes.push(p);
        let mut p = policy.clone();
        p.version[0] ^= 0x80;
        scopes.push(p);
        let mut p = policy.clone();
        p.model_policy[0] ^= 0x80;
        scopes.push(p);
        let mut p = policy.clone();
        p.environment_policy[0] ^= 0x80;
        scopes.push(p);
        for p in scopes {
            let new_pin = p.id().unwrap();
            assert_ne!(new_pin, expected);
            assert!(
                assess_version_custody_repair_resources(continuation, &p, new_pin)
                    .unwrap_err()
                    .to_string()
                    .contains("observation scope")
            );
        }
        for field in 0..4 {
            let mut p = policy.clone();
            let component = &mut p.components[2];
            let identity = match field {
                0 => &mut component.store_id,
                1 => &mut component.operation,
                2 => &mut component.contract_commitment,
                3 => &mut component.repair_owner,
                _ => unreachable!(),
            };
            identity[0] ^= 0x80;
            let new_pin = p.id().unwrap();
            assert_ne!(new_pin, expected);
            assert!(
                assess_version_custody_repair_resources(continuation, &p, new_pin)
                    .unwrap_err()
                    .to_string()
                    .contains("original component pin")
            );
        }
    });
}

#[test]
fn checked_component_charge_and_joint_sum_overflow_refuse_original_observation() {
    with_partial(|continuation, policy| {
        let mut charge = policy.clone();
        charge.components[2].charges[0].fixed_byte_units = u64::MAX;
        assert!(assess_version_custody_repair_resources(
            continuation,
            &charge,
            charge.id().unwrap()
        )
        .unwrap_err()
        .to_string()
        .contains("charge overflow"));

        let mut joint = policy.clone();
        let payload = continuation.replicas()[1].model().component_payload_bytes;
        joint.components[2].charges[0].fixed_byte_units = u64::MAX - payload;
        assert!(
            assess_version_custody_repair_resources(continuation, &joint, joint.id().unwrap())
                .unwrap_err()
                .to_string()
                .contains("sum overflow")
        );
    });
}

#[test]
fn zero_capacity_is_a_declaration_and_repeated_assessment_never_reserves_it() {
    with_partial(|continuation, original| {
        let mut policy = original.clone();
        for resource in &mut policy.resources {
            resource.capacity_byte_units = 0;
        }
        assert_ne!(policy.id().unwrap(), original.id().unwrap());
        let expected = policy.id().unwrap();
        let first =
            assess_version_custody_repair_resources(continuation, &policy, expected).unwrap();
        let second =
            assess_version_custody_repair_resources(continuation, &policy, expected).unwrap();
        assert_eq!(first.resources(), second.resources());
        assert_eq!(first.conditional_copy_components(), 2);
        assert_eq!(first.conditional_component_payload_bytes(), 868);
        for demand in first.resources() {
            assert_eq!(demand.capacity_byte_units, 0);
            assert_eq!(demand.declared_demand_byte_units, 868);
            assert_eq!(demand.headroom_byte_units, 0);
            assert_eq!(demand.deficit_byte_units, 868);
        }
    });
}
