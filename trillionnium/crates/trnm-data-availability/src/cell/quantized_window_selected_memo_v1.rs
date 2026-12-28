//! Prepared source candidate, not an executed or qualified loader.
//!
//! Explicit selected-guard memo successor of frozen QW1 source 0d14efcb.
//! Intended module location: crate::cell::quantized_window_selected_memo_v1.
//! The wire ABI and original logical reservations are unchanged. Only verified
//! encoded bytes are memoized inside one existing selected owner guard.
//! This opt-in TQW1 plan leaves TMT1/TCV1 and every complete readback unchanged.
//! A window authenticates only its actually read TCM1 chunks. It does not prove
//! the concatenation-to-whole-file digest relation, unread availability, full
//! residency, numerical quality, environment completeness or execution authority.

use std::{
    collections::BTreeMap,
    sync::{
        atomic::{AtomicBool, Ordering},
        Arc,
    },
    time::{Duration, Instant},
};

use sha2::{Digest, Sha256, Sha512};

use super::{
    require, CellAdoptionUseV1, CellDigestV1, CellErrorV1, CellFileRoleV1, CellManifestV1,
    CellResultV1, CellStoreV1, CellVersionCommitmentV1, CellVersionLoaderContextV1,
    CellVersionManifestV1, MAX_CELL_BEP52_RELEASE_CHUNKS_V2, MAX_CELL_BEP52_RELEASE_PAYLOAD_V2,
    MAX_CELL_CLOSURE_FILES_V1,
};

pub const MAX_QUANTIZED_PLAN_BYTES_RESEARCH_V1: usize = 1024 * 1024;
pub const MAX_QUANTIZED_WINDOW_ELEMENTS_RESEARCH_V1: u32 = 65_536;
const MAX_TENSORS: usize = 16_384;
const MAX_PARTS: usize = 65_536;
const GROUP_ELEMENTS: u64 = 32;
pub const MAX_SELECTED_MEMO_ENTRIES_RESEARCH_V1: usize = 4;
pub const MAX_SELECTED_MEMO_CAPACITY_BYTES_RESEARCH_V1: u64 = 32 * 1024;
const ABI: &[u8] = b"TRNM/research/QW1:row-major;groups-of-32;positive-finite-f32le-scale;Q4=20bytes(scale4,16packed-low-even-high-odd-signed-twos-complement);Q8=36bytes(scale4,32i8);output=f32(scale*q);reject-nonfinite-output;no-zero-point;no-tail-padding;no-code-execution";

/// This is a format/decoder policy identifier, not a signature or a use grant.
pub fn quantized_window_abi_research_v1() -> CellDigestV1 {
    Sha256::digest(ABI).into()
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
#[repr(u8)]
pub enum QuantizedEncodingResearchV1 {
    Q4SymmetricGroup32ScaleF32Le = 1,
    Q8SymmetricGroup32ScaleF32Le = 2,
}

impl QuantizedEncodingResearchV1 {
    pub fn encoded_group_bytes(self) -> u64 {
        match self {
            Self::Q4SymmetricGroup32ScaleF32Le => 20,
            Self::Q8SymmetricGroup32ScaleF32Le => 36,
        }
    }

    fn decode(value: u8) -> CellResultV1<Self> {
        match value {
            1 => Ok(Self::Q4SymmetricGroup32ScaleF32Le),
            2 => Ok(Self::Q8SymmetricGroup32ScaleF32Le),
            _ => Err(CellErrorV1::Invalid("QW1 encoding")),
        }
    }
}

/// Indices refer to the canonical model TCD1 file order of one complete TCV1.
/// A part contains whole independent 32-element groups of one logical tensor.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct QuantizedTensorPartResearchV1 {
    pub file_index: u16,
    pub first_group: u64,
    pub group_count: u64,
    pub byte_offset: u64,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct QuantizedTensorResearchV1 {
    pub name: String,
    pub shape: Vec<u64>,
    pub encoding: QuantizedEncodingResearchV1,
    pub parts: Vec<QuantizedTensorPartResearchV1>,
}

impl QuantizedTensorResearchV1 {
    fn groups(&self) -> CellResultV1<u64> {
        require(
            !self.name.is_empty()
                && self.name.len() <= 255
                && !self.name.chars().any(char::is_control),
            "QW1 tensor name",
        )?;
        require(!self.shape.is_empty() && self.shape.len() <= 8, "QW1 rank")?;
        let mut elements = 1_u64;
        for &dimension in &self.shape {
            require(
                (1..=u64::from(u32::MAX)).contains(&dimension),
                "QW1 dimension",
            )?;
            elements = elements
                .checked_mul(dimension)
                .ok_or(CellErrorV1::Invalid("QW1 shape overflow"))?;
        }
        // Deliberately reject partial groups; no implicit padding or axis guess.
        require(elements.is_multiple_of(GROUP_ELEMENTS), "QW1 whole groups")?;
        Ok(elements / GROUP_ELEMENTS)
    }
}

/// Independent owner pin: full TCV1 identity plus an unambiguous global tensor
/// roster and byte mapping. Private fields prevent changes after validation.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct QuantizedWindowPlanResearchV1 {
    version: CellVersionCommitmentV1,
    model_root: CellDigestV1,
    tensors: Vec<QuantizedTensorResearchV1>,
}

