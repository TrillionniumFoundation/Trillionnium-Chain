//! Explicit diagnostics for ready-batch CAS calls, separate from chunk phases.
//! A record identifies an attempted API call, not a committed SQLite transaction.
use crate::cell::{digest_hex, CellChunkV1, MAX_CELL_BEP52_PARALLEL_PEERS_V1};
use serde_json::{json, Value};
use std::{cell::RefCell, marker::PhantomData, rc::Rc};

pub const CAPACITY: usize = 64;

#[derive(Clone, Copy, Default)]
struct Record {
    id: u64,
    owner: [u8; 32],
    manifest: [u8; 32],
    members: [[u8; 32]; MAX_CELL_BEP52_PARALLEL_PEERS_V1],
    member_count: usize,
    payload_bytes: u64,
    start_ns: Option<u64>,
    end_ns: Option<u64>,
    returned_ok: Option<bool>,
}

impl Record {
    fn elapsed(&self) -> Option<u64> {
        self.start_ns
            .zip(self.end_ns)
            .and_then(|(a, b)| b.checked_sub(a))
    }

    fn json(&self) -> Value {
        json!({
            "batch_id":self.id,
            "session_operation_id":digest_hex(self.owner),
            "manifest_id":digest_hex(self.manifest),
            "member_count":self.member_count,"payload_bytes":self.payload_bytes,
            "member_digests":self.members[..self.member_count].iter().copied().map(digest_hex).collect::<Vec<_>>(),
            "start_monotonic_ns":self.start_ns.map(|n| n.to_string()),
            "end_monotonic_ns":self.end_ns.map(|n| n.to_string()),
            "wall_ns":self.elapsed().map(|n| n.to_string()),
            "outcome":match self.returned_ok {
                Some(true) => "returned_ok", Some(false) => "returned_err",
                None => "no_return_observed"
            }
        })
    }
}

struct Trace {
    operation_id: String,
    generation: u64,
    process_id: u32,
    thread_id: Option<u32>,
    attempts: u64,
    retained: usize,
    incomplete: bool,
    records: [Record; CAPACITY],
}

impl Trace {
    fn complete(&self) -> bool {
        !self.incomplete
            && self.thread_id.is_some()
            && self.attempts == self.retained as u64
            && self.records[..self.retained]
                .iter()
                .enumerate()
                .all(|(i, row)| {
                    row.id == i as u64 + 1 && row.elapsed().is_some() && row.returned_ok.is_some()
                })
    }

    fn start(
        &mut self,
        owner: [u8; 32],
        manifest: [u8; 32],
        chunks: &[(&CellChunkV1, &[u8])],
    ) -> Option<usize> {
        let Some(id) = self.attempts.checked_add(1) else {
            self.incomplete = true;
            return None;
        };
        self.attempts = id;
        if self.retained == CAPACITY
            || chunks.is_empty()
            || chunks.len() > MAX_CELL_BEP52_PARALLEL_PEERS_V1
        {
            self.incomplete = true;
            return None;
        }
        let mut row = Record {
            id,
            owner,
            manifest,
            member_count: chunks.len(),
            ..Record::default()
        };
        for (i, (chunk, bytes)) in chunks.iter().enumerate() {
            row.members[i] = chunk.sha256;
            let Some(total) = row.payload_bytes.checked_add(bytes.len() as u64) else {
                self.incomplete = true;
                return None;
            };
            row.payload_bytes = total;
        }
        let slot = self.retained;
        self.retained += 1;
        // No payload copy, hashing or log I/O occurs at the timed boundary.
        row.start_ns = monotonic_ns();
        self.records[slot] = row;
        Some(slot)
    }
}

#[derive(Default)]
struct State {
    generation: u64,
    trace: Option<Box<Trace>>,
}
thread_local! { static STATE: RefCell<State> = RefCell::new(State::default()); }

/// Collection is explicitly selected, bounded and confined to the caller thread.
pub struct Collector {
    generation: u64,
    _thread: PhantomData<Rc<()>>,
}

pub struct Snapshot {
    trace: Box<Trace>,
}

