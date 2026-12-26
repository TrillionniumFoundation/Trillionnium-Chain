//! Separate fixed counters for an explicitly observed ready-batch store call.
//! Parts are mutually exclusive; an Err records only its executed prefix.
//! This module has no storage, admission, deadline or work-owner authority.
use super::{
    cpu_ns, publication_subphases::checked_wall_ns, publication_subphases::Part, Counter, STATE,
};
use serde_json::{json, Value};
use std::{marker::PhantomData, rc::Rc, time::Instant};

pub(super) const NAMES: [&str; 9] = [
    "input_batch_full_validation",
    "writer_permit",
    "prewrite_file_checks",
    "pager_policy",
    "wal_checkpoint_wrapper",
    "begin_immediate",
    "sqlite_operation",
    "commit",
    "postwrite_sidecars",
];

#[derive(Clone, Copy)]
enum Outcome {
    ReturnedOk,
    ReturnedErr,
    Abandoned,
}

#[derive(Default)]
struct Parent {
    id: u64,
    members: u64,
    next_part: usize,
    active_part: Option<usize>,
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
    returned_ok: u64,
    returned_err: u64,
    abandoned: u64,
    members_started: u64,
    members_returned_ok: u64,
    members_returned_err: u64,
    members_abandoned: u64,
    largest_batch_members: u64,
    measured_prefix_parents: u64,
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
    fn begin_parent(&mut self, members: usize) -> Option<u64> {
        Counter::add(&mut self.parents_started, 1, &mut self.overflow);
        let members = u64::try_from(members).ok().filter(|n| (1..=8).contains(n));
        let Some(members) = members else {
            // Diagnostic failure only: the original operation still executes.
            self.scope_fault = true;
            return None;
        };
        Counter::add(&mut self.members_started, members, &mut self.overflow);
        self.largest_batch_members = self.largest_batch_members.max(members);
        if self.parent.is_some() || self.overflow {
            self.scope_fault = true;
            return None;
        }
        let id = self.parents_started;
        self.parent = Some(Parent {
            id,
            members,
            ..Parent::default()
        });
        Some(id)
    }

