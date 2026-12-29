//! A selected set retains the original parent/version and original file indices.
//! It cannot be converted into a complete-version or tensor-loader observation.
//! Caller-supplied current pins are compared, not authenticated by this helper.

use std::{
    collections::BTreeSet,
    sync::atomic::{AtomicBool, Ordering},
    time::{Duration, Instant},
};

use sha2::{Digest, Sha256, Sha512};
use trnm_data_availability::cell::{
    CellClosureFileV1, CellContentDigestV2, CellDigestV1, CellErrorV1, CellManifestV1,
    CellReleaseClosureV1, CellReleaseSnapshotLoaderContextV1, CellReleaseSnapshotV1, CellResultV1,
    CellVersionContentV2,
};

pub const NAMESPACE: &str = "parent-pinned-selected-complete-file-bytes-v1";
pub const MAX_SELECTED_PAYLOAD_BYTES: u64 = 8 * 1024 * 1024;
pub const MAX_SELECTED_FILES: usize = 64;
pub const MAX_SELECTED_CHUNKS: u64 = 1024;
pub const MAX_PLAN_WALL_SECONDS: u64 = 30;

#[derive(Clone, Copy, Debug, Eq, Ord, PartialEq, PartialOrd)]
pub enum ClosureScopeV1 {
    Model,
    Environment,
}

#[derive(Clone, Copy, Debug, Eq, Ord, PartialEq, PartialOrd)]
pub struct RequestedFileV1 {
    pub scope: ClosureScopeV1,
    pub file_index: u16,
}

/// All fields come from the existing owner, independently of payload discovery.
pub struct SelectedCurrentV1<'a> {
    pub release: CellReleaseSnapshotLoaderContextV1<'a>,
    pub content_pin: CellContentDigestV2,
}

/// A declaration, not evidence of any actual file read. No new TCD1 is minted.
pub struct SelectedWholeFilePlanV1<'a> {
    snapshot: &'a CellReleaseSnapshotV1,
    content: &'a CellVersionContentV2,
    content_pin: CellContentDigestV2,
    roots: Vec<RequestedFileV1>,
    selected: Vec<RequestedFileV1>,
    manifest_indices: Vec<usize>,
    payload_bytes: u64,
    chunks: u64,
    deadline: Instant,
    cancelled: &'a AtomicBool,
}

