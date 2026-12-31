//! Bind the existing TCA1 owner to a separately provisioned checkpoint custodian.
//! This is a recovery-before-compute barrier, not task, FinalUse or payment authority.

use std::{error::Error, fmt};
use trnm_checkpoint_store::{
    cell_adoption_floor_v1::{
        CellAdoptionFloorNamespaceV1, CellAdoptionFloorV1, UnixCellAdoptionFloorStoreV1,
    },
    ExternalCheckpointAuthorityErrorV2,
};
use trnm_checkpoint_types::CellAdoptionFloorDecodeErrorV1;
use trnm_data_availability::cell::{
    CellAdoptionOwnerV1, CellAdoptionSnapshotV1, CellAdoptionUseV1, CellErrorV1,
};

#[derive(Debug)]
pub enum CellAdoptionFloorBindingErrorV1 {
    Owner(CellErrorV1),
    Store(ExternalCheckpointAuthorityErrorV2),
    Carrier(CellAdoptionFloorDecodeErrorV1),
    NotEnrolled,
    NotInitial,
    SnapshotMismatch,
    RequestNotObserved,
    ReceiptIsNotCurrent,
    /// A local decision is already committed. The external CAS may also have
    /// committed despite this error. Retry reconciliation with the ORIGINAL ID.
    AdvanceUnconfirmed(ExternalCheckpointAuthorityErrorV2),
}
impl fmt::Display for CellAdoptionFloorBindingErrorV1 {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "cell adoption recovery barrier: {self:?}")
    }
}
impl Error for CellAdoptionFloorBindingErrorV1 {}

/// Concrete Unix custodian and independently configured immutable namespace.
/// Configuring a socket is not authentication or independent fault-domain custody.
/// Only the protected TCA1 owner may submit advancement for this namespace.
#[derive(Clone, Debug)]
pub struct CellAdoptionFloorBindingV1 {
    namespace: CellAdoptionFloorNamespaceV1,
    client: UnixCellAdoptionFloorStoreV1,
}
impl CellAdoptionFloorBindingV1 {
    pub fn new(
        namespace: CellAdoptionFloorNamespaceV1,
        client: UnixCellAdoptionFloorStoreV1,
    ) -> Self {
        Self { namespace, client }
    }
    pub const fn namespace(&self) -> CellAdoptionFloorNamespaceV1 {
        self.namespace
    }

    fn carry(
        &self,
        snapshot: &CellAdoptionSnapshotV1,
    ) -> Result<CellAdoptionFloorV1, CellAdoptionFloorBindingErrorV1> {
        CellAdoptionFloorV1::from_tas1(self.namespace, &snapshot.encode())
            .map_err(CellAdoptionFloorBindingErrorV1::Carrier)
    }

    /// Obtain the actual retained TAS1 floor for CellAdoptionOwnerV1::open.
    /// Missing/offline custody refuses; it never falls back to the local DB or
    /// its sibling files and never enrolls a replacement namespace.
    pub fn load_recovery_floor(
        &self,
    ) -> Result<CellAdoptionSnapshotV1, CellAdoptionFloorBindingErrorV1> {
        let value = self
            .client
            .load_checked(self.namespace)
            .map_err(CellAdoptionFloorBindingErrorV1::Store)?
            .ok_or(CellAdoptionFloorBindingErrorV1::NotEnrolled)?;
        CellAdoptionSnapshotV1::decode(&value.encode_tas1())
            .map_err(CellAdoptionFloorBindingErrorV1::Owner)
    }

    /// Explicit enrollment of a real audited initial TCA1 owner. This must be
    /// chosen only during first provisioning, never because recovery is missing.
    /// The checkpoint daemon itself must already be explicitly provisioned.
    pub fn enroll_initial(
        &self,
        owner: &mut CellAdoptionOwnerV1,
    ) -> Result<(), CellAdoptionFloorBindingErrorV1> {
        let snapshot = owner
            .snapshot()
            .map_err(CellAdoptionFloorBindingErrorV1::Owner)?;
        let initial = self.carry(&snapshot)?;
        if !initial.is_initial() {
            return Err(CellAdoptionFloorBindingErrorV1::NotInitial);
        }
        match self
            .client
            .load_checked(self.namespace)
            .map_err(CellAdoptionFloorBindingErrorV1::Store)?
        {
            Some(value) if value == initial => Ok(()),
            None => self
                .client
                .compare_and_advance_checked(None, initial)
                .map_err(CellAdoptionFloorBindingErrorV1::AdvanceUnconfirmed),
            _ => Err(CellAdoptionFloorBindingErrorV1::SnapshotMismatch),
        }
    }

    /// Reconcile one exact ALREADY COMMITTED decision using its original ID.
    ///
    /// The real owner audits the persisted receipt first. Only a current receipt
    /// may advance its exact before to after. No decision, request ID, rollback,
    /// or multiple-record catch-up is synthesized. None means unobserved in one
    /// committed read snapshot, not cancellation; an in-flight writer may commit.
    /// Keep the original ID and exact original request for any decide retry.
    ///
    /// A returned snapshot is an observation. Actual use still performs a fresh
    /// load under the TCA1 writer reservation, plus the caller's original guards.
    pub fn reconcile_committed(
        &self,
        owner: &mut CellAdoptionOwnerV1,
        request_id: [u8; 32],
    ) -> Result<CellAdoptionSnapshotV1, CellAdoptionFloorBindingErrorV1> {
        use CellAdoptionFloorBindingErrorV1 as E;
        let view = owner.query_receipt_view(request_id).map_err(E::Owner)?;
        let receipt = view.receipt().ok_or(E::RequestNotObserved)?;
        if receipt.after() != view.observed_snapshot() {
            return Err(E::ReceiptIsNotCurrent);
        }
        let before = self.carry(receipt.before())?;
        let after = self.carry(receipt.after())?;
        let current = self
            .client
            .load_checked(self.namespace)
            .map_err(E::Store)?
            .ok_or(E::NotEnrolled)?;
        if current == after {
            return Ok(receipt.after().clone());
        }
        if current != before {
            return Err(E::SnapshotMismatch);
        }
        self.client
            .compare_and_advance_checked(Some(before), after)
            .map_err(E::AdvanceUnconfirmed)?;
        Ok(receipt.after().clone())
    }

    /// Used inside the real selected-owner transaction, before parsing or model
    /// computation. The complete TAS1 value, not just a revision or model root,
    /// must equal the separately retained custodian state.
    pub(crate) fn require_current(
        &self,
        snapshot: &CellAdoptionSnapshotV1,
    ) -> Result<(), CellAdoptionFloorBindingErrorV1> {
        let expected = self.carry(snapshot)?;
        match self
            .client
            .load_checked(self.namespace)
            .map_err(CellAdoptionFloorBindingErrorV1::Store)?
        {
            Some(current) if current == expected => Ok(()),
            None => Err(CellAdoptionFloorBindingErrorV1::NotEnrolled),
            _ => Err(CellAdoptionFloorBindingErrorV1::SnapshotMismatch),
        }
    }
}

/// Required selected-readout input; there is no optional/no-op recovery check.
/// Both fields are comparison/configuration inputs. They do not authenticate the
/// caller, grant native task authorization or create a FinalUse capability.
pub struct PftAdoptionUseV1<'a> {
    pub selection: CellAdoptionUseV1<'a>,
    pub recovery: &'a CellAdoptionFloorBindingV1,
}
