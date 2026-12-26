//! Conservative source-work reservations and cooperative, actual thread CPU.
//!
//! The CAS may read/hash a corrupt row again inside its repair transaction.
//! Each cache miss therefore reserves two maximum-sized blob reads, including
//! a short declared tail. These are upper-bound work credits, not measurements
//! of physical disk I/O. Successful cache reuse does not reserve another load.
//! Chunk SHA-256 input includes CAS, TCM1, full payload, leaves and Merkle pairs;
//! metadata hashing is covered by the CPU observation, not this byte counter.
//!
//! CPU is sampled between bounded source operations and frames. It is not an
//! OS preemption limit: a single SQLite/hash/metadata operation can overshoot.
//! Waiting for the next accepted connection and caller work between calls are
//! outside the CPU scope. The source owner retains all charges on errors.

use std::{
    thread::{self, ThreadId},
    time::Duration,
};

use super::*;
use crate::cell::{
    bep52_storage::{check_pins, check_read_limits, leaf_levels},
    store::verify_chunk_with_deadline,
    MAX_CHUNK_BYTES,
};

mod owner;
pub use owner::{CellBep52StorageSourceSessionV1, CELL_BEP52_STORAGE_SOURCE_PROFILE_V1};

const MAX_LOADS: u64 = 131_072;
const READ_RESERVATION: u64 = 2 * MAX_CHUNK_BYTES as u64;
const MAX_READ_RESERVATION: u64 = MAX_LOADS * READ_RESERVATION;
const MAX_HASH_RESERVATION: u64 = 4 * MAX_READ_RESERVATION;

/// Explicit source policy, independently of the network-byte reservation.
#[derive(Clone, Copy, Debug)]
pub struct CellBep52SourceWorkLimitsV1 {
    pub max_chunk_loads: u64,
    pub max_reserved_read_bytes: u64,
    pub max_reserved_chunk_hash_bytes: u64,
    /// Cooperative thread CPU limit. No wall-clock or hard-preemption claim.
    pub max_cpu_time: Duration,
}

/// Reservations are conservative and never refunded after an admitted load.
#[derive(Clone, Debug, Default, Eq, PartialEq)]
pub struct CellBep52SourceWorkUsageV1 {
    pub chunk_loads: u64,
    pub reserved_read_bytes: u64,
    pub reserved_chunk_hash_bytes: u64,
    pub cpu_time_ns: u64,
    pub cpu_scopes: u64,
    pub cpu_clock_fault: bool,
    pub refusal_latched: bool,
}

/// Internal, non-cloneable accounting owner. The public release-source owner
/// never exposes a mutable reference or permits replacing this reservation.
pub(in crate::cell) struct SourceWorkBudget {
    limits: CellBep52SourceWorkLimitsV1,
    usage: CellBep52SourceWorkUsageV1,
    cpu_scope: Option<(ThreadId, u64)>,
}

impl SourceWorkBudget {
    pub(in crate::cell) fn new(limits: CellBep52SourceWorkLimitsV1) -> CellResultV1<Self> {
        require(
            limits.max_chunk_loads <= MAX_LOADS
                && limits.max_reserved_read_bytes <= MAX_READ_RESERVATION
                && limits.max_reserved_chunk_hash_bytes <= MAX_HASH_RESERVATION
                && !limits.max_cpu_time.is_zero()
                && limits.max_cpu_time <= Duration::from_secs(86_400),
            "BEP52 source work policy",
        )?;
        // The explicit profile refuses when the actual CPU clock is absent.
        thread_cpu_ns()?;
        Ok(Self {
            limits,
            usage: CellBep52SourceWorkUsageV1::default(),
            cpu_scope: None,
        })
    }

    pub(in crate::cell) fn usage(&self) -> &CellBep52SourceWorkUsageV1 {
        &self.usage
    }

    fn refuse<T>(&mut self, reason: &'static str) -> CellResultV1<T> {
        self.usage.refusal_latched = true;
        Err(CellErrorV1::Invalid(reason))
    }

    pub(in crate::cell) fn begin_cpu_scope(&mut self) -> CellResultV1<()> {
        if self.usage.refusal_latched {
            return self.refuse("BEP52 source work already refused");
        }
        if self.cpu_scope.is_some() {
            return self.refuse("BEP52 source CPU scope already active");
        }
        let stamp = self.read_cpu()?;
        self.cpu_scope = Some((thread::current().id(), stamp));
        self.usage.cpu_scopes += 1;
        Ok(())
    }

    fn read_cpu(&mut self) -> CellResultV1<u64> {
        thread_cpu_ns().inspect_err(|_| {
            self.usage.cpu_clock_fault = true;
            self.usage.refusal_latched = true;
        })
    }

    pub(in crate::cell) fn checkpoint(&mut self) -> CellResultV1<()> {
        let Some((owner, previous)) = self.cpu_scope else {
            return self.refuse("BEP52 source CPU scope absent");
        };
        if thread::current().id() != owner {
            self.usage.cpu_clock_fault = true;
            return self.refuse("BEP52 source CPU scope thread changed");
        }
        let current = self.read_cpu()?;
        let Some(elapsed) = current.checked_sub(previous) else {
            self.usage.cpu_clock_fault = true;
            return self.refuse("BEP52 source CPU clock regressed");
        };
        self.cpu_scope = Some((owner, current));
        // Record observed work even after a work-credit refusal. The final
        // checkpoint still accounts error handling and releasing local buffers.
        self.usage.cpu_time_ns = self.usage.cpu_time_ns.saturating_add(elapsed);
        if u128::from(self.usage.cpu_time_ns) > self.limits.max_cpu_time.as_nanos() {
            return self.refuse("BEP52 source CPU budget");
        }
        if self.usage.refusal_latched {
            return self.refuse("BEP52 source work already refused");
        }
        Ok(())
    }

