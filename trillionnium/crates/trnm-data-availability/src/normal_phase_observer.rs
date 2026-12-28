//! Opt-in ordinary performance counters with no protocol authority.
//! Collection is thread-local and never changes work-owner accounting.
//! Clock and counter errors are reported; no measured cost is subtracted.
use serde_json::{json, Value};
use std::{cell::RefCell, io, marker::PhantomData, rc::Rc, time::Instant};

pub(crate) mod batch_publication;
pub(crate) mod publication_subphases;
mod publication_trace;

/// Fixed names for the explicitly enabled publication-only diagnostic bank.
pub const PUBLICATION_SUBPHASE_NAMES: [&str; 9] = publication_subphases::NAMES;

/// The batch validation loop is one part; its member count is recorded separately.
pub const BATCH_PUBLICATION_SUBPHASE_NAMES: [&str; 9] = batch_publication::NAMES;

#[derive(Clone, Copy)]
pub(crate) enum Phase {
    ReceiverStartup,
    ReceiverChunkCheck,
    ReceiverChunkPublish,
    ReceiverReadback,
    SocketRead,
    SocketWrite,
    ConnectCall,
    NoProgressSleep,
}
const NAMES: [&str; 8] = [
    "receiver_startup_inventory",
    "receiver_chunk_validation",
    "receiver_chunk_publish",
    "receiver_complete_readback",
    "socket_read_call",
    "socket_write_call",
    "connect_call",
    "consumer_no_progress_sleep",
];

#[derive(Clone, Copy, Default)]
struct Counter {
    calls: u64,
    wall_ns: u64,
    thread_cpu_ns: u64,
    cpu_clock_failures: u64,
    bytes: u64,
    zero_returns: u64,
    would_block: u64,
    timed_out: u64,
    interrupted: u64,
    other_io_errors: u64,
    overflow: bool,
}

impl Counter {
    fn add(field: &mut u64, value: u64, overflow: &mut bool) {
        match field.checked_add(value) {
            Some(next) => *field = next,
            None => {
                *field = u64::MAX;
                *overflow = true;
            }
        }
    }

    fn json(self) -> Value {
        json!({
            "calls":self.calls, "wall_ns":self.wall_ns,
            "thread_cpu_ns":self.thread_cpu_ns,
            "cpu_clock_failures":self.cpu_clock_failures, "bytes":self.bytes,
            "zero_returns":self.zero_returns, "would_block":self.would_block,
            "timed_out":self.timed_out, "interrupted":self.interrupted,
            "other_io_errors":self.other_io_errors, "overflow":self.overflow
        })
    }
}

#[derive(Default)]
struct State {
    active: bool,
    generation: u64,
    open_spans: u64,
    peak_open_spans: u64,
    counters: [Counter; 8],
    publication_trace: Option<Box<publication_trace::Trace>>,
    publication_subphases: Option<publication_subphases::Bank>,
    batch_publication: Option<batch_publication::Bank>,
}
thread_local! {
    static STATE: RefCell<State> = RefCell::new(State::default());
}

/// The Rc marker prevents moving a collection lifetime to another thread.
pub struct Collector {
    generation: u64,
    active: bool,
    _thread: PhantomData<Rc<()>>,
}

pub struct Snapshot {
    counters: [Counter; 8],
    open_spans: u64,
    peak_open_spans: u64,
    publication_trace: Option<Box<publication_trace::Trace>>,
    publication_subphases: Option<publication_subphases::Bank>,
    batch_publication: Option<batch_publication::Bank>,
}