impl QuantizedWindowPlanResearchV1 {
    /// Compute this before packing the model. It contains no payload digest or
    /// version ID, so putting it in CellContextV1.layout creates no hash cycle.
    pub fn layout_id(tensors: &[QuantizedTensorResearchV1]) -> CellResultV1<CellDigestV1> {
        let wire = roster_wire(tensors)?;
        let mut hash = Sha256::new();
        hash.update(b"TRNM/research/QuantizedLayout/v1\0");
        hash.update(quantized_window_abi_research_v1());
        hash.update(wire);
        Ok(hash.finalize().into())
    }

    pub fn new(
        version: &CellVersionManifestV1,
        current: &CellVersionLoaderContextV1<'_>,
        tensors: Vec<QuantizedTensorResearchV1>,
    ) -> CellResultV1<Self> {
        let plan = Self {
            version: version.commitment(),
            model_root: version.model().id(),
            tensors,
        };
        plan.verify_declared_version(version, current)?;
        Ok(plan)
    }

    pub fn version_commitment(&self) -> CellVersionCommitmentV1 {
        self.version
    }
    pub fn tensors(&self) -> &[QuantizedTensorResearchV1] {
        &self.tensors
    }

    /// Metadata consistency only. No payload is read by this method.
    fn verify_declared_version(
        &self,
        version: &CellVersionManifestV1,
        current: &CellVersionLoaderContextV1<'_>,
    ) -> CellResultV1<()> {
        version.verify_for_loader(current)?;
        require(
            version.commitment() == self.version && version.model().id() == self.model_root,
            "QW1 complete version identity",
        )?;
        let closure = version.model().closure();
        require(
            closure.loader_profile() == quantized_window_abi_research_v1(),
            "QW1 loader ABI",
        )?;
        require(
            closure.release().context().layout == Self::layout_id(&self.tensors)?,
            "QW1 model layout",
        )?;
        // Preserve the complete model+environment aggregate bound. Splitting a
        // file or issuing several windows cannot turn an oversized release in.
        let (bytes, chunks) =
            version
                .manifests()
                .iter()
                .try_fold((0_u64, 0_u64), |(b, c), m| {
                    Ok::<_, CellErrorV1>((
                        b.checked_add(m.size())
                            .ok_or(CellErrorV1::Invalid("QW1 bytes"))?,
                        c.checked_add(m.chunks().len() as u64)
                            .ok_or(CellErrorV1::Invalid("QW1 chunks"))?,
                    ))
                })?;
        require(
            bytes <= MAX_CELL_BEP52_RELEASE_PAYLOAD_V2
                && chunks <= MAX_CELL_BEP52_RELEASE_CHUNKS_V2,
            "QW1 unchanged complete release bound",
        )?;
        let mut covered = BTreeMap::<u16, Vec<(u64, u64)>>::new();
        for tensor in &self.tensors {
            for part in &tensor.parts {
                let file = closure
                    .files()
                    .get(usize::from(part.file_index))
                    .ok_or(CellErrorV1::Invalid("QW1 model file index"))?;
                require(
                    matches!(file.role, CellFileRoleV1::Base | CellFileRoleV1::Adapter),
                    "QW1 weight role",
                )?;
                let length = part
                    .group_count
                    .checked_mul(tensor.encoding.encoded_group_bytes())
                    .ok_or(CellErrorV1::Invalid("QW1 encoded part overflow"))?;
                let end = part
                    .byte_offset
                    .checked_add(length)
                    .ok_or(CellErrorV1::Invalid("QW1 file range overflow"))?;
                require(end <= file.payload_bytes, "QW1 file range")?;
                covered
                    .entry(part.file_index)
                    .or_default()
                    .push((part.byte_offset, end));
            }
        }
        // All Base/Adapter bytes are described exactly once. This checks the
        // declared mapping, not that every byte is currently available or read.
        for (index, file) in closure.files().iter().enumerate() {
            if matches!(file.role, CellFileRoleV1::Base | CellFileRoleV1::Adapter) {
                let ranges = covered
                    .get_mut(&(index as u16))
                    .ok_or(CellErrorV1::Invalid("QW1 missing weight file"))?;
                ranges.sort_unstable();
                let mut offset = 0;
                for &(start, end) in ranges.iter() {
                    require(start == offset, "QW1 file overlap or hole")?;
                    offset = end;
                }
                require(
                    offset == file.payload_bytes,
                    "QW1 complete declared file coverage",
                )?;
            }
        }
        Ok(())
    }