    pub(super) fn begin_part(&mut self, part: Part) -> Option<u64> {
        // Startup/cache calls and other threads have no batch parent.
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

    pub(super) fn end_part(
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

    fn end_parent(&mut self, id: u64, outcome: Outcome, wall_ns: Option<u64>, cpu_ns: Option<u64>) {
        if self.parent.as_ref().is_none_or(|parent| parent.id != id) {
            self.scope_fault = true;
            return;
        }
        let parent = self.parent.take().unwrap();
        Counter::add(&mut self.parents_finished, 1, &mut self.overflow);
        let (calls, members) = match outcome {
            Outcome::ReturnedOk => (&mut self.returned_ok, &mut self.members_returned_ok),
            Outcome::ReturnedErr => (&mut self.returned_err, &mut self.members_returned_err),
            Outcome::Abandoned => (&mut self.abandoned, &mut self.members_abandoned),
        };
        Counter::add(calls, 1, &mut self.overflow);
        Counter::add(members, parent.members, &mut self.overflow);
        if let Some(ns) = wall_ns {
            Counter::add(&mut self.parent_wall_ns, ns, &mut self.overflow);
        } else {
            Counter::add(&mut self.parent_wall_clock_failures, 1, &mut self.overflow);
        }
        if let Some(ns) = cpu_ns {
            Counter::add(&mut self.parent_thread_cpu_ns, ns, &mut self.overflow);
        } else {
            Counter::add(&mut self.parent_cpu_clock_failures, 1, &mut self.overflow);
        }
        let bounded = wall_ns
            .zip(cpu_ns)
            .is_some_and(|(wall, cpu)| parent.wall_ns <= wall && parent.thread_cpu_ns <= cpu)
            && !parent.clock_fault
            && !parent.overflow;
        if bounded {
            Counter::add(&mut self.bounded_parents, 1, &mut self.overflow);
        }
        let expected_prefix = match outcome {
            Outcome::ReturnedOk => parent.next_part == NAMES.len(),
            Outcome::ReturnedErr => parent.next_part <= NAMES.len(),
            Outcome::Abandoned => false,
        };
        if bounded && expected_prefix && parent.active_part.is_none() && self.open_spans == 0 {
            Counter::add(&mut self.measured_prefix_parents, 1, &mut self.overflow);
        }
    }

    fn totals(&self) -> Option<(u64, u64)> {
        self.counters
            .iter()
            .enumerate()
            .try_fold((0_u64, 0_u64), |(wall, cpu), (index, c)| {
                if c.overflow || c.cpu_clock_failures != 0 || self.wall_clock_failures[index] != 0 {
                    return None;
                }
                Some((
                    wall.checked_add(c.wall_ns)?,
                    cpu.checked_add(c.thread_cpu_ns)?,
                ))
            })
    }

    pub(super) fn measurement_complete(&self) -> bool {
        !self.scope_fault
            && !self.overflow
            && self.parent.is_none()
            && self.open_spans == 0
            && self.peak_open_spans <= 1
            && self.parent_wall_clock_failures == 0
            && self.parent_cpu_clock_failures == 0
            && self.abandoned == 0
            && self.parents_started == self.parents_finished
            && self.parents_finished == self.measured_prefix_parents
            && self.parents_finished == self.bounded_parents
            && self.returned_ok.checked_add(self.returned_err) == Some(self.parents_finished)
            && self
                .members_returned_ok
                .checked_add(self.members_returned_err)
                == Some(self.members_started)
            && self.totals().is_some_and(|(wall, cpu)| {
                wall <= self.parent_wall_ns && cpu <= self.parent_thread_cpu_ns
            })
    }

    pub(super) fn json(&self) -> Value {
        let complete = self.measurement_complete();
        let parts: serde_json::Map<String, Value> = NAMES.iter().zip(self.counters).enumerate().map(|(index, (name, c))| {
            ((*name).to_owned(), json!({
                "calls":(!c.overflow).then_some(c.calls),
                "wall_ns":(!c.overflow && self.wall_clock_failures[index] == 0).then_some(c.wall_ns),
                "thread_cpu_ns":(!c.overflow && c.cpu_clock_failures == 0).then_some(c.thread_cpu_ns),
                "wall_clock_failures":(!c.overflow).then_some(self.wall_clock_failures[index]),
                "cpu_clock_failures":(!c.overflow).then_some(c.cpu_clock_failures),"overflow":c.overflow
            }))
        }).collect();
        let totals = self.totals();
        let residual = complete.then(|| {
            let (wall, cpu) = totals.unwrap();
            json!({"wall_ns":self.parent_wall_ns-wall,"thread_cpu_ns":self.parent_thread_cpu_ns-cpu})
        });
        json!({
            "schema":"trnm-normal-batch-publication-subphases-v1",
            "measurement_complete":complete,"parent_phase":"receiver_ready_batch_store_call",
            "parents_started":(!self.overflow).then_some(self.parents_started),
            "parents_finished":(!self.overflow).then_some(self.parents_finished),
            "returned_ok":(!self.overflow).then_some(self.returned_ok),
            "returned_err":(!self.overflow).then_some(self.returned_err),
            "abandoned":(!self.overflow).then_some(self.abandoned),
            "members_started":(!self.overflow).then_some(self.members_started),
            "members_returned_ok":(!self.overflow).then_some(self.members_returned_ok),
            "members_returned_err":(!self.overflow).then_some(self.members_returned_err),
            "members_abandoned":(!self.overflow).then_some(self.members_abandoned),
            "largest_batch_members":(!self.overflow).then_some(self.largest_batch_members),
            "measured_prefix_parents":(!self.overflow).then_some(self.measured_prefix_parents),
            "parents_within_wall_and_cpu_bounds":(!self.overflow).then_some(self.bounded_parents),
            "parent_wall_ns":(!self.overflow && self.parent_wall_clock_failures == 0).then_some(self.parent_wall_ns),
            "parent_thread_cpu_ns":(!self.overflow && self.parent_cpu_clock_failures == 0).then_some(self.parent_thread_cpu_ns),
            "parent_wall_clock_failures":(!self.overflow).then_some(self.parent_wall_clock_failures),
            "parent_cpu_clock_failures":(!self.overflow).then_some(self.parent_cpu_clock_failures),
            "open_spans":self.open_spans,"peak_open_spans":self.peak_open_spans,
            "scope_fault":self.scope_fault,"overflow":self.overflow,
            "parts":parts,"part_names":NAMES,
            "subphase_wall_ns":totals.map(|t|t.0),"subphase_thread_cpu_ns":totals.map(|t|t.1),
            "parent_residual":residual,
            "outcome_scope":"returned Result at the original store call; Err may occur after commit and does not imply no writes",
            "part_count_scope":"executed subcall attempts, not successes; an Err records only its ordered prefix",
            "member_count_scope":"input members of each attempted store call; Err/abandoned members are not completed validations or durable-write counts",
            "residual_scope":"initial batch bounds, deadline arithmetic/checks, busy-timeout setter, transaction/permit destruction including rollback on error, and observation bookkeeping inside the parent",
            "scope":"one current-thread batch store call in the same collector generation",
            "original_result_authority":true,"parent_and_parts_must_not_be_added":true,
            "wall_and_cpu_must_not_be_added":true,"measurement_cost_subtracted":false,
            "exclusive_fsync_latency_measured":false,"hot_path_allocations":false,"per_call_log_io":false
        })
    }
}

/// A non-Send guard for one original call, never a new storage capability.
pub(crate) struct ParentSpan {
    state: Option<(u64, u64, Instant, Option<u64>)>,
    _thread: PhantomData<Rc<()>>,
}

impl ParentSpan {
    pub(crate) fn new(members: usize) -> Self {
        let owner = STATE.with(|state| {
            let mut state = state.borrow_mut();
            if !state.active {
                return None;
            }
            let generation = state.generation;
            state
                .batch_publication
                .as_mut()
                .and_then(|bank| bank.begin_parent(members))
                .map(|parent| (generation, parent))
        });
        Self {
            state: owner.map(|(generation, parent)| (generation, parent, Instant::now(), cpu_ns())),
            _thread: PhantomData,
        }
    }

    pub(crate) fn finish(mut self, is_ok: bool) {
        self.record(if is_ok {
            Outcome::ReturnedOk
        } else {
            Outcome::ReturnedErr
        });
    }

    fn record(&mut self, outcome: Outcome) {
        let Some((generation, parent, start, start_cpu)) = self.state.take() else {
            return;
        };
        let end_cpu = cpu_ns();
        let wall = checked_wall_ns(start, Instant::now());
        let cpu = start_cpu
            .zip(end_cpu)
            .and_then(|(start, end)| end.checked_sub(start));
        STATE.with(|state| {
            let mut state = state.borrow_mut();
            if !state.active || state.generation != generation {
                return;
            }
            if let Some(bank) = state.batch_publication.as_mut() {
                bank.end_parent(parent, outcome, wall, cpu);
            }
        });
    }
}

impl Drop for ParentSpan {
    fn drop(&mut self) {
        self.record(Outcome::Abandoned);
    }
}

#[cfg(all(test, target_os = "linux"))]
mod tests {
    use super::*;
    use crate::normal_phase_observer::{publication_subphases::Span, Collector};
    use std::cell::Cell;

    const PARTS: [Part; 9] = [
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

    fn nine_parts() -> Result<u64, &'static str> {
        Ok(normal_publication_measure!(InputFullValidation, 1)
            + normal_publication_measure!(WriterPermit, 2)
            + normal_publication_measure!(PrewriteFileChecks, 3)
            + normal_publication_measure!(PagerPolicy, 4)
            + normal_publication_measure!(WalCheckpointWrapper, 5)
            + normal_publication_measure!(BeginImmediate, 6)
            + normal_publication_measure!(SqliteOperation, 7)
            + normal_publication_measure!(Commit, 8)
            + normal_publication_measure!(PostwriteSidecars, 9))
    }

    #[test]
    fn normal_batch_publication_keeps_single_evaluation_and_guard_lifetime() {
        struct Guard<'a>(&'a Cell<u64>);
        impl Drop for Guard<'_> {
            fn drop(&mut self) {
                self.0.set(self.0.get() + 1);
            }
        }
        let calls = Cell::new(0);
        let drops = Cell::new(0);
        let collector = Collector::begin_with_batch_publication_subphases().unwrap();
        let result = normal_batch_publication_measure!(2, {
            calls.set(calls.get() + 1);
            normal_publication_measure!(InputFullValidation, ());
            let permit = normal_publication_measure!(WriterPermit, Guard(&drops));
            normal_publication_measure!(PrewriteFileChecks, ());
            normal_publication_measure!(PagerPolicy, ());
            normal_publication_measure!(WalCheckpointWrapper, ());
            normal_publication_measure!(BeginImmediate, ());
            normal_publication_measure!(SqliteOperation, ());
            normal_publication_measure!(Commit, ());
            normal_publication_measure!(PostwriteSidecars, ());
            assert_eq!(drops.get(), 0);
            Ok::<_, &str>(permit)
        });
        assert_eq!((calls.get(), drops.get()), (1, 0));
        drop(result.unwrap());
        assert_eq!(drops.get(), 1);
        let snapshot = collector.finish();
        assert!(snapshot.complete());
        let value = snapshot.json();
        let bank = &value["batch_publication_subphases"];
        assert_eq!(bank["returned_ok"], 1);
        assert_eq!(bank["members_returned_ok"], 2);
        assert_eq!(value["phases"]["receiver_chunk_publish"]["calls"], 0);
        for name in NAMES {
            assert_eq!(bank["parts"][name]["calls"], 1);
        }
    }