impl<'a> SelectedWholeFilePlanV1<'a> {
    pub fn new(
        snapshot: &'a CellReleaseSnapshotV1,
        content: &'a CellVersionContentV2,
        current: &SelectedCurrentV1<'_>,
        roots: Vec<RequestedFileV1>,
        deadline: Instant,
        cancelled: &'a AtomicBool,
    ) -> CellResultV1<Self> {
        checkpoint(deadline, cancelled)?;
        require(
            deadline.saturating_duration_since(Instant::now())
                <= Duration::from_secs(MAX_PLAN_WALL_SECONDS),
            "selected finite original deadline",
        )?;
        snapshot.verify_for_loader(&current.release)?;
        checkpoint(deadline, cancelled)?;
        require(
            content.version() == snapshot.version(),
            "selected exact parent content",
        )?;
        content.pin_for_owner(&current.release.version, current.content_pin)?;
        checkpoint(deadline, cancelled)?;
        require(
            !roots.is_empty() && roots.len() <= MAX_SELECTED_FILES,
            "selected root count",
        )?;
        require(
            roots.windows(2).all(|pair| pair[0] < pair[1]),
            "selected canonical unique roots",
        )?;
        let mut selected = BTreeSet::new();
        let mut stack = roots.clone();
        while let Some(key) = stack.pop() {
            checkpoint(deadline, cancelled)?;
            let closure = closure(snapshot, key.scope);
            let file = closure
                .files()
                .get(usize::from(key.file_index))
                .ok_or(CellErrorV1::Invalid("selected root index"))?;
            if selected.insert(key) {
                require(
                    selected.len() <= MAX_SELECTED_FILES,
                    "selected closure count",
                )?;
                stack.extend(file.dependencies.iter().map(|index| RequestedFileV1 {
                    scope: key.scope,
                    file_index: *index,
                }));
            }
        }
        let selected: Vec<_> = selected.into_iter().collect();
        let mut manifests = BTreeSet::new();
        for key in &selected {
            manifests
                .insert(closure(snapshot, key.scope).files()[usize::from(key.file_index)].manifest);
        }
        let mut manifest_indices = Vec::with_capacity(manifests.len());
        let mut payload_bytes = 0u64;
        let mut chunks = 0u64;
        for id in manifests {
            checkpoint(deadline, cancelled)?;
            let index = content
                .version()
                .manifests()
                .binary_search_by_key(&id, CellManifestV1::id)
                .map_err(|_| CellErrorV1::Invalid("selected parent manifest"))?;
            let manifest = &content.version().manifests()[index];
            payload_bytes = payload_bytes
                .checked_add(manifest.size())
                .ok_or(CellErrorV1::Invalid("selected payload overflow"))?;
            chunks = chunks
                .checked_add(manifest.chunks().len() as u64)
                .ok_or(CellErrorV1::Invalid("selected chunk overflow"))?;
            manifest_indices.push(index);
        }
        checkpoint(deadline, cancelled)?;
        Ok(Self {
            snapshot,
            content,
            content_pin: current.content_pin,
            roots,
            selected,
            manifest_indices,
            payload_bytes,
            chunks,
            deadline,
            cancelled,
        })
    }

    pub fn requested_roots(&self) -> &[RequestedFileV1] {
        &self.roots
    }

    pub fn selected_files(&self) -> &[RequestedFileV1] {
        &self.selected
    }

    pub fn payload_bytes(&self) -> u64 {
        self.payload_bytes
    }

    pub fn chunks(&self) -> u64 {
        self.chunks
    }

    pub fn distinct_manifests(&self) -> usize {
        self.manifest_indices.len()
    }

    pub fn snapshot(&self) -> &CellReleaseSnapshotV1 {
        self.snapshot
    }

    fn verify_current(&self, current: &SelectedCurrentV1<'_>) -> CellResultV1<()> {
        require(
            current.content_pin == self.content_pin,
            "selected current content pin",
        )?;
        self.snapshot.verify_for_loader(&current.release)
    }

    fn declared(&self, key: RequestedFileV1) -> CellResultV1<&CellClosureFileV1> {
        require(
            self.selected.binary_search(&key).is_ok(),
            "selected file not admitted",
        )?;
        Ok(&closure(self.snapshot, key.scope).files()[usize::from(key.file_index)])
    }
}

#[derive(Clone, Copy, Debug)]
pub struct SelectedReadLimitsV1 {
    pub max_payload_bytes: u64,
    pub max_chunks: u64,
    pub max_files: usize,
}

#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
pub struct SelectedReadUsageV1 {
    pub attempts: u32,
    pub reserved_payload_bytes: u64,
    pub reserved_chunks: u64,
    pub returned_payload_bytes: u64,
    pub returned_chunks: u64,
    /// Bytes whose individual chunk checks passed, even if a later file fails.
    pub verified_chunk_bytes: u64,
    pub verified_chunks: u64,
}

/// Non-cloneable, consumed once. There is no retry or replacement deadline API.
/// This new local-read profile is not the old 15/16-connection transport owner.
pub struct SelectedReadOwnerV1<'a> {
    plan: SelectedWholeFilePlanV1<'a>,
    task: CellDigestV1,
    deadline: Instant,
    cancelled: &'a AtomicBool,
}

#[derive(Debug)]
pub struct SelectedReadFailureV1 {
    pub error: CellErrorV1,
    pub usage: SelectedReadUsageV1,
}