impl Collector {
    pub fn begin() -> Result<Self, &'static str> {
        if !cfg!(target_os = "linux") {
            return Err("normal phase observation requires Linux");
        }
        let generation = STATE.with(|state| {
            let mut state = state.borrow_mut();
            if state.active {
                return Err("normal phase collector already active");
            }
            state.generation = state
                .generation
                .checked_add(1)
                .ok_or("collector generation")?;
            state.active = true;
            state.open_spans = 0;
            state.peak_open_spans = 0;
            state.counters = [Counter::default(); 8];
            state.publication_trace = None;
            state.publication_subphases = None;
            state.batch_publication = None;
            Ok(state.generation)
        })?;
        Ok(Self {
            generation,
            active: true,
            _thread: PhantomData,
        })
    }

    /// Explicit correlation for one bounded normal-input observation. The ID is
    /// caller metadata, not a protocol operation or publication capability.
    /// Existing `begin` collections keep their original counter-only output.
    pub fn begin_with_publication_trace(operation_id: &str) -> Result<Self, &'static str> {
        if operation_id.is_empty() || operation_id.len() > 256 || !operation_id.is_ascii() {
            return Err("normal publication operation id must contain 1..=256 ASCII bytes");
        }
        let collector = Self::begin()?;
        STATE.with(|state| {
            state.borrow_mut().publication_trace = Some(Box::new(publication_trace::Trace::new(
                operation_id,
                collector.generation,
            )));
        });
        Ok(collector)
    }

    /// Existing observer opt-in: retain original counters and optional trace,
    /// and add a separate fixed bank only inside receiver publication parents.
    /// Legacy begin/trace entry points keep their original output and checks.
    pub fn begin_with_publication_subphases(
        operation_id: Option<&str>,
    ) -> Result<Self, &'static str> {
        let collector = match operation_id {
            Some(id) => Self::begin_with_publication_trace(id),
            None => Self::begin(),
        }?;
        STATE.with(|state| {
            state.borrow_mut().publication_subphases = Some(publication_subphases::Bank::default());
        });
        Ok(collector)
    }

    /// Separate normal-input batch diagnostics. Legacy entry points do not
    /// enable this bank, and batches do not become per-chunk publications.
    pub fn begin_with_batch_publication_subphases() -> Result<Self, &'static str> {
        let collector = Self::begin()?;
        STATE.with(|state| {
            state.borrow_mut().batch_publication = Some(batch_publication::Bank::default());
        });
        Ok(collector)
    }

    pub fn finish(mut self) -> Snapshot {
        let result = STATE.with(|state| {
            let mut state = state.borrow_mut();
            if let Some(trace) = state.publication_trace.as_mut() {
                trace.finish();
            }
            let result = Snapshot {
                counters: state.counters,
                open_spans: state.open_spans,
                peak_open_spans: state.peak_open_spans,
                publication_trace: state.publication_trace.take(),
                publication_subphases: state.publication_subphases.take(),
                batch_publication: state.batch_publication.take(),
            };
            if state.generation == self.generation {
                state.active = false;
            }
            result
        });
        self.active = false;
        result
    }
}

impl Drop for Collector {
    fn drop(&mut self) {
        if self.active {
            STATE.with(|state| {
                let mut state = state.borrow_mut();
                if state.generation == self.generation {
                    state.active = false;
                    state.publication_trace = None;
                    state.publication_subphases = None;
                    state.batch_publication = None;
                }
            });
        }
    }
}

impl Snapshot {
    pub fn complete(&self) -> bool {
        self.open_spans == 0
            && self.peak_open_spans <= 1
            && self
                .counters
                .iter()
                .all(|c| !c.overflow && c.cpu_clock_failures == 0)
            && self
                .publication_trace
                .as_ref()
                .is_none_or(|trace| trace.complete())
            && self.publication_subphases.as_ref().is_none_or(|bank| {
                bank.complete_for(self.counters[Phase::ReceiverChunkPublish as usize])
            })
            && self
                .batch_publication
                .as_ref()
                .is_none_or(|bank| bank.measurement_complete())
    }

    pub fn json(&self) -> Value {
        let phases: serde_json::Map<String, Value> = NAMES
            .iter()
            .zip(self.counters)
            .map(|(name, counter)| ((*name).to_owned(), counter.json()))
            .collect();
        let mut value = json!({
            "complete":self.complete(), "open_spans":self.open_spans,
            "peak_open_spans":self.peak_open_spans,
            "scope":"current consumer thread only; syscall elapsed includes scheduling and kernel work",
            "measurement_cost_subtracted":false, "phases":phases
        });
        if let Some(trace) = &self.publication_trace {
            value["publication_trace"] = trace.json();
        }
        if let Some(bank) = &self.publication_subphases {
            value["publication_subphases"] =
                bank.json(self.counters[Phase::ReceiverChunkPublish as usize]);
        }
        if let Some(bank) = &self.batch_publication {
            value["batch_publication_subphases"] = bank.json();
        }
        value
    }
}

pub(crate) struct Span {
    state: Option<(Phase, u64, Instant, Option<u64>)>,
    publication_slot: Option<usize>,
    publication_parent: Option<u64>,
    _thread: PhantomData<Rc<()>>,
}

