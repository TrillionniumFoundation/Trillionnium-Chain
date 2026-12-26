//! Fixed, mutually exclusive subcalls inside one receiver publication span.
//! The bank has no protocol authority, hot-path allocation, log I/O or worker.
use super::{cpu_ns, Counter, STATE};
use serde_json::{json, Value};
use std::{marker::PhantomData, rc::Rc, time::Instant};

#[derive(Clone, Copy)]
pub(crate) enum Part {
    InputFullValidation,
    WriterPermit,
    PrewriteFileChecks,
    PagerPolicy,
    WalCheckpointWrapper,
    BeginImmediate,
    SqliteOperation,
    Commit,
    PostwriteSidecars,
}
pub(super) const NAMES: [&str; 9] = [
    "input_full_validation",
    "writer_permit",
    "prewrite_file_checks",
    "pager_policy",
    "wal_checkpoint_wrapper",
    "begin_immediate",
    "sqlite_operation",
    "commit",
    "postwrite_sidecars",
];

#[derive(Default)]
struct Parent {
    id: u64,
    next_part: usize,
    active_part: Option<usize>,
    completed_mask: u16,
    wall_ns: u64,
    thread_cpu_ns: u64,
    clock_fault: bool,
    overflow: bool,
}

#[derive(Default)]
pub(super) struct Bank {
    counters: [Counter; 9],
    wall_clock_failures: [u64; 9],
    parent: Option<Parent>,
    parents_started: u64,
    parents_finished: u64,
    complete_parents: u64,
    bounded_parents: u64,
    parent_wall_ns: u64,
    parent_thread_cpu_ns: u64,
    parent_wall_clock_failures: u64,
    parent_cpu_clock_failures: u64,
    open_spans: u64,
    peak_open_spans: u64,
    scope_fault: bool,
    overflow: bool,
}

impl Bank {
    pub(super) fn begin_parent(&mut self) -> Option<u64> {
        Counter::add(&mut self.parents_started, 1, &mut self.overflow);
        if self.parent.is_some() || self.overflow {
            self.scope_fault = true;
            return None;
        }
        let id = self.parents_started;
        self.parent = Some(Parent {
            id,
            ..Parent::default()
        });
        Some(id)
    }

    fn begin_part(&mut self, part: Part) -> Option<u64> {
        // Other ordinary cache calls, including startup, are outside this bank.
        let parent = self.parent.as_mut()?;
        let index = part as usize;
        if parent.active_part.is_some() || parent.next_part != index || self.open_spans != 0 {
            self.scope_fault = true;
            return None;
        }
        parent.active_part = Some(index);
        self.open_spans = 1;
        self.peak_open_spans = 1;
        Some(parent.id)
    }

    fn end_part(
        &mut self,
        parent_id: u64,
        part: Part,
        wall_ns: Option<u64>,
        thread_cpu_ns: Option<u64>,
    ) {
        let index = part as usize;
        let Some(parent) = self.parent.as_mut() else {
            self.scope_fault = true;
            return;
        };
        if parent.id != parent_id || parent.active_part != Some(index) || self.open_spans != 1 {
            self.scope_fault = true;
            return;
        }
        parent.active_part = None;
        parent.completed_mask |= 1 << index;
        parent.next_part += 1;
        self.open_spans = 0;
        let counter = &mut self.counters[index];
        Counter::add(&mut counter.calls, 1, &mut counter.overflow);
        match wall_ns {
            Some(ns) => {
                Counter::add(&mut counter.wall_ns, ns, &mut counter.overflow);
                Counter::add(&mut parent.wall_ns, ns, &mut parent.overflow);
            }
            None => {
                Counter::add(
                    &mut self.wall_clock_failures[index],
                    1,
                    &mut counter.overflow,
                );
                parent.clock_fault = true;
            }
        }
        match thread_cpu_ns {
            Some(ns) => {
                Counter::add(&mut counter.thread_cpu_ns, ns, &mut counter.overflow);
                Counter::add(&mut parent.thread_cpu_ns, ns, &mut parent.overflow);
            }
            None => {
                Counter::add(&mut counter.cpu_clock_failures, 1, &mut counter.overflow);
                parent.clock_fault = true;
            }
        }
    }

