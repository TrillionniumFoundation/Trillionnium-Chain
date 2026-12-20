//! Opt-in ordinary performance counters with no protocol authority.
//! Collection is thread-local and never changes work-owner accounting.
//! Clock and counter errors are reported; no measured cost is subtracted.
use serde_json::{json, Value};
use std::{cell::RefCell, io, marker::PhantomData, rc::Rc, time::Instant};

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
            Ok(state.generation)
        })?;
        Ok(Self {
            generation,
            active: true,
            _thread: PhantomData,
        })
    }

    pub fn finish(mut self) -> Snapshot {
        let result = STATE.with(|state| {
            let mut state = state.borrow_mut();
            let result = Snapshot {
                counters: state.counters,
                open_spans: state.open_spans,
                peak_open_spans: state.peak_open_spans,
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
    }

    pub fn json(&self) -> Value {
        let phases: serde_json::Map<String, Value> = NAMES
            .iter()
            .zip(self.counters)
            .map(|(name, counter)| ((*name).to_owned(), counter.json()))
            .collect();
        json!({
            "complete":self.complete(), "open_spans":self.open_spans,
            "peak_open_spans":self.peak_open_spans,
            "scope":"current consumer thread only; syscall elapsed includes scheduling and kernel work",
            "measurement_cost_subtracted":false, "phases":phases
        })
    }
}

pub(crate) struct Span {
    state: Option<(Phase, u64, Instant, Option<u64>)>,
    _thread: PhantomData<Rc<()>>,
}

impl Span {
    pub(crate) fn new(phase: Phase) -> Self {
        let generation = STATE.with(|state| {
            let mut state = state.borrow_mut();
            if !state.active {
                return None;
            }
            state.open_spans += 1;
            state.peak_open_spans = state.peak_open_spans.max(state.open_spans);
            Some(state.generation)
        });
        let state = generation.map(|generation| (phase, generation, Instant::now(), cpu_ns()));
        Self {
            state,
            _thread: PhantomData,
        }
    }
}

impl Drop for Span {
    fn drop(&mut self) {
        let Some((phase, generation, start, start_cpu)) = self.state else {
            return;
        };
        let end_cpu = cpu_ns();
        let wall = u64::try_from(start.elapsed().as_nanos());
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
            if let Some(ns) = start_cpu
                .zip(end_cpu)
                .and_then(|(start, end)| end.checked_sub(start))
            {
                Counter::add(&mut c.thread_cpu_ns, ns, &mut c.overflow);
            } else {
                Counter::add(&mut c.cpu_clock_failures, 1, &mut c.overflow);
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

#[cfg(unix)]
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

#[cfg(not(unix))]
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
    }
}