    pub fn encode(&self) -> CellResultV1<Vec<u8>> {
        let roster = roster_wire(&self.tensors)?;
        let mut out = b"TQW1".to_vec();
        out.extend_from_slice(&quantized_window_abi_research_v1());
        out.extend_from_slice(&self.version);
        out.extend_from_slice(&self.model_root);
        out.extend_from_slice(&roster);
        require(
            out.len() <= MAX_QUANTIZED_PLAN_BYTES_RESEARCH_V1,
            "QW1 wire bound",
        )?;
        Ok(out)
    }

    pub fn commitment(&self) -> CellResultV1<[u8; 64]> {
        let mut hash = Sha512::new();
        hash.update(b"TRNM/research/QuantizedWindowPlan/v1\0");
        hash.update(self.encode()?);
        Ok(hash.finalize().into())
    }

    pub fn decode(
        bytes: &[u8],
        version: &CellVersionManifestV1,
        current: &CellVersionLoaderContextV1<'_>,
    ) -> CellResultV1<Self> {
        require(
            bytes.len() <= MAX_QUANTIZED_PLAN_BYTES_RESEARCH_V1,
            "QW1 wire bound",
        )?;
        let mut input = Input(bytes);
        require(input.take(4)? == b"TQW1", "QW1 namespace")?;
        require(
            input.take(32)? == &quantized_window_abi_research_v1()[..],
            "QW1 wire ABI",
        )?;
        let declared_version: [u8; 64] = input.take(64)?.try_into().unwrap();
        let root: [u8; 32] = input.take(32)?.try_into().unwrap();
        let count = usize::from(input.u16()?);
        require((1..=MAX_TENSORS).contains(&count), "QW1 tensor count")?;
        let mut tensors = Vec::with_capacity(count);
        let mut parts_total = 0_usize;
        for _ in 0..count {
            let name_bytes = usize::from(input.u16()?);
            require((1..=255).contains(&name_bytes), "QW1 name length")?;
            let name = String::from_utf8(input.take(name_bytes)?.to_vec())
                .map_err(|_| CellErrorV1::Invalid("QW1 name encoding"))?;
            let encoding = QuantizedEncodingResearchV1::decode(input.u8()?)?;
            let rank = usize::from(input.u8()?);
            require((1..=8).contains(&rank), "QW1 rank")?;
            let mut shape = Vec::with_capacity(rank);
            for _ in 0..rank {
                shape.push(input.u64()?);
            }
            let part_count = input.u32()? as usize;
            parts_total = parts_total
                .checked_add(part_count)
                .ok_or(CellErrorV1::Invalid("QW1 part count"))?;
            require(part_count > 0 && parts_total <= MAX_PARTS, "QW1 part count")?;
            require(part_count <= input.0.len() / 26, "QW1 truncated parts")?;
            let mut parts = Vec::with_capacity(part_count);
            for _ in 0..part_count {
                parts.push(QuantizedTensorPartResearchV1 {
                    file_index: input.u16()?,
                    first_group: input.u64()?,
                    group_count: input.u64()?,
                    byte_offset: input.u64()?,
                });
            }
            tensors.push(QuantizedTensorResearchV1 {
                name,
                shape,
                encoding,
                parts,
            });
        }
        require(input.0.is_empty(), "QW1 suffix")?;
        let plan = Self::new(version, current, tensors)?;
        require(
            plan.version == declared_version && plan.model_root == root && plan.encode()? == bytes,
            "QW1 canonical version binding",
        )?;
        Ok(plan)
    }
}

