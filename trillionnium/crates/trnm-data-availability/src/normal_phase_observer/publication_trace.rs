//! Bounded, opt-in correlation for existing receiver publication calls.
//! IDs identify observed calls, never durable publications or execution rights.
use serde_json::{json, Value};

pub(super) const CAPACITY: usize = 64;

#[derive(Clone, Copy, Default)]
struct Record {
    id: u64,
    start_ns: Option<u64>,
    end_ns: Option<u64>,
}

struct ClockAnchor {
    monotonic_before_ns: Option<u64>,
    realtime_ns: Option<u64>,
    monotonic_after_ns: Option<u64>,
}

impl ClockAnchor {
    fn read() -> Self {
        Self {
            monotonic_before_ns: monotonic_ns(),
            realtime_ns: clock_ns(false),
            monotonic_after_ns: monotonic_ns(),
        }
    }

    fn complete(&self) -> bool {
        self.realtime_ns.is_some()
            && self
                .monotonic_before_ns
                .zip(self.monotonic_after_ns)
                .is_some_and(|(before, after)| before <= after)
    }

    fn json(&self) -> Value {
        json!({
            "monotonic_before_ns":self.monotonic_before_ns.map(|value| value.to_string()),
            "realtime_ns":self.realtime_ns.map(|value| value.to_string()),
            "monotonic_after_ns":self.monotonic_after_ns.map(|value| value.to_string())
        })
    }
}

pub(super) struct Trace {
    operation_id: String,
    generation: u64,
    process_id: u32,
    thread_id: Option<u32>,
    before: ClockAnchor,
    after: Option<ClockAnchor>,
    attempts: u64,
    retained: usize,
    truncated: bool,
    records: [Record; CAPACITY],
}

impl Trace {
    pub(super) fn new(operation_id: &str, generation: u64) -> Self {
        let thread_id = std::fs::read_link("/proc/thread-self")
            .ok()
            .and_then(|path| path.file_name()?.to_str()?.parse::<u32>().ok())
            .filter(|id| *id > 0);
        Self {
            operation_id: operation_id.to_owned(),
            generation,
            process_id: std::process::id(),
            thread_id,
            before: ClockAnchor::read(),
            after: None,
            attempts: 0,
            retained: 0,
            truncated: false,
            records: [Record::default(); CAPACITY],
        }
    }

    pub(super) fn start(&mut self) -> Option<usize> {
        let Some(id) = self.attempts.checked_add(1) else {
            self.truncated = true;
            return None;
        };
        self.attempts = id;
        if self.retained == CAPACITY {
            self.truncated = true;
            return None;
        }
        let slot = self.retained;
        self.retained += 1;
        self.records[slot] = Record {
            id,
            start_ns: monotonic_ns(),
            end_ns: None,
        };
        Some(slot)
    }

    pub(super) fn end(&mut self, slot: usize, end_ns: Option<u64>) {
        self.records[slot].end_ns = end_ns;
    }

    pub(super) fn finish(&mut self) {
        self.after = Some(ClockAnchor::read());
    }

    pub(super) fn complete(&self) -> bool {
        !self.truncated
            && self.attempts == self.retained as u64
            && self.thread_id.is_some()
            && self.before.complete()
            && self.after.as_ref().is_some_and(ClockAnchor::complete)
            && self.records[..self.retained]
                .iter()
                .enumerate()
                .all(|(slot, row)| {
                    row.id == slot as u64 + 1
                        && row
                            .start_ns
                            .zip(row.end_ns)
                            .is_some_and(|(start, end)| start <= end)
                })
    }

    pub(super) fn json(&self) -> Value {
        let records: Vec<_> = self.records[..self.retained]
            .iter()
            .map(|row| {
                json!({
                    "publication_id":row.id,
                    "phase_id":"receiver_chunk_publish",
                    "start_monotonic_ns":row.start_ns.map(|value| value.to_string()),
                    "end_monotonic_ns":row.end_ns.map(|value| value.to_string())
                })
            })
            .collect();
        json!({
            "schema":"trnm-normal-publication-trace-v1",
            "operation_id":self.operation_id,
            "collector_generation":self.generation.to_string(),
            "process_id":self.process_id,"thread_id":self.thread_id,
            "clock":"CLOCK_MONOTONIC",
            "absolute_clock_encoding":"unsigned decimal nanoseconds in strings",
            "clock_anchor_before":self.before.json(),
            "clock_anchor_after":self.after.as_ref().map(ClockAnchor::json),
            "clock_anchor_is_not_clock_stability_proof":true,
            "complete":self.complete(),"attempted_publications":self.attempts,
            "retained_publications":self.retained,"capacity":CAPACITY,
            "truncated":self.truncated,"records":records,
            "identity_scope":"operation plus process/thread/generation and monotonic timestamps; ordinal identifies a call, not a committed chunk or release",
            "join_requires_original_run_receipt":true,
            "result_authority":"original operation result only; this trace does not assert successful publication",
            "per_call_log_io":false,"clock_overhead_subtracted":false,
            "syscall_cause_attributed":false
        })
    }
}

pub(super) fn monotonic_ns() -> Option<u64> {
    clock_ns(true)
}

#[cfg(unix)]
fn clock_ns(monotonic: bool) -> Option<u64> {
    use rustix::time::{clock_gettime_dynamic, ClockId, DynamicClockId};
    let clock = if monotonic {
        ClockId::Monotonic
    } else {
        ClockId::Realtime
    };
    let stamp = clock_gettime_dynamic(DynamicClockId::Known(clock)).ok()?;
    let seconds = u64::try_from(stamp.tv_sec).ok()?;
    let nanos = u64::try_from(stamp.tv_nsec).ok()?;
    if nanos >= 1_000_000_000 {
        return None;
    }
    seconds.checked_mul(1_000_000_000)?.checked_add(nanos)
}

#[cfg(not(unix))]
fn clock_ns(_: bool) -> Option<u64> {
    None
}