impl Span {
    pub(crate) fn new(phase: Phase) -> Self {
        let (generation, publication_parent) = STATE.with(|state| {
            let mut state = state.borrow_mut();
            if !state.active {
                return (None, None);
            }
            state.open_spans += 1;
            state.peak_open_spans = state.peak_open_spans.max(state.open_spans);
            let parent = if matches!(phase, Phase::ReceiverChunkPublish) {
                state
                    .publication_subphases
                    .as_mut()
                    .and_then(|bank| bank.begin_parent())
            } else {
                None
            };
            (Some(state.generation), parent)
        });
        let state = generation.map(|generation| (phase, generation, Instant::now(), cpu_ns()));
        // Extra clocks are inside the original measured span. Source threads
        // without an active collection keep no trace and read no extra clock.
        let publication_slot =
            if generation.is_some() && matches!(phase, Phase::ReceiverChunkPublish) {
                STATE.with(|state| {
                    state
                        .borrow_mut()
                        .publication_trace
                        .as_mut()
                        .and_then(|trace| trace.start())
                })
            } else {
                None
            };
        Self {
            state,
            publication_slot,
            publication_parent,
            _thread: PhantomData,
        }
    }
}

impl Drop for Span {
    fn drop(&mut self) {
        let Some((phase, generation, start, start_cpu)) = self.state else {
            return;
        };
        let publication_end = self
            .publication_slot
            .and_then(|_| publication_trace::monotonic_ns());
        let end_cpu = cpu_ns();
        let end_wall = Instant::now();
        // Preserve legacy saturated wall output, while the opt-in bank rejects
        // a nonmonotonic or unrepresentable wall interval instead of valid zero.
        let wall = u64::try_from(end_wall.saturating_duration_since(start).as_nanos());
        let wall_ns = publication_subphases::checked_wall_ns(start, end_wall);
        let cpu_elapsed = start_cpu
            .zip(end_cpu)
            .and_then(|(start, end)| end.checked_sub(start));
        STATE.with(|state| {
            let mut state = state.borrow_mut();
            if !state.active || state.generation != generation {
                return;
            }
            state.open_spans -= 1;
            let c = &mut state.counters[phase as usize];
            Counter::add(&mut c.calls, 1, &mut c.overflow);
            match wall {
                Ok(ns) => Counter::add(&mut c.wall_ns, ns, &mut c.overflow),
                Err(_) => c.overflow = true,
            }
            if let Some(ns) = cpu_elapsed {
                Counter::add(&mut c.thread_cpu_ns, ns, &mut c.overflow);
            } else {
                Counter::add(&mut c.cpu_clock_failures, 1, &mut c.overflow);
            }
            if let Some((trace, slot)) = state.publication_trace.as_mut().zip(self.publication_slot)
            {
                trace.end(slot, publication_end);
            }
            if let Some((bank, parent)) = state
                .publication_subphases
                .as_mut()
                .zip(self.publication_parent)
            {
                bank.end_parent(parent, wall_ns, cpu_elapsed);
            }
        });
    }
}

pub(crate) fn note_io(phase: Phase, result: &io::Result<usize>) {
    STATE.with(|state| {
        let mut state = state.borrow_mut();
        if !state.active {
            return;
        }
        let c = &mut state.counters[phase as usize];
        let field = match result {
            Ok(0) => &mut c.zero_returns,
            Ok(count) => {
                Counter::add(&mut c.bytes, *count as u64, &mut c.overflow);
                return;
            }
            Err(error) => match error.kind() {
                io::ErrorKind::WouldBlock => &mut c.would_block,
                io::ErrorKind::TimedOut => &mut c.timed_out,
                io::ErrorKind::Interrupted => &mut c.interrupted,
                _ => &mut c.other_io_errors,
            },
        };
        Counter::add(field, 1, &mut c.overflow);
    });
}

#[cfg(target_os = "linux")]
fn cpu_ns() -> Option<u64> {
    use rustix::time::{clock_gettime_dynamic, ClockId, DynamicClockId};
    let stamp = clock_gettime_dynamic(DynamicClockId::Known(ClockId::ThreadCPUTime)).ok()?;
    let seconds = u64::try_from(stamp.tv_sec).ok()?;
    let nanos = u64::try_from(stamp.tv_nsec).ok()?;
    if nanos >= 1_000_000_000 {
        return None;
    }
    seconds.checked_mul(1_000_000_000)?.checked_add(nanos)
}

#[cfg(not(target_os = "linux"))]
fn cpu_ns() -> Option<u64> {
    None
}

#[cfg(all(test, target_os = "linux"))]
mod tests {
    use super::*;
    use std::io::Read;

