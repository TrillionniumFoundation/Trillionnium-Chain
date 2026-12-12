use std::{
    error::Error as StdError,
    fmt,
    fs::File,
    path::PathBuf,
    sync::{
        Arc,
        atomic::{AtomicBool, Ordering},
    },
    time::{Duration, Instant, SystemTime, UNIX_EPOCH},
};

use codex_hepta_learning_artifacts::{
    ArtifactKind, ArtifactOwnerCurrentReaderV1, ArtifactOwnerHostError, ArtifactOwnerTrustV1,
    ArtifactSelectionTrustV1, ArtifactSelectionVerifierV1, PinnedCandidateLoadError,
    RegistrySnapshotReceipt, RevalidatingCandidate, SignedArtifactSelectionV1,
    SignedCurrentArtifactHeadV1, VerifiedCurrentRegistryViewV1, load_selected_candidate,
};
use codex_hepta_types::Digest32;
use trnm_data_availability::cell::{
    CellBep52PeerUsageV1, CellBep52ReleaseContentLimitsV3, CellBep52ReleaseContentMemberUsageV3,
    CellBep52ReleaseContentPlanV3, CellBep52ReleaseContentReadbackV3,
    CellBep52ReleaseContentSessionV3, CellBep52ReleaseParallelPeersV1, CellBep52ReleaseReadUsageV2,
    CellBep52StorageParallelFetchReportV1, CellErrorV1, CellLoaderContextV1, CellStoreV1,
    CellVersionLoaderContextV1,
};
#[cfg(target_os = "linux")]
use trnm_data_availability::cell::{
    CellSealedLoaderBundleV1, VerifiedCellBep52ReleaseSealedContentV3,
};

use crate::{
    DESCRIPTOR_BYTES_V1, HeptaSelectedCellSourceDescriptorV1, SourceResultV1,
    selected_cell_source_compatibility_v1,
};

#[derive(Debug)]
pub enum SelectedCellSourceErrorV1 {
    Closed,
    NotAdmitted,
    AdmissionAlreadyAttempted,
    Cancelled,
    Deadline,
    Clock,
    CurrentQueryBudget,
    ForeignReadback,
    Descriptor(&'static str),
    Source { stage: &'static str, detail: String },
    Transport(String),
}
impl SelectedCellSourceErrorV1 {
    pub(crate) fn transport(error: CellErrorV1) -> Self {
        Self::Transport(error.to_string())
    }
    fn source(stage: &'static str, error: impl fmt::Display) -> Self {
        Self::Source {
            stage,
            detail: error.to_string(),
        }
    }
}
impl fmt::Display for SelectedCellSourceErrorV1 {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "{self:?}")
    }
}
impl StdError for SelectedCellSourceErrorV1 {}
type Error = SelectedCellSourceErrorV1;

/// This is independently trusted host configuration, not data supplied by a
/// peer. The concrete Hepta verifier authenticates the actual files against it.
pub struct SelectedCellSourceConfigV1 {
    pub owner_root: PathBuf,
    pub owner_trust: ArtifactOwnerTrustV1,
    pub required_current_head: SignedCurrentArtifactHeadV1,
    pub selector_trust: ArtifactSelectionTrustV1,
}

#[derive(Clone, Copy, Debug)]
pub struct SelectedCellSourceLimitsV1 {
    max_current_queries: u64,
}
impl SelectedCellSourceLimitsV1 {
    /// Three invocations are needed for initial open, view, and post-load view.
    /// This counts public reader calls, not the reader's internal filesystem I/O.
    pub fn new(max_current_queries: u64) -> SourceResultV1<Self> {
        if !(3..=8192).contains(&max_current_queries) {
            return Err(Error::CurrentQueryBudget);
        }
        Ok(Self {
            max_current_queries,
        })
    }
    pub fn for_release(
        release: &CellBep52ReleaseContentLimitsV3,
        sealed_attempts: u64,
    ) -> SourceResultV1<Self> {
        let operations = release
            .max_member_attempts
            .checked_add(release.release.max_readback_attempts)
            .and_then(|n| n.checked_add(sealed_attempts))
            .ok_or(Error::CurrentQueryBudget)?;
        Self::new(
            operations
                .checked_mul(2)
                .and_then(|n| n.checked_add(3))
                .ok_or(Error::CurrentQueryBudget)?,
        )
    }
    pub fn max_current_queries(&self) -> u64 {
        self.max_current_queries
    }
}