fn roster_wire(tensors: &[QuantizedTensorResearchV1]) -> CellResultV1<Vec<u8>> {
    require(
        (1..=MAX_TENSORS).contains(&tensors.len()),
        "QW1 tensor count",
    )?;
    require(
        tensors.windows(2).all(|w| w[0].name < w[1].name),
        "QW1 global canonical names",
    )?;
    let mut out = Vec::new();
    out.extend_from_slice(&(tensors.len() as u16).to_be_bytes());
    let mut total = 0_usize;
    for tensor in tensors {
        let groups = tensor.groups()?;
        total = total
            .checked_add(tensor.parts.len())
            .ok_or(CellErrorV1::Invalid("QW1 parts"))?;
        require(!tensor.parts.is_empty() && total <= MAX_PARTS, "QW1 parts")?;
        let extra =
            2_usize + tensor.name.len() + 2 + 8 * tensor.shape.len() + 4 + 26 * tensor.parts.len();
        require(
            out.len()
                .checked_add(extra)
                .is_some_and(|n| n <= MAX_QUANTIZED_PLAN_BYTES_RESEARCH_V1 - 132),
            "QW1 roster bound",
        )?;
        out.extend_from_slice(&(tensor.name.len() as u16).to_be_bytes());
        out.extend_from_slice(tensor.name.as_bytes());
        out.push(tensor.encoding as u8);
        out.push(tensor.shape.len() as u8);
        for &dimension in &tensor.shape {
            out.extend_from_slice(&dimension.to_be_bytes());
        }
        out.extend_from_slice(&(tensor.parts.len() as u32).to_be_bytes());
        let mut next = 0_u64;
        for part in &tensor.parts {
            require(
                usize::from(part.file_index) < MAX_CELL_CLOSURE_FILES_V1
                    && part.group_count > 0
                    && part.first_group == next,
                "QW1 logical tensor coverage",
            )?;
            next = next
                .checked_add(part.group_count)
                .ok_or(CellErrorV1::Invalid("QW1 groups"))?;
            require(next <= groups, "QW1 groups")?;
            out.extend_from_slice(&part.file_index.to_be_bytes());
            out.extend_from_slice(&part.first_group.to_be_bytes());
            out.extend_from_slice(&part.group_count.to_be_bytes());
            out.extend_from_slice(&part.byte_offset.to_be_bytes());
        }
        require(next == groups, "QW1 incomplete logical tensor")?;
    }
    Ok(out)
}

#[derive(Clone, Copy, Debug)]
pub struct QuantizedWindowRequestResearchV1 {
    pub tensor_index: u16,
    pub first_group: u64,
    pub group_count: u32,
}

#[derive(Clone, Copy, Debug)]
pub struct QuantizedWindowLimitsResearchV1 {
    pub deadline: Instant,
    pub max_window_elements: u32,
    pub max_attempts: u64,
    pub max_chunk_reads: u64,
    pub max_chunk_bytes: u64,
}

#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
pub struct QuantizedWindowUsageResearchV1 {
    pub selection_scopes_attempted: u64,
    pub attempts: u64,
    pub reserved_chunk_reads: u64,
    pub reserved_chunk_bytes: u64,
    pub reserved_output_elements: u64,
    pub callback_entries: u64,
    pub selected_guard_returns: u64,
    // Observations below do not replace or refund the legacy reservations.
    // backend_reads/requested_bytes are charged before the actual Store call;
    // verified counters increase only after hash/size/deadline checks succeed.
    pub backend_reads: u64,
    pub backend_requested_bytes: u64,
    pub backend_verified_reads: u64,
    pub backend_verified_bytes: u64,
    pub memo_hits: u64,
    pub memo_misses: u64,
    pub memo_peak_payload_bytes: u64,
    pub memo_peak_capacity_bytes: u64,
    pub memo_peak_entries: u64,
}

/// Only a window observation; deliberately not any old complete-readback type.
#[derive(Clone, Debug)]
pub struct QuantizedWindowReadbackResearchV1 {
    task_id: CellDigestV1,
    plan: [u8; 64],
    version: CellVersionCommitmentV1,
    request: QuantizedWindowRequestResearchV1,
    returned_elements: u32,
    charged_chunk_reads: u64,
    charged_chunk_bytes: u64,
    backend_reads: u64,
    backend_requested_bytes: u64,
    backend_verified_reads: u64,
    backend_verified_bytes: u64,
    memo_hits: u64,
    memo_misses: u64,
    scope: QuantizedWindowScopeResearchV1,
}