    #[test]
    fn normal_batch_publication_distinguishes_error_prefix_and_abandoned() {
        let collector = Collector::begin_with_batch_publication_subphases().unwrap();
        let result = normal_batch_publication_measure!(2, {
            normal_publication_measure!(InputFullValidation, ());
            normal_publication_measure!(WriterPermit, Err::<(), _>("ordinary returned error"))
        });
        assert_eq!(result, Err("ordinary returned error"));
        let snapshot = collector.finish();
        assert!(snapshot.complete());
        let value = snapshot.json();
        let bank = &value["batch_publication_subphases"];
        assert_eq!(bank["returned_err"], 1);
        assert_eq!(bank["members_returned_err"], 2);
        assert_eq!(bank["returned_ok"], 0);
        assert_eq!(bank["parts"][NAMES[0]]["calls"], 1);
        assert_eq!(bank["parts"][NAMES[1]]["calls"], 1);
        for name in &NAMES[2..] {
            assert_eq!(bank["parts"][*name]["calls"], 0);
        }
        let collector = Collector::begin_with_batch_publication_subphases().unwrap();
        let span = ParentSpan::new(1);
        normal_publication_measure!(InputFullValidation, ());
        drop(span);
        let snapshot = collector.finish();
        assert!(!snapshot.complete());
        assert_eq!(
            snapshot.json()["batch_publication_subphases"]["abandoned"],
            1
        );
        let mut bank = Bank::default();
        let id = bank.begin_parent(1).unwrap();
        assert_eq!(bank.begin_part(Part::WriterPermit), None);
        bank.end_parent(id, Outcome::ReturnedErr, Some(0), Some(0));
        assert!(!bank.measurement_complete());
    }

