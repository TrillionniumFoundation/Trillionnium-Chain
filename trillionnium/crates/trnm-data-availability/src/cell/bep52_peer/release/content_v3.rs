//! Opt-in complete model/environment acquisition under an independent TCV2
//! content root. One owner retains all original network and read reservations.
//! This observes declared bytes; it does not select CURRENT or grant FinalUse.

use super::*;
use crate::cell::{
    fetch_cell_bep52_storage_parallel_with_content_v2, CellBep52StorageParallelFetchReportV1,
    CellContentReadSessionV2, CellManifestV1, CellVersionContentV2, VerifiedCellVersionContentV2,
    MAX_CELL_VERSION_MANIFESTS_V1,
};

pub const CELL_BEP52_RELEASE_CONTENT_PROFILE_V3: &str = "cell-bep52-complete-release-content-v3";
const MAX_MEMBER_ATTEMPTS: u64 = 8 * MAX_CELL_VERSION_MANIFESTS_V1 as u64;
const MAX_MEMBER_SCAN_BYTES: u64 = 16 * MAX_CELL_BEP52_RELEASE_PAYLOAD_V2;
const MAX_MEMBER_SCAN_CHUNKS: u64 = 16 * MAX_CELL_BEP52_RELEASE_CHUNKS_V2;

/// The exact complete TCV1 transport plan joined to the complete TCV2 root.
/// The expected V3 commitment must come independently from the real owner;
/// neither a peer's declarations nor a consumer's cache chooses that pin.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellBep52ReleaseContentPlanV3 {
    transport: CellBep52ReleasePlanV2,
    content: CellVersionContentV2,
}

impl CellBep52ReleaseContentPlanV3 {
    pub fn new(
        content: CellVersionContentV2,
        expected: &CellVersionLoaderContextV1<'_>,
        bindings: Vec<CellBep52StorageBindingV2>,
    ) -> CellResultV1<Self> {
        content.validate()?;
        let transport = CellBep52ReleasePlanV2::new(content.version().clone(), expected, bindings)?;
        Ok(Self { transport, content })
    }

    pub fn transport(&self) -> &CellBep52ReleasePlanV2 {
        &self.transport
    }

    pub fn content(&self) -> &CellVersionContentV2 {
        &self.content
    }

    /// Fresh local namespace: no old signed field, wire format or persisted
    /// schema is reinterpreted. Both component commitments are fixed 64 bytes.
    pub fn commitment(&self) -> [u8; 64] {
        let mut hash = Sha512::new();
        hash.update(b"TRNM/Cell/Bep52CompleteReleaseContent/v3\0");
        hash.update(self.transport.commitment());
        hash.update(self.content.commitment());
        hash.finalize().into()
    }
}

/// Cumulative admission for one V3 owner. `release` preserves every V2 cap.
/// Each member attempt reserves two explicit cache payload passes, even on a
/// cache hit or failure. These are not physical disk, RSS or CPU measurements.
#[derive(Clone, Copy, Debug)]
pub struct CellBep52ReleaseContentLimitsV3 {
    pub release: CellBep52ReleaseLimitsV2,
    pub max_member_attempts: u64,
    pub max_member_scan_bytes: u64,
    pub max_member_scan_chunks: u64,
}

impl CellBep52ReleaseContentLimitsV3 {
    fn validate(&self, plan: &CellBep52ReleaseContentPlanV3) -> CellResultV1<()> {
        self.release.validate()?;
        require(
            (plan.transport.bindings.len() as u64..=MAX_MEMBER_ATTEMPTS)
                .contains(&self.max_member_attempts)
                && (2 * plan.transport.payload_bytes..=MAX_MEMBER_SCAN_BYTES)
                    .contains(&self.max_member_scan_bytes)
                && (2 * plan.transport.chunks..=MAX_MEMBER_SCAN_CHUNKS)
                    .contains(&self.max_member_scan_chunks),
            "BEP52 content complete member-work admission",
        )
    }
}