impl QuantizedWindowReadbackResearchV1 {
    pub fn task_id(&self) -> CellDigestV1 {
        self.task_id
    }
    pub fn plan(&self) -> [u8; 64] {
        self.plan
    }
    pub fn version(&self) -> CellVersionCommitmentV1 {
        self.version
    }
    pub fn request(&self) -> QuantizedWindowRequestResearchV1 {
        self.request
    }
    pub fn returned_elements(&self) -> u32 {
        self.returned_elements
    }
    pub fn charged_chunk_reads(&self) -> u64 {
        self.charged_chunk_reads
    }
    pub fn charged_chunk_bytes(&self) -> u64 {
        self.charged_chunk_bytes
    }
    pub fn backend_reads(&self) -> u64 {
        self.backend_reads
    }
    pub fn backend_requested_bytes(&self) -> u64 {
        self.backend_requested_bytes
    }
    pub fn backend_verified_reads(&self) -> u64 {
        self.backend_verified_reads
    }
    pub fn backend_verified_bytes(&self) -> u64 {
        self.backend_verified_bytes
    }
    pub fn memo_hits(&self) -> u64 {
        self.memo_hits
    }
    pub fn memo_misses(&self) -> u64 {
        self.memo_misses
    }
    pub fn scope(&self) -> QuantizedWindowScopeResearchV1 {
        self.scope
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum QuantizedWindowScopeResearchV1 {
    /// Read chunks match the pinned TCM list. Whole-file SHA, unread chunks,
    /// the complete model, environment and availability have not been checked.
    DeclaredChunkWindowOnly,
}

// Private immutable owned bytes; neither entries nor Arc handles are exposed.
// A fresh value is constructed inside each selected callback and dropped before
// the owner's final lease check/commit. No cache lives in the reusable session.
struct SelectedVerifiedEntryResearchV1 {
    digest: CellDigestV1,
    size: u32,
    bytes: Arc<Vec<u8>>,
}

struct SelectedVerifiedMemoResearchV1 {
    plan: [u8; 64],
    version: CellVersionCommitmentV1,
    layout: CellDigestV1,
    entries: [Option<SelectedVerifiedEntryResearchV1>; MAX_SELECTED_MEMO_ENTRIES_RESEARCH_V1],
    payload_bytes: u64,
    capacity_bytes: u64,
    entry_count: u64,
}

impl SelectedVerifiedMemoResearchV1 {
    fn new(plan: [u8; 64], selected: &CellVersionManifestV1) -> Self {
        Self {
            plan,
            version: selected.commitment(),
            layout: selected.model().closure().release().context().layout,
            entries: std::array::from_fn(|_| None),
            payload_bytes: 0,
            capacity_bytes: 0,
            entry_count: 0,
        }
    }

    fn verify_binding(&self, plan: [u8; 64], selected: &CellVersionManifestV1) -> CellResultV1<()> {
        require(
            self.plan == plan
                && self.version == selected.commitment()
                && self.layout == selected.model().closure().release().context().layout,
            "QW1 one selected memo binding",
        )
    }

    fn get(&self, digest: CellDigestV1, size: u32) -> Option<Arc<Vec<u8>>> {
        self.entries
            .iter()
            .flatten()
            .find(|entry| entry.digest == digest && entry.size == size)
            .map(|entry| Arc::clone(&entry.bytes))
    }

    // Bounded first-fit retention, no eviction, no read retry. A valid chunk
    // that does not fit still uses the original per-window last-chunk buffer.
    // Charge the actual Vec capacity, not just its logical length; the fixed
    // four-entry array and at most five live Arc allocations are also bounded.
    fn remember(&mut self, digest: CellDigestV1, size: u32, bytes: &Arc<Vec<u8>>) {
        let capacity = bytes.capacity() as u64;
        if capacity > MAX_SELECTED_MEMO_CAPACITY_BYTES_RESEARCH_V1 - self.capacity_bytes {
            return;
        }
        if let Some(slot) = self.entries.iter_mut().find(|entry| entry.is_none()) {
            *slot = Some(SelectedVerifiedEntryResearchV1 {
                digest,
                size,
                bytes: Arc::clone(bytes),
            });
            self.payload_bytes += bytes.len() as u64;
            self.capacity_bytes += capacity;
            self.entry_count += 1;
        }
    }
}

/// One non-cloneable, task-local budget. Errors never reset spent counters or
/// latched cancellation. Creating another session is a new caller reservation.
pub struct QuantizedWindowSessionResearchV1<'a> {
    task: CellDigestV1,
    plan: &'a QuantizedWindowPlanResearchV1,
    plan_pin: [u8; 64],
    limits: QuantizedWindowLimitsResearchV1,
    cancelled: &'a AtomicBool,
    stopped: bool,
    usage: QuantizedWindowUsageResearchV1,
}

impl<'a> QuantizedWindowSessionResearchV1<'a> {
    pub fn new(
        task: CellDigestV1,
        plan: &'a QuantizedWindowPlanResearchV1,
        plan_pin: [u8; 64],
        limits: QuantizedWindowLimitsResearchV1,
        cancelled: &'a AtomicBool,
    ) -> CellResultV1<Self> {
        require(
            task != [0; 32] && plan.commitment()? == plan_pin,
            "QW1 independent plan pin",
        )?;
        let now = Instant::now();
        require(
            limits.deadline > now
                && limits.deadline.duration_since(now) <= Duration::from_secs(86_400),
            "QW1 original deadline",
        )?;
        require(
            (1..=MAX_QUANTIZED_WINDOW_ELEMENTS_RESEARCH_V1).contains(&limits.max_window_elements)
                && (1..=1_048_576).contains(&limits.max_attempts)
                && (1..=8 * MAX_CELL_BEP52_RELEASE_CHUNKS_V2).contains(&limits.max_chunk_reads)
                && (1..=8 * MAX_CELL_BEP52_RELEASE_PAYLOAD_V2).contains(&limits.max_chunk_bytes),
            "QW1 finite window budget",
        )?;
        let mut value = Self {
            task,
            plan,
            plan_pin,
            limits,
            cancelled,
            stopped: false,
            usage: QuantizedWindowUsageResearchV1::default(),
        };
        value.checkpoint()?;
        Ok(value)
    }