    pub(super) fn end_parent(&mut self, id: u64, wall_ns: Option<u64>, thread_cpu_ns: Option<u64>) {
        if self.parent.as_ref().is_none_or(|parent| parent.id != id) {
            self.scope_fault = true;
            return;
        }
        let parent = self.parent.take().unwrap();
        Counter::add(&mut self.parents_finished, 1, &mut self.overflow);
        if let Some(ns) = wall_ns {
            Counter::add(&mut self.parent_wall_ns, ns, &mut self.overflow);
        } else {
            Counter::add(&mut self.parent_wall_clock_failures, 1, &mut self.overflow);
        }
        if let Some(ns) = thread_cpu_ns {
            Counter::add(&mut self.parent_thread_cpu_ns, ns, &mut self.overflow);
        } else {
            Counter::add(&mut self.parent_cpu_clock_failures, 1, &mut self.overflow);
        }
        let bounded = wall_ns
            .zip(thread_cpu_ns)
            .is_some_and(|(wall, cpu)| parent.wall_ns <= wall && parent.thread_cpu_ns <= cpu)
            && !parent.clock_fault
            && !parent.overflow;
        if bounded {
            Counter::add(&mut self.bounded_parents, 1, &mut self.overflow);
        }
        if bounded
            && parent.completed_mask == (1 << NAMES.len()) - 1
            && parent.next_part == NAMES.len()
            && parent.active_part.is_none()
            && self.open_spans == 0
        {
            Counter::add(&mut self.complete_parents, 1, &mut self.overflow);
        }
    }

    fn totals(&self) -> Option<(u64, u64)> {
        self.counters.iter().enumerate().try_fold(
            (0_u64, 0_u64),
            |(wall, cpu), (index, counter)| {
                if counter.overflow
                    || counter.cpu_clock_failures != 0
                    || self.wall_clock_failures[index] != 0
                {
                    return None;
                }
                Some((
                    wall.checked_add(counter.wall_ns)?,
                    cpu.checked_add(counter.thread_cpu_ns)?,
                ))
            },
        )
    }

    pub(super) fn complete_for(&self, outer: Counter) -> bool {
        !self.scope_fault
            && !self.overflow
            && self.parent.is_none()
            && self.open_spans == 0
            && self.peak_open_spans <= 1
            && self.parent_wall_clock_failures == 0
            && self.parent_cpu_clock_failures == 0
            && self.parents_started == self.parents_finished
            && self.parents_finished == self.complete_parents
            && self.parents_finished == self.bounded_parents
            && self.parents_finished == outer.calls
            && self.parent_wall_ns == outer.wall_ns
            && self.parent_thread_cpu_ns == outer.thread_cpu_ns
            && self
                .counters
                .iter()
                .all(|counter| counter.calls == self.parents_finished)
            && self
                .totals()
                .is_some_and(|(wall, cpu)| wall <= outer.wall_ns && cpu <= outer.thread_cpu_ns)
            && !outer.overflow
            && outer.cpu_clock_failures == 0
    }