#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
pub struct SelectedCellSourceUsageV1 {
    pub current_queries: u64,
    pub successful_queries: u64,
    pub failed_queries: u64,
    pub current_query_elapsed: Duration,
    pub returned_members: u64,
    pub returned_readbacks: u64,
    pub returned_sealed: u64,
}

/// Public diagnostic data, explicitly not an authorization or a token factory.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct SelectedCellSourceObservationV1 {
    receipt: RegistrySnapshotReceipt,
    witness: Digest32,
    trust: Digest32,
    selection: Digest32,
    raw_descriptor: Digest32,
    plan: [u8; 64],
}
impl SelectedCellSourceObservationV1 {
    pub fn receipt(&self) -> RegistrySnapshotReceipt {
        self.receipt
    }
    pub fn witness_digest(&self) -> Digest32 {
        self.witness
    }
    pub fn trust_digest(&self) -> Digest32 {
        self.trust
    }
    pub fn selection_digest(&self) -> Digest32 {
        self.selection
    }
    pub fn raw_descriptor_digest(&self) -> Digest32 {
        self.raw_descriptor
    }
    pub fn plan_commitment(&self) -> [u8; 64] {
        self.plan
    }

    fn matches_view(&self, view: &VerifiedCurrentRegistryViewV1) -> bool {
        self.receipt == view.receipt()
            && self.witness == view.witness_digest()
            && self.trust == view.trust_digest()
    }
}

struct SourceBinding {
    reader: Arc<ArtifactOwnerCurrentReaderV1>,
    verifier: ArtifactSelectionVerifierV1,
    selection: SignedArtifactSelectionV1,
    candidate: RevalidatingCandidate,
    observation: SelectedCellSourceObservationV1,
}

/// Non-cloneable operation retaining one absolute deadline and one source
/// ledger even if admission fails. `new` performs no owner-store or payload I/O.
/// `admit_source` is one-shot; all loaded-data operations require its success.
pub struct SelectedCellSourceOwnerV1<'plan> {
    plan: &'plan CellBep52ReleaseContentPlanV3,
    operation: [u8; 32],
    model: CellLoaderContextV1,
    environment: CellLoaderContextV1,
    version: [u8; 64],
    release_limits: CellBep52ReleaseContentLimitsV3,
    source_limits: SelectedCellSourceLimitsV1,
    usage: SelectedCellSourceUsageV1,
    last_wall_time: Option<u64>,
    admission_attempted: bool,
    closed: bool,
    binding: Option<SourceBinding>,
    session: Option<CellBep52ReleaseContentSessionV3<'plan>>,
    identity: Arc<()>,
}

impl<'plan> SelectedCellSourceOwnerV1<'plan> {
    pub fn new(
        operation: [u8; 32],
        plan: &'plan CellBep52ReleaseContentPlanV3,
        expected: &CellVersionLoaderContextV1<'_>,
        release_limits: CellBep52ReleaseContentLimitsV3,
        source_limits: SelectedCellSourceLimitsV1,
    ) -> SourceResultV1<Self> {
        let now = Instant::now();
        if operation == [0; 32] {
            return Err(Error::Descriptor("operation identity"));
        }
        if release_limits.release.deadline <= now
            || release_limits.release.deadline.duration_since(now) > Duration::from_secs(86_400)
        {
            return Err(Error::Deadline);
        }
        plan.content()
            .version()
            .verify_for_loader(expected)
            .map_err(Error::transport)?;
        HeptaSelectedCellSourceDescriptorV1::from_plan(plan)?;
        Ok(Self {
            plan,
            operation,
            model: expected.model.clone(),
            environment: expected.environment.clone(),
            version: expected.commitment,
            release_limits,
            source_limits,
            usage: SelectedCellSourceUsageV1::default(),
            last_wall_time: None,
            admission_attempted: false,
            closed: false,
            binding: None,
            session: None,
            identity: Arc::new(()),
        })
    }