    pub fn usage(&self) -> QuantizedWindowUsageResearchV1 {
        self.usage
    }

    /// The existing selection writer guard covers every window in `consume`.
    /// This avoids releasing the selected version between tiles of one forward.
    /// The host must ALSO retain its current authorization, withdrawal, runtime
    /// and FinalUse guard. Publish buffered outputs only after this Result is Ok:
    /// a late Cell commit error cannot undo an already visible external effect.
    /// Deadlines are cooperative checkpoints, not callback/accelerator preemption.
    pub fn with_selected<T>(
        &mut self,
        store: &CellStoreV1,
        current: &CellVersionLoaderContextV1<'_>,
        choice: CellAdoptionUseV1<'_>,
        consume: impl for<'scope> FnOnce(
            &mut QuantizedSelectedScopeResearchV1<'scope, 'a>,
        ) -> CellResultV1<T>,
    ) -> CellResultV1<T> {
        self.checkpoint()?;
        require(
            self.usage.selection_scopes_attempted < self.limits.max_attempts,
            "QW1 selection scope budget",
        )?;
        self.usage.selection_scopes_attempted += 1;
        let plan = self.plan;
        let value = choice.owner.with_selected_manifest_guard(
            choice.snapshot,
            plan.version,
            choice.execution,
            |selected| {
                self.checkpoint()?;
                plan.verify_declared_version(selected, current)?;
                let memo = SelectedVerifiedMemoResearchV1::new(self.plan_pin, selected);
                let mut scope = QuantizedSelectedScopeResearchV1 {
                    session: self,
                    store,
                    selected,
                    memo,
                };
                let result = consume(&mut scope)?;
                scope.session.checkpoint()?;
                Ok(result)
            },
        )?;
        self.usage.selected_guard_returns += 1;
        Ok(value)
    }

    /// Convenience for exactly one window under the same full selected scope.
    pub fn with_selected_window<T>(
        &mut self,
        store: &CellStoreV1,
        current: &CellVersionLoaderContextV1<'_>,
        choice: CellAdoptionUseV1<'_>,
        request: QuantizedWindowRequestResearchV1,
        consume: impl FnOnce(&[f32]) -> CellResultV1<T>,
    ) -> CellResultV1<(T, QuantizedWindowReadbackResearchV1)> {
        self.with_selected(store, current, choice, |scope| {
            scope.with_window(request, consume)
        })
    }