    #[test]
    fn normal_batch_publication_rejects_clock_and_counter_faults() {
        let start = Instant::now();
        let later = start
            .checked_add(std::time::Duration::from_nanos(1))
            .unwrap();
        assert_eq!(checked_wall_ns(start, start), Some(0));
        assert_eq!(checked_wall_ns(start, later), Some(1));
        assert_eq!(checked_wall_ns(later, start), None);
        // Pure diagnostic values: never modify the system clock or budgets.
        for fault in 0..6 {
            let mut bank = Bank::default();
            let parent = bank.begin_parent(2).unwrap();
            for (index, part) in PARTS.into_iter().enumerate() {
                assert_eq!(bank.begin_part(part), Some(parent));
                if fault == 5 && index == 0 {
                    bank.counters[index].calls = u64::MAX;
                }
                bank.end_part(
                    parent,
                    part,
                    (fault != 1 || index != 0).then_some(0),
                    (fault != 2 || index != 0).then_some(0),
                );
            }
            bank.end_parent(
                parent,
                Outcome::ReturnedOk,
                (fault != 3).then_some(0),
                (fault != 4).then_some(0),
            );
            assert_eq!(bank.measurement_complete(), fault == 0);
            let value = bank.json();
            assert_eq!(value["parent_residual"].is_null(), fault != 0);
            if fault == 1 {
                assert!(value["parts"][NAMES[0]]["wall_ns"].is_null());
            }
            if fault == 2 {
                assert!(value["parts"][NAMES[0]]["thread_cpu_ns"].is_null());
            }
            if fault == 3 {
                assert!(value["parent_wall_ns"].is_null());
            }
            if fault == 4 {
                assert!(value["parent_thread_cpu_ns"].is_null());
            }
            if fault == 5 {
                assert!(value["parts"][NAMES[0]]["calls"].is_null());
            }
        }
        let mut bank = Bank {
            members_started: u64::MAX,
            ..Bank::default()
        };
        assert_eq!(bank.begin_parent(1), None);
        assert!(!bank.measurement_complete());
        assert!(bank.json()["members_started"].is_null());
    }