impl<'a> SelectedReadOwnerV1<'a> {
    pub fn new(
        plan: SelectedWholeFilePlanV1<'a>,
        task: CellDigestV1,
        limits: SelectedReadLimitsV1,
    ) -> CellResultV1<Self> {
        checkpoint(plan.deadline, plan.cancelled)?;
        require(task != [0; 32], "selected task identity")?;
        require(
            (1..=MAX_SELECTED_PAYLOAD_BYTES).contains(&limits.max_payload_bytes)
                && (1..=MAX_SELECTED_CHUNKS).contains(&limits.max_chunks)
                && (1..=MAX_SELECTED_FILES).contains(&limits.max_files),
            "selected finite local read limits",
        )?;
        require(
            plan.payload_bytes <= limits.max_payload_bytes
                && plan.chunks <= limits.max_chunks
                && plan.selected.len() <= limits.max_files,
            "selected aggregate local read budget",
        )?;
        let deadline = plan.deadline;
        let cancelled = plan.cancelled;
        checkpoint(deadline, cancelled)?;
        Ok(Self {
            plan,
            task,
            deadline,
            cancelled,
        })
    }

    /// Reads complete selected files through one caller-owned reader. It must
    /// have its own bounded I/O implementation. Checks around callbacks are
    /// cooperative and do not preempt a blocking reader or cap its allocations.
    /// Failed reads retain the full pre-reservation and return no aggregate view.
    pub fn read_once(
        self,
        current: &SelectedCurrentV1<'_>,
        mut read_chunk: impl FnMut(&CellManifestV1, usize) -> CellResultV1<Vec<u8>>,
    ) -> Result<SelectedWholeFileBytesV1<'a>, SelectedReadFailureV1> {
        let mut usage = SelectedReadUsageV1::default();
        let result: CellResultV1<Vec<Vec<u8>>> = (|| {
            checkpoint(self.deadline, self.cancelled)?;
            self.plan.verify_current(current)?;
            checkpoint(self.deadline, self.cancelled)?;
            usage.attempts = 1;
            usage.reserved_payload_bytes = self.plan.payload_bytes;
            usage.reserved_chunks = self.plan.chunks;
            let pinned = self
                .plan
                .content
                .pin_for_owner(&current.release.version, self.plan.content_pin)?;
            let mut payloads = Vec::with_capacity(self.plan.manifest_indices.len());
            for &index in &self.plan.manifest_indices {
                checkpoint(self.deadline, self.cancelled)?;
                let manifest = &self.plan.content.version().manifests()[index];
                pinned.verify_manifest(manifest)?;
                let size = usize::try_from(manifest.size())
                    .map_err(|_| CellErrorV1::Invalid("selected address size"))?;
                let mut payload = Vec::with_capacity(size);
                let mut actual = Sha512::new();
                actual.update(b"TRNM/Cell/PayloadContent/v2\0");
                actual.update(manifest.size().to_be_bytes());
                let mut legacy = Sha256::new();
                for chunk_index in 0..manifest.chunks().len() {
                    checkpoint(self.deadline, self.cancelled)?;
                    let bytes = read_chunk(manifest, chunk_index)?;
                    usage.returned_payload_bytes = usage
                        .returned_payload_bytes
                        .checked_add(bytes.len() as u64)
                        .ok_or(CellErrorV1::Invalid("selected returned byte overflow"))?;
                    usage.returned_chunks += 1;
                    checkpoint(self.deadline, self.cancelled)?;
                    pinned.verify_chunk(manifest.id(), chunk_index, &bytes)?;
                    actual.update(&bytes);
                    legacy.update(&bytes);
                    payload.extend_from_slice(&bytes);
                    usage.verified_chunk_bytes += bytes.len() as u64;
                    usage.verified_chunks += 1;
                    checkpoint(self.deadline, self.cancelled)?;
                }
                require(
                    payload.len() == size
                        && <[u8; 32]>::from(legacy.finalize()) == manifest.payload_sha256()
                        && <[u8; 64]>::from(actual.finalize())
                            == pinned.payload_sha512(manifest.id())?,
                    "selected complete file content",
                )?;
                payloads.push(payload);
            }
            checkpoint(self.deadline, self.cancelled)?;
            Ok(payloads)
        })();
        let payloads = result.map_err(|error| SelectedReadFailureV1 { error, usage })?;
        Ok(SelectedWholeFileBytesV1 {
            plan: self.plan,
            task: self.task,
            payloads,
            usage,
            deadline: self.deadline,
            cancelled: self.cancelled,
            stopped: AtomicBool::new(false),
        })
    }
}