#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
pub struct CellBep52ReleaseContentMemberUsageV3 {
    pub attempts: u64,
    pub reserved_scan_bytes: u64,
    pub reserved_scan_chunks: u64,
    /// Accepted member observations, not complete-version readbacks.
    pub completed: u64,
}

/// Unforgeable observation from an actual complete scan, tied to this owner
/// instance. The public operation ID alone is not an instance identity.
pub struct CellBep52ReleaseContentReadbackV3<'a> {
    verified: VerifiedCellVersionContentV2<'a>,
    plan: [u8; 64],
    operation: CellDigestV1,
    #[cfg_attr(not(target_os = "linux"), allow(dead_code))]
    owner: Arc<()>,
    usage: CellBep52ReleaseReadUsageV2,
}

impl<'a> CellBep52ReleaseContentReadbackV3<'a> {
    pub fn verified_content(&self) -> &VerifiedCellVersionContentV2<'a> {
        &self.verified
    }

    pub fn plan_commitment(&self) -> [u8; 64] {
        self.plan
    }

    pub fn operation_id(&self) -> CellDigestV1 {
        self.operation
    }

    pub fn readback_usage(&self) -> &CellBep52ReleaseReadUsageV2 {
        &self.usage
    }
}

/// Non-cloneable, explicit opt-in owner. The private V2 object supplies one
/// original transport state only; its legacy member/readback methods are not
/// exposed. The only spendable final-scan ledger is `readback` below.
pub struct CellBep52ReleaseContentSessionV3<'a> {
    plan: &'a CellBep52ReleaseContentPlanV3,
    commitment: [u8; 64],
    transport: CellBep52ReleaseSessionV2<'a>,
    pinned: PinnedCellVersionContentV2<'a>,
    limits: CellBep52ReleaseContentLimitsV3,
    members: CellBep52ReleaseContentMemberUsageV3,
    readback: CellContentReadSessionV2,
    completed_readbacks: u64,
    identity: Arc<()>,
}

impl<'a> CellBep52ReleaseContentSessionV3<'a> {
    pub fn new(
        operation: CellDigestV1,
        plan: &'a CellBep52ReleaseContentPlanV3,
        expected_plan: [u8; 64],
        expected: &CellVersionLoaderContextV1<'_>,
        limits: CellBep52ReleaseContentLimitsV3,
    ) -> CellResultV1<Self> {
        require(operation != [0; 32], "BEP52 content operation")?;
        require(
            expected_plan != [0; 64] && plan.commitment() == expected_plan,
            "BEP52 content independent complete plan pin",
        )?;
        let pinned = plan
            .content
            .pin_for_owner(expected, plan.content.commitment())?;
        limits.validate(plan)?;
        let transport = CellBep52ReleaseSessionV2::new(
            operation,
            &plan.transport,
            plan.transport.commitment(),
            expected,
            limits.release,
        )?;
        let readback = CellContentReadSessionV2::new(
            CellReleaseLimitsV1 {
                max_payload_bytes: limits.release.max_readback_bytes,
                max_chunks: limits.release.max_readback_chunks,
                deadline: limits.release.deadline,
            },
            limits.release.max_readback_attempts as u32,
        )?;
        Ok(Self {
            plan,
            commitment: expected_plan,
            transport,
            pinned,
            limits,
            members: CellBep52ReleaseContentMemberUsageV3::default(),
            readback,
            completed_readbacks: 0,
            identity: Arc::new(()),
        })
    }

    pub fn usage(&self) -> &CellBep52PeerUsageV1 {
        self.transport.usage()
    }

    pub fn member_usage(&self) -> CellBep52ReleaseContentMemberUsageV3 {
        self.members
    }

    pub fn readback_usage(&self) -> CellBep52ReleaseReadUsageV2 {
        let usage = self.readback.usage();
        CellBep52ReleaseReadUsageV2 {
            reserved_bytes: usage.reserved_payload_bytes,
            reserved_chunks: usage.reserved_chunks,
            attempts: u64::from(usage.attempted_scans),
            completed: self.completed_readbacks,
        }
    }