    pub fn deadline(&self) -> Instant {
        self.release_limits.release.deadline
    }
    pub fn source_usage(&self) -> SelectedCellSourceUsageV1 {
        self.usage
    }
    pub fn is_closed(&self) -> bool {
        self.closed
    }
    pub fn observation(&self) -> Option<&SelectedCellSourceObservationV1> {
        self.session.as_ref()?;
        self.binding.as_ref().map(|b| &b.observation)
    }
    pub fn transport_usage(&self) -> Option<&CellBep52PeerUsageV1> {
        self.session
            .as_ref()
            .map(CellBep52ReleaseContentSessionV3::usage)
    }
    pub fn member_usage(&self) -> Option<CellBep52ReleaseContentMemberUsageV3> {
        self.session
            .as_ref()
            .map(CellBep52ReleaseContentSessionV3::member_usage)
    }
    pub fn readback_usage(&self) -> Option<CellBep52ReleaseReadUsageV2> {
        self.session
            .as_ref()
            .map(CellBep52ReleaseContentSessionV3::readback_usage)
    }
    /// After admission this is the actual original V3 transport handle. Clearing
    /// an observed cancellation never clears this owner's permanent close latch.
    pub fn cancellation_handle(&self) -> SourceResultV1<Arc<AtomicBool>> {
        self.session
            .as_ref()
            .map(CellBep52ReleaseContentSessionV3::cancellation_handle)
            .ok_or(Error::NotAdmitted)
    }
    pub fn cancel(&mut self) {
        self.close();
    }

    fn close(&mut self) {
        self.closed = true;
        if let Some(session) = &self.session {
            session.cancellation_handle().store(true, Ordering::Release);
        }
        if let Some(binding) = &mut self.binding {
            // Preserve the real Hepta consumer's own failure latch too. The
            // closure is never invoked for this error; it cannot dispatch work.
            let _ = binding
                .candidate
                .with_current_result(Err(PinnedCandidateLoadError::Unavailable), |_| ());
        }
    }
    fn close_with<T>(&mut self, error: Error) -> SourceResultV1<T> {
        self.close();
        Err(error)
    }
    fn check_live(&mut self) -> SourceResultV1<()> {
        if self.closed {
            return Err(Error::Closed);
        }
        if Instant::now() >= self.deadline() {
            return self.close_with(Error::Deadline);
        }
        if self
            .session
            .as_ref()
            .is_some_and(|s| s.cancellation_handle().load(Ordering::Acquire))
        {
            return self.close_with(Error::Cancelled);
        }
        Ok(())
    }
    fn wall_time(&mut self) -> SourceResultV1<u64> {
        let now = match SystemTime::now().duration_since(UNIX_EPOCH) {
            Ok(value) => value.as_secs(),
            Err(_) => return self.close_with(Error::Clock),
        };
        if self.last_wall_time.is_some_and(|previous| now < previous) {
            return self.close_with(Error::Clock);
        }
        self.last_wall_time = Some(now);
        Ok(now)
    }

    // Private generic plumbing only; public callers cannot supply an authority
    // callback. Both call sites below use the concrete original Hepta reader.
    fn current_query<T>(
        &mut self,
        stage: &'static str,
        query: impl FnOnce(u64) -> Result<T, ArtifactOwnerHostError>,
    ) -> SourceResultV1<T> {
        self.check_live()?;
        if self.usage.current_queries >= self.source_limits.max_current_queries {
            return self.close_with(Error::CurrentQueryBudget);
        }
        let now = self.wall_time()?;
        self.usage.current_queries += 1; // reserve before the first filesystem access
        let began = Instant::now();
        let result = query(now);
        self.usage.current_query_elapsed = self
            .usage
            .current_query_elapsed
            .saturating_add(began.elapsed());
        match &result {
            Ok(_) => self.usage.successful_queries += 1,
            Err(_) => self.usage.failed_queries += 1,
        }
        self.check_live()?;
        self.wall_time()?;
        match result {
            Ok(value) => Ok(value),
            Err(error) => self.close_with(Error::source(stage, error)),
        }
    }

    pub fn admit_source(
        &mut self,
        config: SelectedCellSourceConfigV1,
        selection: SignedArtifactSelectionV1,
        snapshot_file: File,
        descriptor_file: File,
    ) -> SourceResultV1<()> {
        self.check_live()?;
        if self.admission_attempted {
            return self.close_with(Error::AdmissionAlreadyAttempted);
        }
        self.admission_attempted = true;
        let result = self.admit_inner(config, selection, snapshot_file, descriptor_file);
        if result.is_err() {
            self.close();
        }
        result
    }