    pub(super) fn json(&self, outer: Counter) -> Value {
        let complete = self.complete_for(outer);
        let parts: serde_json::Map<String, Value> = NAMES.iter().zip(self.counters).enumerate().map(|(index, (name, c))| {
            ((*name).to_owned(), json!({
                "calls":c.calls,
                "wall_ns":(!c.overflow && self.wall_clock_failures[index] == 0).then_some(c.wall_ns),
                "thread_cpu_ns":(!c.overflow && c.cpu_clock_failures == 0).then_some(c.thread_cpu_ns),
                "wall_clock_failures":self.wall_clock_failures[index],
                "cpu_clock_failures":c.cpu_clock_failures,"overflow":c.overflow
            }))
        }).collect();
        let totals = self.totals();
        let residual = complete.then(|| {
            let (wall, cpu) = totals.unwrap();
            json!({"wall_ns":outer.wall_ns-wall,"thread_cpu_ns":outer.thread_cpu_ns-cpu})
        });
        json!({
            "schema":"trnm-normal-publication-subphases-v1",
            "complete":complete,"parent_phase":"receiver_chunk_publish",
            "parents_started":self.parents_started,"parents_finished":self.parents_finished,
            "complete_parents":self.complete_parents,"parents_within_wall_and_cpu_bounds":self.bounded_parents,
            "open_spans":self.open_spans,"peak_open_spans":self.peak_open_spans,
            "scope_fault":self.scope_fault,"overflow":self.overflow,
            "parent_wall_clock_failures":self.parent_wall_clock_failures,
            "parent_cpu_clock_failures":self.parent_cpu_clock_failures,
            "parts":parts,"part_names":NAMES,
            "subphase_wall_ns":totals.map(|t|t.0),
            "subphase_thread_cpu_ns":totals.map(|t|t.1),
            "parent_residual":residual,
            "residual_scope":"deadline arithmetic/checks, busy-timeout setter, permit destruction and observation bookkeeping inside the parent; no cost subtraction",
            "scope":"one current-thread ReceiverChunkPublish parent in the same collector generation",
            "original_result_authority":true,"outer_and_inner_banks_must_not_be_added":true,
            "wall_and_cpu_must_not_be_added":true,"exclusive_fsync_latency_measured":false,
            "hot_path_allocations":false,"per_call_log_io":false
        })
    }
}

/// A token belongs to the current thread, collector generation and parent call.
pub(crate) struct Span {
    state: Option<SpanState>,
    _thread: PhantomData<Rc<()>>,
}

struct SpanState {
    part: Part,
    generation: u64,
    parent: u64,
    batch: bool,
    start: Instant,
    start_cpu: Option<u64>,
}

impl Span {
    pub(crate) fn new(part: Part) -> Self {
        let owner = STATE.with(|state| {
            let mut state = state.borrow_mut();
            if !state.active {
                return None;
            }
            let generation = state.generation;
            if let Some(bank) = state.batch_publication.as_mut() {
                bank.begin_part(part)
                    .map(|parent| (generation, parent, true))
            } else {
                state
                    .publication_subphases
                    .as_mut()
                    .and_then(|bank| bank.begin_part(part))
                    .map(|parent| (generation, parent, false))
            }
        });
        Self {
            state: owner.map(|(generation, parent, batch)| SpanState {
                part,
                generation,
                parent,
                batch,
                start: Instant::now(),
                start_cpu: cpu_ns(),
            }),
            _thread: PhantomData,
        }
    }
}

impl Drop for Span {
    fn drop(&mut self) {
        let Some(SpanState {
            part,
            generation,
            parent,
            batch,
            start,
            start_cpu,
        }) = self.state.take()
        else {
            return;
        };
        let end_cpu = cpu_ns();
        let wall = checked_wall_ns(start, Instant::now());
        let cpu = start_cpu
            .zip(end_cpu)
            .and_then(|(start, end)| end.checked_sub(start));
        STATE.with(|state| {
            let mut state = state.borrow_mut();
            // A late span cannot charge a new diagnostic generation.
            if !state.active || state.generation != generation {
                return;
            }
            if batch {
                if let Some(bank) = state.batch_publication.as_mut() {
                    bank.end_part(parent, part, wall, cpu);
                }
            } else if let Some(bank) = state.publication_subphases.as_mut() {
                bank.end_part(parent, part, wall, cpu);
            }
        });
    }
}