    #[test]
    fn normal_counters_preserve_values_and_thread_scope() {
        let collector = Collector::begin().unwrap();
        let expected = [7_u8, 11, 13, 17];
        let mut cursor = io::Cursor::new(expected);
        let mut received = [0; 4];
        let count = normal_phase_io!(SocketRead, cursor.read(&mut received)).unwrap();
        let sum = normal_phase_measure!(
            ReceiverChunkCheck,
            received.iter().map(|v| u64::from(*v)).sum::<u64>()
        );
        let child = std::thread::spawn(|| {
            normal_phase_measure!(ReceiverReadback, [2, 3, 5].iter().sum::<u64>())
        });
        assert_eq!(child.join().unwrap(), 10);
        let snapshot = collector.finish();
        assert_eq!((count, received, sum), (4, expected, 48));
        assert_eq!(snapshot.counters[Phase::SocketRead as usize].bytes, 4);
        assert_eq!(snapshot.counters[Phase::SocketRead as usize].calls, 1);
        assert_eq!(
            snapshot.counters[Phase::ReceiverChunkCheck as usize].calls,
            1
        );
        assert_eq!(snapshot.counters[Phase::ReceiverReadback as usize].calls, 0);
        assert_eq!(snapshot.peak_open_spans, 1);
        assert!(snapshot.complete());
        assert!(snapshot.json().get("publication_trace").is_none());
    }

    #[test]
    fn normal_publication_ids_keep_operation_thread_and_call_order() {
        let collector = Collector::begin_with_publication_trace("positive-two-calls-v1").unwrap();
        assert_eq!(normal_phase_measure!(ReceiverChunkPublish, 7 + 11), 18);
        let child = std::thread::spawn(|| normal_phase_measure!(ReceiverChunkPublish, 13 + 17));
        assert_eq!(child.join().unwrap(), 30);
        assert_eq!(normal_phase_measure!(ReceiverChunkPublish, 19 + 23), 42);
        let snapshot = collector.finish();
        assert!(snapshot.complete());
        assert_eq!(
            snapshot.counters[Phase::ReceiverChunkPublish as usize].calls,
            2
        );
        let value = snapshot.json();
        let trace = &value["publication_trace"];
        assert_eq!(trace["operation_id"], "positive-two-calls-v1");
        assert_eq!(trace["process_id"], std::process::id());
        assert!(trace["thread_id"].as_u64().is_some_and(|id| id > 0));
        assert_eq!(trace["attempted_publications"], 2);
        let rows = trace["records"].as_array().unwrap();
        assert_eq!(rows.len(), 2);
        assert_eq!(rows[0]["publication_id"], 1);
        assert_eq!(rows[1]["publication_id"], 2);
        assert_eq!(rows[0]["phase_id"], "receiver_chunk_publish");
        let stamp = |row: &Value, field: &str| row[field].as_str().unwrap().parse::<u64>().unwrap();
        for row in rows {
            assert!(stamp(row, "start_monotonic_ns") <= stamp(row, "end_monotonic_ns"));
        }
        assert!(stamp(&rows[0], "end_monotonic_ns") <= stamp(&rows[1], "start_monotonic_ns"));

        let next = Collector::begin_with_publication_trace("positive-two-calls-v1")
            .unwrap()
            .finish()
            .json();
        assert_eq!(
            next["publication_trace"]["operation_id"],
            trace["operation_id"]
        );
        assert_eq!(
            next["publication_trace"]["collector_generation"]
                .as_str()
                .unwrap()
                .parse::<u64>()
                .unwrap(),
            trace["collector_generation"]
                .as_str()
                .unwrap()
                .parse::<u64>()
                .unwrap()
                + 1
        );
    }

    #[test]
    fn normal_publication_trace_capacity_preserves_original_values() {
        let collector = Collector::begin_with_publication_trace("positive-capacity-v1").unwrap();
        let values: Vec<_> = (0..=publication_trace::CAPACITY)
            .map(|value| normal_phase_measure!(ReceiverChunkPublish, value + 1))
            .collect();
        assert_eq!(
            values,
            (1..=publication_trace::CAPACITY + 1).collect::<Vec<_>>()
        );
        let snapshot = collector.finish();
        assert!(!snapshot.complete());
        assert_eq!(
            snapshot.counters[Phase::ReceiverChunkPublish as usize].calls,
            publication_trace::CAPACITY as u64 + 1
        );
        let value = snapshot.json();
        let trace = &value["publication_trace"];
        assert_eq!(trace["truncated"], true);
        assert_eq!(trace["complete"], false);
        assert_eq!(
            trace["attempted_publications"],
            publication_trace::CAPACITY + 1
        );
        assert_eq!(trace["retained_publications"], publication_trace::CAPACITY);
        assert_eq!(
            trace["records"].as_array().unwrap().len(),
            publication_trace::CAPACITY
        );
    }
}
