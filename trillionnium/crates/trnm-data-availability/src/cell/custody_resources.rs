//! Read-only joint byte-work envelopes for one actual version custody observation.
//!
//! The policy declares a finite pool and affine full-component copy costs. It
//! does not prove their physical truth, reserve that pool, reconcile an effect,
//! fund or dispatch work. Only original `ReconcileThenRestore` items contribute
//! a conditional copy envelope. Other actions and the preceding reconciliation
//! can have costs outside this declaration. No height is a wall-clock deadline.

use std::collections::{BTreeMap, BTreeSet};

use sha2::{Digest, Sha256};

use super::{
    require, CellCustodyRecoveryActionV1, CellDigestV1, CellErrorV1, CellResultV1,
    CellVersionCommitmentV1, CellVersionCustodyContinuationV1, MAX_CELL_CUSTODY_REPLICAS_V1,
};

pub const MAX_CELL_CUSTODY_REPAIR_RESOURCES_V1: usize = 64;
pub const MAX_CELL_CUSTODY_REPAIR_CHARGES_V1: usize = 8;
pub const MAX_CELL_CUSTODY_REPAIR_MULTIPLIER_V1: u16 = 1024;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum CellCustodyRepairComponentV1 {
    Model,
    Environment,
}

impl CellCustodyRepairComponentV1 {
    fn tag(self) -> u8 {
        match self {
            Self::Model => 0,
            Self::Environment => 1,
        }
    }
}

/// A byte-work pool for this declaration, never bytes/second or money. Repeated
/// assessments do not spend it. Shared physical pools must share an identifier.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellCustodyRepairResourceLimitV1 {
    pub resource: CellDigestV1,
    pub capacity_byte_units: u64,
}

/// Declared bound for one full component copy: multiplier * payload + fixed.
/// Positive syntax cannot prove that every actually consumed resource is named.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellCustodyRepairChargeV1 {
    pub resource: CellDigestV1,
    pub payload_multiplier: u16,
    pub fixed_byte_units: u64,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellCustodyRepairComponentProfileV1 {
    pub replica_index: u16,
    pub component: CellCustodyRepairComponentV1,
    pub store_id: CellDigestV1,
    pub operation: CellDigestV1,
    pub contract_commitment: CellDigestV1,
    pub repair_owner: CellDigestV1,
    /// Strict resource-id order, without repeated resource accounts.
    pub charges: Vec<CellCustodyRepairChargeV1>,
}

/// Independently pinned by the caller's resource owner. All original components
/// are mapped, including those that currently contribute no conditional copy.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellCustodyRepairResourcePolicyV1 {
    pub version: CellVersionCommitmentV1,
    pub model_policy: CellDigestV1,
    pub environment_policy: CellDigestV1,
    pub observed_height: u64,
    /// Strict resource-id order. Zero capacity is an explicit finite declaration.
    pub resources: Vec<CellCustodyRepairResourceLimitV1>,
    /// Slot order, Model then Environment for every original replica.
    pub components: Vec<CellCustodyRepairComponentProfileV1>,
}

impl CellCustodyRepairResourcePolicyV1 {
    fn validate(&self) -> CellResultV1<()> {
        require(
            self.version != [0; 64]
                && self.model_policy != [0; 32]
                && self.environment_policy != [0; 32],
            "custody resource policy identity",
        )?;
        require(
            (1..=MAX_CELL_CUSTODY_REPAIR_RESOURCES_V1).contains(&self.resources.len())
                && (2..=2 * MAX_CELL_CUSTODY_REPLICAS_V1).contains(&self.components.len())
                && self.components.len().is_multiple_of(2),
            "custody resource policy bounds",
        )?;
        let mut known = BTreeSet::new();
        let mut previous = None;
        for resource in &self.resources {
            require(
                resource.resource != [0; 32]
                    && previous.is_none_or(|prior| prior < resource.resource),
                "custody resource canonical pool",
            )?;
            known.insert(resource.resource);
            previous = Some(resource.resource);
        }
        let mut used = BTreeSet::new();
        for (index, profile) in self.components.iter().enumerate() {
            let component = if index.is_multiple_of(2) {
                CellCustodyRepairComponentV1::Model
            } else {
                CellCustodyRepairComponentV1::Environment
            };
            require(
                usize::from(profile.replica_index) == index / 2
                    && profile.component == component
                    && [
                        profile.store_id,
                        profile.operation,
                        profile.contract_commitment,
                        profile.repair_owner,
                    ]
                    .iter()
                    .all(|identity| *identity != [0; 32]),
                "custody resource canonical component",
            )?;
            require(
                (1..=MAX_CELL_CUSTODY_REPAIR_CHARGES_V1).contains(&profile.charges.len()),
                "custody resource charge bounds",
            )?;
            let mut previous = None;
            for charge in &profile.charges {
                require(
                    known.contains(&charge.resource)
                        && previous.is_none_or(|prior| prior < charge.resource)
                        && (1..=MAX_CELL_CUSTODY_REPAIR_MULTIPLIER_V1)
                            .contains(&charge.payload_multiplier),
                    "custody resource canonical charge",
                )?;
                previous = Some(charge.resource);
                used.insert(charge.resource);
            }
        }
        require(used == known, "custody resource unused pool")
    }