    #[test]
    fn normal_batch_publication_keeps_thread_generation_and_parent_scope() {
        let collector = Collector::begin_with_batch_publication_subphases().unwrap();
        assert_eq!(nine_parts(), Ok(45)); // No current parent.
        assert_eq!(
            std::thread::spawn(|| normal_batch_publication_measure!(2, nine_parts()))
                .join()
                .unwrap(),
            Ok(45)
        );
        assert_eq!(normal_batch_publication_measure!(2, nine_parts()), Ok(45));
        let snapshot = collector.finish();
        assert!(snapshot.complete());
        assert_eq!(
            snapshot.json()["batch_publication_subphases"]["parents_started"],
            1
        );
        let collector = Collector::begin_with_batch_publication_subphases().unwrap();
        let old_parent = ParentSpan::new(1);
        let old_part = Span::new(Part::InputFullValidation);
        assert!(!collector.finish().complete());
        let next = Collector::begin_with_batch_publication_subphases().unwrap();
        drop(old_part);
        old_parent.finish(false);
        assert_eq!(normal_batch_publication_measure!(1, nine_parts()), Ok(45));
        let snapshot = next.finish();
        assert!(snapshot.complete());
        assert_eq!(
            snapshot.json()["batch_publication_subphases"]["parents_started"],
            1
        );
        let legacy = Collector::begin().unwrap();
        assert_eq!(normal_batch_publication_measure!(1, nine_parts()), Ok(45));
        let snapshot = legacy.finish();
        assert!(snapshot.complete());
        assert!(snapshot.json().get("batch_publication_subphases").is_none());
        let mut bank = Bank::default();
        let id = bank.begin_parent(1).unwrap();
        assert_eq!(bank.begin_parent(1), None);
        bank.end_parent(id, Outcome::ReturnedErr, Some(0), Some(0));
        assert!(!bank.measurement_complete());
    }
}