    // Only the borrowed selected scope calls this; no public unguarded sibling.
    fn consume_window<T>(
        &mut self,
        store: &CellStoreV1,
        selected: &CellVersionManifestV1,
        memo: &mut SelectedVerifiedMemoResearchV1,
        request: QuantizedWindowRequestResearchV1,
        consume: impl FnOnce(&[f32]) -> CellResultV1<T>,
    ) -> CellResultV1<(T, QuantizedWindowReadbackResearchV1)> {
        self.checkpoint()?;
        require(
            self.usage.attempts < self.limits.max_attempts,
            "QW1 attempt budget",
        )?;
        self.usage.attempts += 1;
        memo.verify_binding(self.plan_pin, selected)?;
        let plan = self.plan;
        let tensor = plan
            .tensors
            .get(usize::from(request.tensor_index))
            .ok_or(CellErrorV1::Invalid("QW1 tensor selection"))?;
        let end_group = request
            .first_group
            .checked_add(u64::from(request.group_count))
            .ok_or(CellErrorV1::Invalid("QW1 request overflow"))?;
        let elements = u64::from(request.group_count) * GROUP_ELEMENTS;
        require(
            request.group_count > 0
                && end_group <= tensor.groups()?
                && elements <= u64::from(self.limits.max_window_elements),
            "QW1 window range",
        )?;
        self.usage.reserved_output_elements = self
            .usage
            .reserved_output_elements
            .checked_add(elements)
            .ok_or(CellErrorV1::Invalid("QW1 output accounting"))?;
        let before = self.usage;
        let mut output = vec![0_f32; elements as usize];
        let mut chunk = None;
        let mut part_index = 0_usize;
        for (output_group, group) in (request.first_group..end_group).enumerate() {
            self.checkpoint()?;
            while part_index + 1 < tensor.parts.len()
                && group
                    >= tensor.parts[part_index].first_group + tensor.parts[part_index].group_count
            {
                part_index += 1;
            }
            let part = &tensor.parts[part_index];
            require(
                group >= part.first_group && group < part.first_group + part.group_count,
                "QW1 mapped group",
            )?;
            let file = &selected.model().closure().files()[usize::from(part.file_index)];
            let manifest_index = selected
                .manifests()
                .binary_search_by_key(&file.manifest, CellManifestV1::id)
                .map_err(|_| CellErrorV1::Invalid("QW1 manifest membership"))?;
            let manifest = &selected.manifests()[manifest_index];
            let width = tensor.encoding.encoded_group_bytes();
            let start = part
                .byte_offset
                .checked_add(
                    (group - part.first_group)
                        .checked_mul(width)
                        .ok_or(CellErrorV1::Invalid("QW1 group offset"))?,
                )
                .ok_or(CellErrorV1::Invalid("QW1 group offset"))?;
            let mut encoded = [0_u8; 36];
            self.copy_range(
                store,
                manifest,
                start,
                &mut encoded[..width as usize],
                &mut chunk,
                memo,
            )?;
            decode_group(
                tensor.encoding,
                &encoded[..width as usize],
                &mut output[output_group * 32..(output_group + 1) * 32],
            )?;
        }
        self.checkpoint()?;
        self.usage.callback_entries += 1;
        let result = consume(&output)?;
        self.checkpoint()?;
        let readback = QuantizedWindowReadbackResearchV1 {
            task_id: self.task,
            plan: self.plan_pin,
            version: self.plan.version,
            request,
            returned_elements: elements as u32,
            charged_chunk_reads: self.usage.reserved_chunk_reads - before.reserved_chunk_reads,
            charged_chunk_bytes: self.usage.reserved_chunk_bytes - before.reserved_chunk_bytes,
            backend_reads: self.usage.backend_reads - before.backend_reads,
            backend_requested_bytes: self.usage.backend_requested_bytes
                - before.backend_requested_bytes,
            backend_verified_reads: self.usage.backend_verified_reads
                - before.backend_verified_reads,
            backend_verified_bytes: self.usage.backend_verified_bytes
                - before.backend_verified_bytes,
            memo_hits: self.usage.memo_hits - before.memo_hits,
            memo_misses: self.usage.memo_misses - before.memo_misses,
            scope: QuantizedWindowScopeResearchV1::DeclaredChunkWindowOnly,
        };
        Ok((result, readback))
    }

    fn checkpoint(&mut self) -> CellResultV1<()> {
        if self.stopped
            || self.cancelled.load(Ordering::Acquire)
            || Instant::now() >= self.limits.deadline
        {
            self.stopped = true;
            return Err(CellErrorV1::Invalid("QW1 stopped or expired"));
        }
        Ok(())
    }

    fn copy_range(
        &mut self,
        store: &CellStoreV1,
        manifest: &CellManifestV1,
        mut offset: u64,
        mut output: &mut [u8],
        cached: &mut Option<(CellDigestV1, u32, Arc<Vec<u8>>)>,
        memo: &mut SelectedVerifiedMemoResearchV1,
    ) -> CellResultV1<()> {
        require(
            offset <= manifest.size() && output.len() as u64 <= manifest.size() - offset,
            "QW1 range within manifest",
        )?;
        while !output.is_empty() {
            self.checkpoint()?;
            let index = usize::try_from(offset / u64::from(manifest.chunk_bytes()))
                .map_err(|_| CellErrorV1::Invalid("QW1 chunk index"))?;
            let expected = manifest
                .chunks()
                .get(index)
                .ok_or(CellErrorV1::Invalid("QW1 chunk index"))?;
            if cached
                .as_ref()
                .is_none_or(|(id, size, _)| *id != expected.sha256 || *size != expected.size)
            {
                // Preserve the original per-window logical reservation even on
                // a selected-scope hit. No budget refund for memo reuse, failed
                // backend reads, cancellation or callback errors.
                require(
                    self.usage.reserved_chunk_reads < self.limits.max_chunk_reads
                        && u64::from(expected.size)
                            <= self.limits.max_chunk_bytes - self.usage.reserved_chunk_bytes,
                    "QW1 chunk work budget",
                )?;
                self.usage.reserved_chunk_reads += 1;
                self.usage.reserved_chunk_bytes += u64::from(expected.size);
                *cached = None;
                let bytes = if let Some(bytes) = memo.get(expected.sha256, expected.size) {
                    self.usage.memo_hits += 1;
                    self.checkpoint()?;
                    require(bytes.len() == expected.size as usize, "QW1 memo chunk size")?;
                    bytes
                } else {
                    self.usage.memo_misses += 1;
                    self.usage.backend_reads += 1;
                    self.usage.backend_requested_bytes += u64::from(expected.size);
                    let bytes = store
                        .chunk_with_deadline(expected.sha256, Some(self.limits.deadline))?
                        .ok_or(CellErrorV1::Unavailable)?;
                    require(
                        bytes.len() == expected.size as usize,
                        "QW1 actual chunk size",
                    )?;
                    self.checkpoint()?;
                    self.usage.backend_verified_reads += 1;
                    self.usage.backend_verified_bytes += bytes.len() as u64;
                    let bytes = Arc::new(bytes);
                    memo.remember(expected.sha256, expected.size, &bytes);
                    self.usage.memo_peak_payload_bytes =
                        self.usage.memo_peak_payload_bytes.max(memo.payload_bytes);
                    self.usage.memo_peak_capacity_bytes =
                        self.usage.memo_peak_capacity_bytes.max(memo.capacity_bytes);
                    self.usage.memo_peak_entries =
                        self.usage.memo_peak_entries.max(memo.entry_count);
                    bytes
                };
                self.checkpoint()?;
                *cached = Some((expected.sha256, expected.size, bytes));
            }
            let bytes = &cached.as_ref().unwrap().2;
            let begin = (offset % u64::from(manifest.chunk_bytes())) as usize;
            let count = output.len().min(bytes.len() - begin);
            output[..count].copy_from_slice(&bytes[begin..begin + count]);
            offset += count as u64;
            output = &mut output[count..];
        }
        self.checkpoint()
    }
}