    pub fn operation_id(&self) -> CellDigestV1 {
        self.transport.operation_id()
    }

    pub fn deadline(&self) -> Instant {
        self.limits.release.deadline
    }

    pub fn cancellation_handle(&self) -> Arc<AtomicBool> {
        self.transport.cancellation_handle()
    }

    pub fn refusals(&self) -> &[(SocketAddr, String)] {
        self.transport.refusals()
    }

    /// `expected` is a caller-supplied current view, not a live registry query.
    fn current(
        &mut self,
        pin: [u8; 64],
        expected: &CellVersionLoaderContextV1<'_>,
    ) -> CellResultV1<()> {
        self.transport.session.check(self.limits.release.deadline)?;
        require(
            pin == self.commitment,
            "BEP52 content current complete plan pin",
        )?;
        self.plan.content.version().verify_for_loader(expected)
    }

    fn reserve_member(&mut self, index: usize) -> CellResultV1<()> {
        let binding = self
            .plan
            .transport
            .bindings
            .get(index)
            .ok_or(CellErrorV1::Invalid("BEP52 content member index"))?;
        let bytes = binding
            .manifest()
            .size()
            .checked_mul(2)
            .ok_or(CellErrorV1::Invalid("BEP52 content member byte overflow"))?;
        let chunks = (binding.manifest().chunks().len() as u64)
            .checked_mul(2)
            .ok_or(CellErrorV1::Invalid("BEP52 content member chunk overflow"))?;
        require(
            self.members.attempts < self.limits.max_member_attempts
                && bytes <= self.limits.max_member_scan_bytes - self.members.reserved_scan_bytes
                && chunks <= self.limits.max_member_scan_chunks - self.members.reserved_scan_chunks,
            "BEP52 content remaining member-work budget",
        )?;
        // All admission checks precede mutation and the first cache/socket I/O.
        self.members.attempts += 1;
        self.members.reserved_scan_bytes += bytes;
        self.members.reserved_scan_chunks += chunks;
        Ok(())
    }

    pub fn fetch_member_parallel(
        &mut self,
        store: &CellStoreV1,
        index: usize,
        expected_plan: [u8; 64],
        expected: &CellVersionLoaderContextV1<'_>,
        peers: CellBep52ReleaseParallelPeersV1<'_>,
    ) -> CellResultV1<CellBep52StorageParallelFetchReportV1> {
        self.current(expected_plan, expected)?;
        self.reserve_member(index)?;
        let result = fetch_cell_bep52_storage_parallel_with_content_v2(
            store,
            &self.plan.transport.bindings[index],
            &self.pinned,
            peers.endpoints,
            peers.local_peer_id,
            peers.policy,
            &mut self.transport.session,
        );
        self.current(expected_plan, expected)?;
        let report = result?;
        self.members.completed += 1;
        Ok(report)
    }