    pub(in crate::cell) fn finish_cpu_scope(&mut self) -> CellResultV1<()> {
        let result = self.checkpoint();
        self.cpu_scope = None;
        result
    }

    fn reserve(&mut self, loads: u64, reads: u64, hashes: u64) -> CellResultV1<()> {
        self.checkpoint()?;
        if loads > self.limits.max_chunk_loads - self.usage.chunk_loads {
            return self.refuse("BEP52 source chunk-load budget");
        }
        if reads > self.limits.max_reserved_read_bytes - self.usage.reserved_read_bytes {
            return self.refuse("BEP52 source read reservation");
        }
        if hashes > self.limits.max_reserved_chunk_hash_bytes - self.usage.reserved_chunk_hash_bytes
        {
            return self.refuse("BEP52 source chunk-hash reservation");
        }
        // All coordinates are admitted atomically before touching the CAS.
        self.usage.chunk_loads += loads;
        self.usage.reserved_read_bytes += reads;
        self.usage.reserved_chunk_hash_bytes += hashes;
        Ok(())
    }

    pub(super) fn chunk(&mut self, size: u32, width: usize, full: bool) -> CellResultV1<()> {
        require(
            size > 0
                && size <= MAX_CHUNK_BYTES
                && width.is_power_of_two()
                && width <= (MAX_CHUNK_BYTES / CELL_BEP52_LEAF_BYTES_V2) as usize,
            "BEP52 source chunk reservation geometry",
        )?;
        let payload_hashes = u64::from(size) * if full { 3 } else { 2 };
        let merkle_hashes = (width as u64 - 1) * 64;
        self.reserve(
            1,
            READ_RESERVATION,
            READ_RESERVATION + payload_hashes + merkle_hashes,
        )
    }

    pub(super) fn hashes(&mut self, bytes: u64) -> CellResultV1<()> {
        self.reserve(0, 0, bytes)
    }
}

pub(super) fn checkpoint(work: &mut Option<&mut SourceWorkBudget>) -> CellResultV1<()> {
    if let Some(work) = work.as_deref_mut() {
        work.checkpoint()?;
    }
    Ok(())
}

/// Same complete source checks as the original constructor, with admission
/// and cancellation/CPU checkpoints around each bounded original chunk.
pub(super) fn prepare_metered<'a>(
    store: &'a CellStoreV1,
    binding: &'a CellBep52StorageBindingV2,
    limits: CellReleaseLimitsV1,
    session: &mut CellBep52PeerSessionV1,
    work: &mut SourceWorkBudget,
) -> CellResultV1<CellBep52StorageSeedV2<'a>> {
    session.check(session.deadline())?;
    work.checkpoint()?;
    let manifest = binding.manifest();
    check_pins(manifest, binding.manifest_id(), manifest.context())?;
    check_read_limits(manifest, limits)?;
    let width = subtree_width(manifest);
    let mut full = Sha256::new();
    let mut roots = Vec::with_capacity(manifest.chunks().len());
    for expected in manifest.chunks() {
        session.check(session.deadline())?;
        work.chunk(expected.size, width, true)?;
        let bytes = store
            .chunk_with_deadline(expected.sha256, Some(limits.deadline))?
            .ok_or(CellErrorV1::Unavailable)?;
        verify_chunk_with_deadline(expected, &bytes, Some(limits.deadline))?;
        full.update(&bytes);
        roots.push(leaf_levels(&bytes, width).last().unwrap()[0]);
        work.checkpoint()?;
        session.check(session.deadline())?;
    }
    require(
        <CellDigestV1>::from(full.finalize()) == manifest.payload_sha256(),
        "BEP52 storage complete payload digest",
    )?;
    work.hashes(
        (roots.len().next_power_of_two() as u64 - 1) * 64 + u64::from(width.trailing_zeros()) * 64,
    )?;
    let observed = CellBep52StorageBindingV2::from_roots(manifest, binding.manifest_id(), roots);
    require(observed == *binding, "BEP52 storage seed actual mapping")?;
    work.checkpoint()?;
    session.check(session.deadline())?;
    check_deadline(limits.deadline)?;
    Ok(CellBep52StorageSeedV2 { store, binding })
}

#[cfg(target_os = "linux")]
fn thread_cpu_ns() -> CellResultV1<u64> {
    use rustix::time::{clock_gettime_dynamic, ClockId, DynamicClockId};
    let stamp = clock_gettime_dynamic(DynamicClockId::Known(ClockId::ThreadCPUTime))
        .map_err(|_| CellErrorV1::Invalid("BEP52 source CPU clock unavailable"))?;
    let seconds =
        u64::try_from(stamp.tv_sec).map_err(|_| CellErrorV1::Invalid("BEP52 source CPU clock"))?;
    let nanos =
        u64::try_from(stamp.tv_nsec).map_err(|_| CellErrorV1::Invalid("BEP52 source CPU clock"))?;
    require(nanos < 1_000_000_000, "BEP52 source CPU clock")?;
    seconds
        .checked_mul(1_000_000_000)
        .and_then(|n| n.checked_add(nanos))
        .ok_or(CellErrorV1::Invalid("BEP52 source CPU clock"))
}

#[cfg(not(target_os = "linux"))]
fn thread_cpu_ns() -> CellResultV1<u64> {
    Err(CellErrorV1::Invalid("BEP52 source CPU clock unsupported"))
}

#[cfg(test)]
mod tests;