    pub fn id(&self) -> CellResultV1<CellDigestV1> {
        self.validate()?;
        let mut hash = Sha256::new();
        hash.update(b"trnm.cell-custody-repair-resources.v1\0");
        hash.update(self.version);
        hash.update(self.model_policy);
        hash.update(self.environment_policy);
        hash.update(self.observed_height.to_le_bytes());
        hash.update((self.resources.len() as u16).to_le_bytes());
        for resource in &self.resources {
            hash.update(resource.resource);
            hash.update(resource.capacity_byte_units.to_le_bytes());
        }
        hash.update((self.components.len() as u16).to_le_bytes());
        for profile in &self.components {
            hash.update(profile.replica_index.to_le_bytes());
            hash.update([profile.component.tag()]);
            for identity in [
                profile.store_id,
                profile.operation,
                profile.contract_commitment,
                profile.repair_owner,
            ] {
                hash.update(identity);
            }
            hash.update((profile.charges.len() as u16).to_le_bytes());
            for charge in &profile.charges {
                hash.update(charge.resource);
                hash.update(charge.payload_multiplier.to_le_bytes());
                hash.update(charge.fixed_byte_units.to_le_bytes());
            }
        }
        Ok(hash.finalize().into())
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellCustodyRepairResourceDemandV1 {
    pub resource: CellDigestV1,
    pub capacity_byte_units: u64,
    pub declared_demand_byte_units: u64,
    pub headroom_byte_units: u64,
    pub deficit_byte_units: u64,
}

/// Historical, conditional arithmetic only. Both borrowed inputs remain
/// available so unknown/expired actions and original terms cannot disappear
/// behind zero demand. This object grants no resource or storage capability.
#[derive(Debug)]
pub struct CellVersionCustodyRepairEnvelopeV1<'a, 'report> {
    continuation: &'a CellVersionCustodyContinuationV1<'report>,
    policy: &'a CellCustodyRepairResourcePolicyV1,
    policy_id: CellDigestV1,
    resources: Vec<CellCustodyRepairResourceDemandV1>,
    conditional_copy_components: usize,
    conditional_component_payload_bytes: u64,
    other_unresolved_recovery_components: usize,
}

impl<'report> CellVersionCustodyRepairEnvelopeV1<'_, 'report> {
    pub fn continuation(&self) -> &CellVersionCustodyContinuationV1<'report> {
        self.continuation
    }

    pub fn policy(&self) -> &CellCustodyRepairResourcePolicyV1 {
        self.policy
    }

    pub fn policy_id(&self) -> CellDigestV1 {
        self.policy_id
    }

    pub fn resources(&self) -> &[CellCustodyRepairResourceDemandV1] {
        &self.resources
    }

    pub fn conditional_copy_components(&self) -> usize {
        self.conditional_copy_components
    }

    /// Sum of independently charged complete components, never the TCV union
    /// and never an assertion that these bytes are all physically missing.
    pub fn conditional_component_payload_bytes(&self) -> u64 {
        self.conditional_component_payload_bytes
    }