    /// Always re-read the entire canonical model/environment union. Actual
    /// bytes receive both the original BEP52 check and TCV2 checks in one pass.
    /// Failure retains the complete reservation; budget refusal precedes I/O.
    pub fn verify_complete(
        &mut self,
        store: &CellStoreV1,
        expected_plan: [u8; 64],
        expected: &CellVersionLoaderContextV1<'_>,
    ) -> CellResultV1<CellBep52ReleaseContentReadbackV3<'a>> {
        self.verify_complete_observed(store, expected_plan, expected, &mut |_, _, _| Ok(()))
    }

    // The additional observer only adds a refusal. Tests use actual checked
    // bytes here to cause cancellation/deadline faults after real progress.
    fn verify_complete_observed(
        &mut self,
        store: &CellStoreV1,
        expected_plan: [u8; 64],
        expected: &CellVersionLoaderContextV1<'_>,
        observed: &mut impl FnMut(&CellManifestV1, usize, &[u8]) -> CellResultV1<()>,
    ) -> CellResultV1<CellBep52ReleaseContentReadbackV3<'a>> {
        self.current(expected_plan, expected)?;
        let used = self.readback.usage();
        let limits = self.limits.release;
        require(
            u64::from(used.attempted_scans) < limits.max_readback_attempts
                && self.plan.transport.payload_bytes
                    <= limits.max_readback_bytes - used.reserved_payload_bytes
                && self.plan.transport.chunks <= limits.max_readback_chunks - used.reserved_chunks,
            "BEP52 content remaining full readback budget",
        )?;
        let content: &'a CellVersionContentV2 = &self.plan.content;
        let bindings = &self.plan.transport.bindings;
        let mut validate = |manifest: &CellManifestV1, index: usize, bytes: &[u8]| {
            let position = bindings
                .binary_search_by_key(&manifest.id(), CellBep52StorageBindingV2::manifest_id)
                .map_err(|_| CellErrorV1::Invalid("BEP52 content undeclared readback member"))?;
            let binding = &bindings[position];
            require(
                binding.manifest() == manifest,
                "BEP52 content exact readback manifest",
            )?;
            binding.verify_storage_chunk(index as u32, bytes)?;
            observed(manifest, index, bytes)
        };
        let session = &mut self.transport.session;
        let verified = content.verify_cached_validated_controlled(
            store,
            expected,
            content.commitment(),
            &mut self.readback,
            &mut || session.check(limits.deadline),
            &mut validate,
        )?;
        self.current(expected_plan, expected)?;
        self.completed_readbacks += 1;
        Ok(CellBep52ReleaseContentReadbackV3 {
            verified,
            plan: self.commitment,
            operation: self.operation_id(),
            owner: Arc::clone(&self.identity),
            usage: self.readback_usage(),
        })
    }

    /// Bind this owner's real complete scan to both actual immutable bundles.
    /// Snapshot creation/admission and FinalUse remain with their real owner.
    #[cfg(target_os = "linux")]
    pub fn verify_sealed_version<'sealed, 'model, 'environment>(
        &mut self,
        readback: &CellBep52ReleaseContentReadbackV3<'a>,
        model: &'sealed crate::cell::CellSealedLoaderBundleV1<'model>,
        environment: &'sealed crate::cell::CellSealedLoaderBundleV1<'environment>,
        expected_plan: [u8; 64],
        expected: &CellVersionLoaderContextV1<'_>,
    ) -> CellResultV1<VerifiedCellBep52ReleaseSealedContentV3<'sealed, 'model, 'environment>>
    where
        'a: 'sealed,
    {
        self.current(expected_plan, expected)?;
        require(
            Arc::ptr_eq(&self.identity, &readback.owner)
                && readback.plan == self.commitment
                && readback.operation == self.operation_id(),
            "BEP52 content readback owner instance",
        )?;
        let deadline = self.deadline();
        let content: &'a CellVersionContentV2 = &self.plan.content;
        let session = &mut self.transport.session;
        let version = content.verify_sealed_version_controlled(
            model,
            environment,
            expected,
            content.commitment(),
            deadline,
            &mut || session.check(deadline),
        )?;
        self.current(expected_plan, expected)?;
        Ok(VerifiedCellBep52ReleaseSealedContentV3 {
            version,
            plan: self.commitment,
            operation: self.operation_id(),
        })
    }
}

/// Holds the exact two sealed objects, not paths to reopen or public metadata.
#[cfg(target_os = "linux")]
pub struct VerifiedCellBep52ReleaseSealedContentV3<'a, 'model, 'environment> {
    version: crate::cell::VerifiedCellSealedVersionContentV2<'a, 'model, 'environment>,
    plan: [u8; 64],
    operation: CellDigestV1,
}

#[cfg(target_os = "linux")]
impl<'a, 'model, 'environment> VerifiedCellBep52ReleaseSealedContentV3<'a, 'model, 'environment> {
    pub fn sealed_version(
        &self,
    ) -> &crate::cell::VerifiedCellSealedVersionContentV2<'a, 'model, 'environment> {
        &self.version
    }

    pub fn plan_commitment(&self) -> [u8; 64] {
        self.plan
    }

    pub fn operation_id(&self) -> CellDigestV1 {
        self.operation
    }
}

#[cfg(test)]
mod tests;