    fn admit_inner(
        &mut self,
        config: SelectedCellSourceConfigV1,
        selection: SignedArtifactSelectionV1,
        snapshot_file: File,
        descriptor_file: File,
    ) -> SourceResultV1<()> {
        if selection.artifact_kind != ArtifactKind::ExternalAdapter
            || selection.compatibility_digest != selected_cell_source_compatibility_v1()
            || selection.encoded_size_bytes != DESCRIPTOR_BYTES_V1 as u64
        {
            return Err(Error::Descriptor("explicit selected profile and length"));
        }
        let verifier = ArtifactSelectionVerifierV1::new(config.selector_trust, &config.owner_trust)
            .map_err(|e| Error::source("selection trust", e))?;
        // open_existing performs its own CURRENT discovery; it consumes a query
        // reservation and the already-frozen deadline just like later reads.
        let reader = Arc::new(self.current_query("open CURRENT", |now| {
            ArtifactOwnerCurrentReaderV1::open_existing(
                config.owner_root,
                config.owner_trust,
                config.required_current_head,
                now,
            )
        })?);
        let view =
            self.current_query("initial CURRENT", |now| reader.current_registry_view(now))?;
        let verified = verifier
            .verify(&selection, &view, self.wall_time()?)
            .map_err(|e| Error::source("selected manifest", e))?;
        let observation = SelectedCellSourceObservationV1 {
            receipt: view.receipt(),
            witness: view.witness_digest(),
            trust: view.trust_digest(),
            selection: verified.selection_digest(),
            raw_descriptor: selection.content_digest,
            plan: [0; 64],
        };
        self.check_live()?;
        let candidate = load_selected_candidate(snapshot_file, descriptor_file, verified)
            .map_err(|e| Error::source("actual selected descriptor bytes", e))?;
        self.check_live()?;
        self.binding = Some(SourceBinding {
            reader,
            verifier,
            selection,
            candidate,
            observation,
        });
        let descriptor = self.refresh_source()?;
        let pin = descriptor.plan_commitment();
        let expected = CellVersionLoaderContextV1 {
            commitment: self.version,
            model: &self.model,
            environment: &self.environment,
        };
        // The first and only V3 instance receives the pin decoded from the real
        // selected payload. No network/cache work was possible before this point.
        let session = CellBep52ReleaseContentSessionV3::new(
            self.operation,
            self.plan,
            pin,
            &expected,
            self.release_limits,
        )
        .map_err(Error::transport)?;
        self.binding
            .as_mut()
            .ok_or(Error::NotAdmitted)?
            .observation
            .plan = pin;
        self.session = Some(session);
        self.check_live()
    }

    fn refresh_source(&mut self) -> SourceResultV1<HeptaSelectedCellSourceDescriptorV1> {
        let reader = Arc::clone(&self.binding.as_ref().ok_or(Error::NotAdmitted)?.reader);
        let current =
            self.current_query("refresh CURRENT", |now| reader.current_registry_view(now))?;
        let now = self.wall_time()?;
        let result = (|| {
            let binding = self.binding.as_mut().ok_or(Error::NotAdmitted)?;
            if !binding.observation.matches_view(&current) {
                return Err(Error::source(
                    "strict original CURRENT",
                    "head/witness/trust/snapshot changed",
                ));
            }
            let verified = binding
                .verifier
                .verify(&binding.selection, &current, now)
                .map_err(|e| Error::source("current selection", e))?;
            if verified.selection_digest() != binding.observation.selection {
                return Err(Error::source("selection identity", "changed digest"));
            }
            // The only consumer is a bounded pure codec plus comparisons. There
            // is no injected callback and no FinalUse, model or effect dispatch.
            let descriptor = binding
                .candidate
                .with_current_result(Ok(current), |bytes| {
                    HeptaSelectedCellSourceDescriptorV1::decode(bytes)
                })
                .map_err(|e| Error::source("selected consumer", e))??;
            descriptor.check_plan(self.plan)?;
            Ok(descriptor)
        })();
        match result {
            Ok(value) => {
                self.check_live()?;
                Ok(value)
            }
            Err(error) => self.close_with(error),
        }
    }

    fn ready_pin(&self) -> SourceResultV1<[u8; 64]> {
        self.session.as_ref().ok_or(Error::NotAdmitted)?;
        Ok(self
            .binding
            .as_ref()
            .ok_or(Error::NotAdmitted)?
            .observation
            .plan)
    }