pub(super) fn checked_wall_ns(start: Instant, end: Instant) -> Option<u64> {
    u64::try_from(end.checked_duration_since(start)?.as_nanos()).ok()
}

#[cfg(all(test, target_os = "linux"))]
mod tests {
    use super::*;
    use crate::{cell::*, normal_phase_observer::Collector};
    use sha2::{Digest, Sha256};
    use std::cell::Cell;

    fn nine_values() -> u64 {
        normal_publication_measure!(InputFullValidation, 1)
            + normal_publication_measure!(WriterPermit, 2)
            + normal_publication_measure!(PrewriteFileChecks, 3)
            + normal_publication_measure!(PagerPolicy, 4)
            + normal_publication_measure!(WalCheckpointWrapper, 5)
            + normal_publication_measure!(BeginImmediate, 6)
            + normal_publication_measure!(SqliteOperation, 7)
            + normal_publication_measure!(Commit, 8)
            + normal_publication_measure!(PostwriteSidecars, 9)
    }

    #[test]
    fn normal_publication_subphases_keep_persisted_valid_bytes() {
        let directory = tempfile::tempdir().unwrap();
        let path = directory.path().join("normal-subphase.sqlite");
        let store = CellStoreV1::open(
            &path,
            CellCacheConfigV4 {
                max_database_bytes: 64 << 20,
                max_logical_bytes: 48 << 20,
                max_chunk_rows: 128,
                max_manifest_rows: 32,
            },
        )
        .unwrap();
        let payloads: Vec<Vec<u8>> = [1, 16_384, 65_537]
            .into_iter()
            .map(|size| (0..size).map(|n| (n % 251) as u8).collect())
            .collect();
        let collector =
            Collector::begin_with_publication_subphases(Some("positive-three-writes-v1")).unwrap();
        for bytes in &payloads {
            let chunk = CellChunkV1 {
                size: bytes.len() as u32,
                sha256: Sha256::digest(bytes).into(),
            };
            normal_phase_measure!(ReceiverChunkPublish, store.put_chunk(&chunk, bytes)).unwrap();
        }
        let snapshot = collector.finish();
        assert!(snapshot.complete());
        let value = snapshot.json();
        let bank = &value["publication_subphases"];
        assert_eq!(bank["complete_parents"], 3);
        assert_eq!(bank["parents_within_wall_and_cpu_bounds"], 3);
        assert_eq!(bank["peak_open_spans"], 1);
        assert_eq!(bank["open_spans"], 0);
        for name in NAMES {
            assert_eq!(bank["parts"][name]["calls"], 3);
        }
        assert!(
            bank["subphase_wall_ns"].as_u64().unwrap()
                <= value["phases"]["receiver_chunk_publish"]["wall_ns"]
                    .as_u64()
                    .unwrap()
        );
        assert!(
            bank["subphase_thread_cpu_ns"].as_u64().unwrap()
                <= value["phases"]["receiver_chunk_publish"]["thread_cpu_ns"]
                    .as_u64()
                    .unwrap()
        );
        drop(store);
        let reopened = CellStoreV1::open_read_only(&path).unwrap();
        for bytes in payloads {
            assert_eq!(
                reopened
                    .chunk(Sha256::digest(&bytes).into())
                    .unwrap()
                    .unwrap(),
                bytes
            );
        }
    }

    #[test]
    fn normal_publication_subphases_keep_parent_and_thread_scope() {
        let collector = Collector::begin_with_publication_subphases(None).unwrap();
        assert_eq!(nine_values(), 45);
        let child =
            std::thread::spawn(|| normal_phase_measure!(ReceiverChunkPublish, nine_values()));
        assert_eq!(child.join().unwrap(), 45);
        assert_eq!(
            normal_phase_measure!(ReceiverChunkPublish, nine_values()),
            45
        );
        let snapshot = collector.finish();
        assert!(snapshot.complete());
        let value = snapshot.json();
        assert_eq!(value["publication_subphases"]["complete_parents"], 1);
        for name in NAMES {
            assert_eq!(value["publication_subphases"]["parts"][name]["calls"], 1);
        }
        let legacy = Collector::begin().unwrap();
        assert_eq!(
            normal_phase_measure!(ReceiverChunkPublish, nine_values()),
            45
        );
        let snapshot = legacy.finish();
        assert!(snapshot.complete());
        assert!(snapshot.json().get("publication_subphases").is_none());
    }