    /// Counts only the original recovery actions other than None and
    /// ReconcileThenRestore. Renewal duties are not counted or costed here;
    /// even two zero component counts cannot mean all continuation work is done.
    pub fn other_unresolved_recovery_components(&self) -> usize {
        self.other_unresolved_recovery_components
    }
}

/// Account one original paired observation against one finite declared pool.
/// `expected_policy` comes from the resource owner, not a supplying peer. All
/// arithmetic is checked and local; refusal leaves both original inputs intact.
/// Independent calls can still declare the same pool and are not reservations.
pub fn assess_version_custody_repair_resources<'a, 'report>(
    continuation: &'a CellVersionCustodyContinuationV1<'report>,
    policy: &'a CellCustodyRepairResourcePolicyV1,
    expected_policy: CellDigestV1,
) -> CellResultV1<CellVersionCustodyRepairEnvelopeV1<'a, 'report>> {
    let policy_id = policy.id()?;
    require(policy_id == expected_policy, "custody resource policy pin")?;
    require(
        policy.version == continuation.version()
            && policy.model_policy == continuation.model_policy()
            && policy.environment_policy == continuation.environment_policy()
            && policy.observed_height == continuation.observation().observed_height()
            && policy.components.len() == 2 * continuation.replicas().len(),
        "custody resource observation scope",
    )?;
    let indices: BTreeMap<_, _> = policy
        .resources
        .iter()
        .enumerate()
        .map(|(index, resource)| (resource.resource, index))
        .collect();
    let mut resources: Vec<_> = policy
        .resources
        .iter()
        .map(|resource| CellCustodyRepairResourceDemandV1 {
            resource: resource.resource,
            capacity_byte_units: resource.capacity_byte_units,
            declared_demand_byte_units: 0,
            headroom_byte_units: 0,
            deficit_byte_units: 0,
        })
        .collect();
    let mut conditional_copy_components = 0;
    let mut conditional_component_payload_bytes = 0_u64;
    let mut other_unresolved_recovery_components = 0;
    for (slot, replica) in continuation.replicas().iter().enumerate() {
        for (offset, (item, observation)) in [
            (replica.model(), replica.model_observation()),
            (replica.environment(), replica.environment_observation()),
        ]
        .into_iter()
        .enumerate()
        {
            let profile = &policy.components[2 * slot + offset];
            require(
                profile.replica_index == replica.replica_index()
                    && profile.store_id == item.store_id
                    && profile.operation == item.operation
                    && profile.contract_commitment == observation.pin.contract_commitment
                    && profile.repair_owner == item.repair_owner,
                "custody resource original component pin",
            )?;
            match item.recovery {
                CellCustodyRecoveryActionV1::None => continue,
                CellCustodyRecoveryActionV1::ReconcileThenRestore => {}
                _ => {
                    other_unresolved_recovery_components += 1;
                    continue;
                }
            }
            conditional_copy_components += 1;
            conditional_component_payload_bytes = conditional_component_payload_bytes
                .checked_add(item.component_payload_bytes)
                .ok_or(CellErrorV1::Invalid("custody resource payload overflow"))?;
            for charge in &profile.charges {
                let cost = item
                    .component_payload_bytes
                    .checked_mul(u64::from(charge.payload_multiplier))
                    .and_then(|value| value.checked_add(charge.fixed_byte_units))
                    .ok_or(CellErrorV1::Invalid("custody resource charge overflow"))?;
                let index = *indices
                    .get(&charge.resource)
                    .ok_or(CellErrorV1::Invalid("custody resource missing pool"))?;
                resources[index].declared_demand_byte_units = resources[index]
                    .declared_demand_byte_units
                    .checked_add(cost)
                    .ok_or(CellErrorV1::Invalid("custody resource sum overflow"))?;
            }
        }
    }
    for resource in &mut resources {
        resource.headroom_byte_units = resource
            .capacity_byte_units
            .saturating_sub(resource.declared_demand_byte_units);
        resource.deficit_byte_units = resource
            .declared_demand_byte_units
            .saturating_sub(resource.capacity_byte_units);
    }
    Ok(CellVersionCustodyRepairEnvelopeV1 {
        continuation,
        policy,
        policy_id,
        resources,
        conditional_copy_components,
        conditional_component_payload_bytes,
        other_unresolved_recovery_components,
    })
}