/// Constructible only inside the existing selected-manifest writer guard.
/// It carries no network capability or independently reusable authorization.
/// Per-window observations remain provisional until `with_selected` returns Ok.
pub struct QuantizedSelectedScopeResearchV1<'scope, 'plan> {
    session: &'scope mut QuantizedWindowSessionResearchV1<'plan>,
    store: &'scope CellStoreV1,
    selected: &'scope CellVersionManifestV1,
    memo: SelectedVerifiedMemoResearchV1,
}

impl QuantizedSelectedScopeResearchV1<'_, '_> {
    pub fn with_window<T>(
        &mut self,
        request: QuantizedWindowRequestResearchV1,
        consume: impl FnOnce(&[f32]) -> CellResultV1<T>,
    ) -> CellResultV1<(T, QuantizedWindowReadbackResearchV1)> {
        self.session
            .consume_window(self.store, self.selected, &mut self.memo, request, consume)
    }
}

fn decode_group(
    encoding: QuantizedEncodingResearchV1,
    bytes: &[u8],
    output: &mut [f32],
) -> CellResultV1<()> {
    require(
        bytes.len() == encoding.encoded_group_bytes() as usize && output.len() == 32,
        "QW1 group size",
    )?;
    let scale = f32::from_le_bytes(bytes[..4].try_into().unwrap());
    require(
        scale.is_finite() && scale > 0.0,
        "QW1 finite positive scale",
    )?;
    for (index, value) in output.iter_mut().enumerate() {
        let q = match encoding {
            QuantizedEncodingResearchV1::Q8SymmetricGroup32ScaleF32Le => {
                i32::from(bytes[4 + index] as i8)
            }
            QuantizedEncodingResearchV1::Q4SymmetricGroup32ScaleF32Le => {
                let nibble = (bytes[4 + index / 2] >> ((index % 2) * 4)) & 15;
                if nibble < 8 {
                    i32::from(nibble)
                } else {
                    i32::from(nibble) - 16
                }
            }
        };
        *value = scale * q as f32;
        require(value.is_finite(), "QW1 nonfinite decoded value")?;
    }
    Ok(())
}

struct Input<'a>(&'a [u8]);
impl<'a> Input<'a> {
    fn take(&mut self, n: usize) -> CellResultV1<&'a [u8]> {
        require(n <= self.0.len(), "QW1 truncated field")?;
        let (head, tail) = self.0.split_at(n);
        self.0 = tail;
        Ok(head)
    }
    fn u8(&mut self) -> CellResultV1<u8> {
        Ok(self.take(1)?[0])
    }
    fn u16(&mut self) -> CellResultV1<u16> {
        Ok(u16::from_be_bytes(self.take(2)?.try_into().unwrap()))
    }
    fn u32(&mut self) -> CellResultV1<u32> {
        Ok(u32::from_be_bytes(self.take(4)?.try_into().unwrap()))
    }
    fn u64(&mut self) -> CellResultV1<u64> {
        Ok(u64::from_be_bytes(self.take(8)?.try_into().unwrap()))
    }
}