    #[test]
    fn normal_publication_subphases_keep_single_evaluation_and_returned_guard() {
        struct Guard<'a>(&'a Cell<u64>);
        impl Drop for Guard<'_> {
            fn drop(&mut self) {
                self.0.set(self.0.get() + 1);
            }
        }
        let calls = Cell::new(0);
        let drops = Cell::new(0);
        let collector = Collector::begin_with_publication_subphases(None).unwrap();
        let result = normal_phase_measure!(ReceiverChunkPublish, {
            normal_publication_measure!(InputFullValidation, 1);
            let permit = normal_publication_measure!(WriterPermit, {
                calls.set(calls.get() + 1);
                Guard(&drops)
            });
            assert_eq!(drops.get(), 0);
            normal_publication_measure!(PrewriteFileChecks, 3);
            normal_publication_measure!(PagerPolicy, 4);
            normal_publication_measure!(WalCheckpointWrapper, 5);
            normal_publication_measure!(BeginImmediate, 6);
            normal_publication_measure!(SqliteOperation, 7);
            normal_publication_measure!(Commit, 8);
            let result = normal_publication_measure!(PostwriteSidecars, Ok::<_, &str>(19));
            assert_eq!(drops.get(), 0);
            drop(permit);
            result
        });
        assert_eq!(result, Ok(19));
        assert_eq!(calls.get(), 1);
        assert_eq!(drops.get(), 1);
        assert!(collector.finish().complete());
    }

    #[test]
    fn normal_publication_subphases_keep_invalid_wall_time_absent() {
        // Pure diagnostic values; this does not alter the system clock.
        let earlier = Instant::now();
        let later = earlier
            .checked_add(std::time::Duration::from_nanos(1))
            .unwrap();
        assert_eq!(checked_wall_ns(earlier, later), Some(1));
        assert_eq!(checked_wall_ns(earlier, earlier), Some(0));
        assert_eq!(checked_wall_ns(later, earlier), None);
        let parts = [
            Part::InputFullValidation,
            Part::WriterPermit,
            Part::PrewriteFileChecks,
            Part::PagerPolicy,
            Part::WalCheckpointWrapper,
            Part::BeginImmediate,
            Part::SqliteOperation,
            Part::Commit,
            Part::PostwriteSidecars,
        ];
        for invalid_parent in [false, true] {
            let mut bank = Bank::default();
            let parent = bank.begin_parent().unwrap();
            for (index, part) in parts.into_iter().enumerate() {
                assert_eq!(bank.begin_part(part), Some(parent));
                let wall = (invalid_parent || index != 0).then_some(0);
                bank.end_part(parent, part, wall, Some(0));
            }
            bank.end_parent(parent, (!invalid_parent).then_some(1), Some(0));
            let outer = Counter {
                calls: 1,
                wall_ns: 1,
                ..Counter::default()
            };
            assert!(!bank.complete_for(outer));
            let value = bank.json(outer);
            assert_eq!(value["complete"], false);
            assert!(value["parent_residual"].is_null());
            if invalid_parent {
                assert_eq!(value["parent_wall_clock_failures"], 1);
            } else {
                assert_eq!(value["parts"][NAMES[0]]["wall_clock_failures"], 1);
                assert!(value["parts"][NAMES[0]]["wall_ns"].is_null());
                assert!(value["subphase_wall_ns"].is_null());
            }
        }
    }
}