    pub fn fetch_member_parallel(
        &mut self,
        store: &CellStoreV1,
        index: usize,
        peers: CellBep52ReleaseParallelPeersV1<'_>,
    ) -> SourceResultV1<CellBep52StorageParallelFetchReportV1> {
        let pin = self.ready_pin()?;
        self.refresh_source()?;
        let expected = CellVersionLoaderContextV1 {
            commitment: self.version,
            model: &self.model,
            environment: &self.environment,
        };
        let result = self
            .session
            .as_mut()
            .ok_or(Error::NotAdmitted)?
            .fetch_member_parallel(store, index, pin, &expected, peers)
            .map_err(Error::transport);
        // Even a failed peer/cache attempt receives the post-check and keeps all
        // original reservations. A source error wins and closes the whole owner.
        self.refresh_source()?;
        let value = result?;
        self.usage.returned_members += 1;
        Ok(value)
    }

    pub fn verify_complete(
        &mut self,
        store: &CellStoreV1,
    ) -> SourceResultV1<SelectedCellSourceReadbackV1<'plan>> {
        let pin = self.ready_pin()?;
        self.refresh_source()?;
        let expected = CellVersionLoaderContextV1 {
            commitment: self.version,
            model: &self.model,
            environment: &self.environment,
        };
        let result = self
            .session
            .as_mut()
            .ok_or(Error::NotAdmitted)?
            .verify_complete(store, pin, &expected)
            .map_err(Error::transport);
        self.refresh_source()?;
        let actual = result?;
        let observation = self
            .binding
            .as_ref()
            .ok_or(Error::NotAdmitted)?
            .observation
            .clone();
        self.usage.returned_readbacks += 1;
        Ok(SelectedCellSourceReadbackV1 {
            actual,
            observation,
            _owner_identity: Arc::clone(&self.identity),
        })
    }

    #[cfg(target_os = "linux")]
    pub fn verify_sealed_version<'sealed, 'model, 'environment>(
        &mut self,
        readback: &SelectedCellSourceReadbackV1<'plan>,
        model: &'sealed CellSealedLoaderBundleV1<'model>,
        environment: &'sealed CellSealedLoaderBundleV1<'environment>,
    ) -> SourceResultV1<VerifiedSelectedCellSealedV1<'sealed, 'model, 'environment>>
    where
        'plan: 'sealed,
    {
        let pin = self.ready_pin()?;
        if !Arc::ptr_eq(&self.identity, &readback._owner_identity)
            || Some(&readback.observation) != self.observation()
        {
            return self.close_with(Error::ForeignReadback);
        }
        self.refresh_source()?;
        let expected = CellVersionLoaderContextV1 {
            commitment: self.version,
            model: &self.model,
            environment: &self.environment,
        };
        let result = self
            .session
            .as_mut()
            .ok_or(Error::NotAdmitted)?
            .verify_sealed_version(&readback.actual, model, environment, pin, &expected)
            .map_err(Error::transport);
        self.refresh_source()?;
        let actual = result?;
        self.usage.returned_sealed += 1;
        Ok(VerifiedSelectedCellSealedV1 {
            actual,
            observation: readback.observation.clone(),
        })
    }
}

/// Private inner V3 proof plus this source-operation instance. Diagnostics do
/// not expose a constructor, Clone, Deserialize, or an extractable V3 session.
pub struct SelectedCellSourceReadbackV1<'plan> {
    actual: CellBep52ReleaseContentReadbackV3<'plan>,
    observation: SelectedCellSourceObservationV1,
    _owner_identity: Arc<()>,
}
impl SelectedCellSourceReadbackV1<'_> {
    pub fn observation(&self) -> &SelectedCellSourceObservationV1 {
        &self.observation
    }
    pub fn readback_usage(&self) -> &CellBep52ReleaseReadUsageV2 {
        self.actual.readback_usage()
    }
}

#[cfg(target_os = "linux")]
pub struct VerifiedSelectedCellSealedV1<'sealed, 'model, 'environment> {
    actual: VerifiedCellBep52ReleaseSealedContentV3<'sealed, 'model, 'environment>,
    observation: SelectedCellSourceObservationV1,
}
#[cfg(target_os = "linux")]
impl<'sealed, 'model, 'environment> VerifiedSelectedCellSealedV1<'sealed, 'model, 'environment> {
    pub fn sealed_version(
        &self,
    ) -> &trnm_data_availability::cell::VerifiedCellSealedVersionContentV2<
        'sealed,
        'model,
        'environment,
    > {
        self.actual.sealed_version()
    }
    pub fn observation(&self) -> &SelectedCellSourceObservationV1 {
        &self.observation
    }
}