/// A private-constructor immutable byte observation. No serde decode, Clone,
/// whole-version conversion, tensor-layout token or execution grant exists.
pub struct SelectedWholeFileBytesV1<'a> {
    plan: SelectedWholeFilePlanV1<'a>,
    task: CellDigestV1,
    payloads: Vec<Vec<u8>>,
    usage: SelectedReadUsageV1,
    deadline: Instant,
    cancelled: &'a AtomicBool,
    stopped: AtomicBool,
}

pub struct SelectedWholeFileViewV1<'view, 'a> {
    admitted: &'view SelectedWholeFileBytesV1<'a>,
}

impl SelectedWholeFileViewV1<'_, '_> {
    pub fn selected_files(&self) -> &[RequestedFileV1] {
        &self.admitted.plan.selected
    }

    pub fn file(&self, key: RequestedFileV1) -> CellResultV1<&[u8]> {
        let file = self.admitted.plan.declared(key)?;
        let position = self
            .admitted
            .plan
            .manifest_indices
            .binary_search_by_key(&file.manifest, |index| {
                self.admitted.plan.content.version().manifests()[*index].id()
            })
            .map_err(|_| CellErrorV1::Invalid("selected payload mapping"))?;
        Ok(&self.admitted.payloads[position])
    }
}

impl SelectedWholeFileBytesV1<'_> {
    pub fn usage(&self) -> SelectedReadUsageV1 {
        self.usage
    }

    /// Wrong task/current pins, observed expiry or cancellation close this view.
    /// A hot read retains the original deadline and performs no I/O. The caller
    /// owns computation/authority; cancellation cannot retract copied public bytes
    /// and this function does not preempt the consumer after entry.
    pub fn with_current<T>(
        &self,
        task: CellDigestV1,
        current: &SelectedCurrentV1<'_>,
        consume: impl FnOnce(SelectedWholeFileViewV1<'_, '_>) -> T,
    ) -> CellResultV1<T> {
        let admission = (|| {
            require(
                !self.stopped.load(Ordering::Acquire),
                "selected byte view stopped",
            )?;
            checkpoint(self.deadline, self.cancelled)?;
            require(task == self.task, "selected current task")?;
            self.plan.verify_current(current)?;
            checkpoint(self.deadline, self.cancelled)
        })();
        if let Err(error) = admission {
            self.stopped.store(true, Ordering::Release);
            return Err(error);
        }
        Ok(consume(SelectedWholeFileViewV1 { admitted: self }))
    }
}

fn closure(snapshot: &CellReleaseSnapshotV1, scope: ClosureScopeV1) -> &CellReleaseClosureV1 {
    match scope {
        ClosureScopeV1::Model => snapshot.version().model().closure(),
        ClosureScopeV1::Environment => snapshot.version().environment(),
    }
}

fn checkpoint(deadline: Instant, cancelled: &AtomicBool) -> CellResultV1<()> {
    require(Instant::now() < deadline, "selected original deadline")?;
    require(!cancelled.load(Ordering::Acquire), "selected cancellation")
}

fn require(condition: bool, reason: &'static str) -> CellResultV1<()> {
    if condition {
        Ok(())
    } else {
        Err(CellErrorV1::Invalid(reason))
    }
}