impl Collector {
    pub fn begin(operation_id: &str) -> Result<Self, &'static str> {
        if !cfg!(target_os = "linux") {
            return Err("ready-batch observation requires Linux");
        }
        if operation_id.is_empty() || operation_id.len() > 256 || !operation_id.is_ascii() {
            return Err("ready-batch operation id must contain 1..=256 ASCII bytes");
        }
        STATE.with(|state| {
            let mut state = state.borrow_mut();
            if state.trace.is_some() {
                return Err("ready-batch collector already active");
            }
            let generation = state
                .generation
                .checked_add(1)
                .ok_or("collector generation")?;
            let thread_id = std::fs::read_link("/proc/thread-self")
                .ok()
                .and_then(|p| p.file_name()?.to_str()?.parse::<u32>().ok())
                .filter(|n| *n > 0);
            state.generation = generation;
            state.trace = Some(Box::new(Trace {
                operation_id: operation_id.to_owned(),
                generation,
                process_id: std::process::id(),
                thread_id,
                attempts: 0,
                retained: 0,
                incomplete: false,
                records: [Record::default(); CAPACITY],
            }));
            Ok(Self {
                generation,
                _thread: PhantomData,
            })
        })
    }

    pub fn finish(self) -> Snapshot {
        let trace = STATE
            .with(|state| state.borrow_mut().trace.take())
            .expect("collector owns the current thread trace");
        Snapshot { trace }
    }
}

impl Drop for Collector {
    fn drop(&mut self) {
        STATE.with(|state| {
            let mut state = state.borrow_mut();
            if state.generation == self.generation {
                state.trace = None;
            }
        });
    }
}

impl Snapshot {
    pub fn complete(&self) -> bool {
        self.trace.complete()
    }

    pub fn json(&self) -> Value {
        let t = &self.trace;
        json!({
            "schema":"trnm-ready-batch-cas-publication-trace-v1",
            "operation_id":t.operation_id,"process_id":t.process_id,"thread_id":t.thread_id,
            "collector_generation":t.generation.to_string(),
            "clock":"CLOCK_MONOTONIC","nanosecond_encoding":"unsigned decimal strings",
            "complete":self.complete(),"attempted_batches":t.attempts,
            "retained_batches":t.retained,"capacity":CAPACITY,"incomplete":!self.complete(),
            "records":t.records[..t.retained].iter().map(Record::json).collect::<Vec<_>>(),
            "identity_scope":"operation plus process/thread/generation and batch ordinal; observed CAS API call, not a database transaction id",
            "timing_scope":"put_chunk_batch_with_deadline including member validation, writer admission, FULL transaction and postchecks; no network or wait-to-fill",
            "result_authority":"original API result; returned_err does not prove no durable write",
            "join_requires_original_run_receipt":true,"per_chunk_nine_part_diagnostics":false,
            "per_call_log_io":false,"measurement_cost_subtracted":false,
            "physical_io_or_fsync_count_measured":false
        })
    }
}

pub(crate) struct Span {
    state: Option<(u64, usize)>,
    returned_ok: Option<bool>,
    _thread: PhantomData<Rc<()>>,
}

impl Span {
    pub(crate) fn new(
        owner: [u8; 32],
        manifest: [u8; 32],
        chunks: &[(&CellChunkV1, &[u8])],
    ) -> Self {
        let state = STATE.with(|state| {
            let mut state = state.borrow_mut();
            let generation = state.generation;
            state
                .trace
                .as_mut()?
                .start(owner, manifest, chunks)
                .map(|slot| (generation, slot))
        });
        Self {
            state,
            returned_ok: None,
            _thread: PhantomData,
        }
    }

    pub(crate) fn finish(mut self, returned_ok: bool) {
        self.returned_ok = Some(returned_ok);
    }
}

impl Drop for Span {
    fn drop(&mut self) {
        let Some((generation, slot)) = self.state else {
            return;
        };
        let end_ns = monotonic_ns();
        STATE.with(|state| {
            let mut state = state.borrow_mut();
            if state.generation == generation {
                if let Some(trace) = state.trace.as_mut() {
                    trace.records[slot].end_ns = end_ns;
                    trace.records[slot].returned_ok = self.returned_ok;
                }
            }
        });
    }
}

#[cfg(unix)]
fn monotonic_ns() -> Option<u64> {
    use rustix::time::{clock_gettime_dynamic, ClockId, DynamicClockId};
    let stamp = clock_gettime_dynamic(DynamicClockId::Known(ClockId::Monotonic)).ok()?;
    let seconds = u64::try_from(stamp.tv_sec).ok()?;
    let nanos = u64::try_from(stamp.tv_nsec).ok()?;
    if nanos >= 1_000_000_000 {
        return None;
    }
    seconds.checked_mul(1_000_000_000)?.checked_add(nanos)
}

#[cfg(not(unix))]
fn monotonic_ns() -> Option<u64> {
    None
}

#[cfg(all(test, target_os = "linux"))]
mod tests;
